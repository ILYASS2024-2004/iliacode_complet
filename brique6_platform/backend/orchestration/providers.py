import asyncio
import json
import os
import re
from time import monotonic

import httpx
from brique5_sec_eval.canari import get_canari
from brique5_sec_eval.garde_entree import check_input
from fastapi import HTTPException

from ..config import (
    ROOT,
    SETTINGS,
    allowed_demo_models,
    api_configured,
    api_key_configured,
    api_max_tokens,
    api_model,
    api_timeout,
    api_url,
    chat_completions_url,
    models_url,
    unavailable,
)
from ..operations.request_context import resources
from ..operations.resilience import blocking, retry_idempotent_read
from ..operations.technical_logging import record, request_id
from ..storage.audit import clean, sanitize_fields
from . import mocks
from .router_intention import parameters

LANG_LABELS = {
    "en": "English",
    "fr": "French",
    "darija": "Moroccan Darija",
    "ar": "Arabic",
}


def default_http_client(timeout):
    state = resources.get()
    options = {"transport": state.transport} if state and hasattr(state, "transport") else {}
    return httpx.AsyncClient(timeout=timeout, **options)


def _http_client(timeout):
    """Build an AsyncClient using the app transport when available.

    Delegates to orchestrateur._http_client so existing tests can monkeypatch it.
    """
    from . import orchestrateur

    impl = getattr(orchestrateur, "_http_client", default_http_client)
    # Avoid recursion when orchestrateur re-exports this same function.
    if impl is _http_client:
        return default_http_client(timeout)
    return impl(timeout)


class MockProvider:
    def prepare(self, req):
        q = clean(req.question.strip())
        return q, check_input(q, req.role)

    async def generate(self, req, q, intent, row):
        result = mocks.answer(intent, req.language, row["fixed"])
        if any(word in q.casefold() for word in ("summary", "résumé", "recap", "ملخص")):
            result = {
                "reponse": row["summary"]
                or {
                    "en": "No previous discussion.",
                    "fr": "Aucun échange précédent.",
                    "darija": "ما كاين حتى نقاش سابق.",
                    "ar": "لا يوجد نقاش سابق.",
                }[req.language],
                "sources": [],
                "outils_utilises": [],
                "diff_propose": None,
            }
        for tool in result["outils_utilises"]:
            yield "tool", tool
            await asyncio.sleep(0.1)
        for i in range(0, len(result["reponse"]), 8):
            await asyncio.sleep(0.04)
            yield "delta", result["reponse"][i : i + 8]
        yield "result", result

    async def summarize(self, previous, q, answer):
        return (previous + " " + q + " " + answer.split("```")[0]).strip()[-1200:]


class DemoProvider:
    def _resolve_model(self, requested: str | None) -> str:
        allowed = allowed_demo_models()
        selected = (requested or api_model()).strip()
        if not selected:
            raise unavailable("authorized external API configuration")
        if selected not in allowed:
            raise HTTPException(
                400,
                f"Unsupported demo model '{selected}'. Allowed: {', '.join(allowed)}.",
            )
        return selected

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if request_id.get():
            headers["X-Request-ID"] = request_id.get()
        key = os.getenv("B6_API_KEY", "").strip()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        return headers

    def _map_http_error(self, status_code: int) -> HTTPException:
        if status_code == 401:
            return HTTPException(
                502,
                "External API authentication failed (HTTP 401). Verify B6_API_KEY on the backend.",
            )
        if status_code == 402:
            return HTTPException(
                502,
                "External API account balance is insufficient (HTTP 402).",
            )
        if status_code == 429:
            return HTTPException(
                429,
                "External API rate limit reached (HTTP 429). Please retry in a moment.",
            )
        if 400 <= status_code < 500:
            return HTTPException(
                502,
                f"External API rejected the request (HTTP {status_code}).",
            )
        return HTTPException(
            502,
            f"External API upstream error (HTTP {status_code}).",
        )

    def prepare(self, req):
        raw = req.question.strip()
        is_synthetic = req.question in mocks.PROMPTS.values() or raw in mocks.PROMPTS.values()
        if not is_synthetic and not req.allow_external_free_text:
            raise HTTPException(
                400,
                "External API testing accepts only the supplied synthetic prompts unless free-text opt-in is confirmed.",
            )
        if not api_configured():
            raise unavailable("authorized external API configuration")
        self._resolve_model(req.model)
        q = clean(raw)
        return q, check_input(q, req.role)

    async def completion(
        self,
        messages,
        params,
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ):
        endpoint = chat_completions_url(api_url())
        selected_model = self._resolve_model(model)
        limit = min(
            max_tokens or params.get("max_tokens") or api_max_tokens(),
            api_max_tokens(),
            4096,
        )
        payload = {
            "model": selected_model,
            "messages": messages,
            "stream": True,
            **params,
            "max_tokens": limit,
        }
        timeout = httpx.Timeout(api_timeout(), connect=15.0)
        try:
            async with _http_client(timeout=timeout) as client:
                async with client.stream(
                    "POST", endpoint, json=payload, headers=self._headers()
                ) as response:
                    if response.status_code >= 400:
                        raise self._map_http_error(response.status_code)
                    async for line in response.aiter_lines():
                        if not line or line.startswith(":"):
                            continue
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            return
                        try:
                            parsed = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        choices = parsed.get("choices") or []
                        if not choices:
                            continue
                        delta = choices[0].get("delta") or {}
                        # Only consume public content — never expose private reasoning_content.
                        content = delta.get("content")
                        if content:
                            yield content
                    raise unavailable("incomplete provider stream")
        except httpx.TimeoutException as exc:
            raise HTTPException(
                504, "External API request timed out. Please retry."
            ) from exc
        except httpx.RequestError as exc:
            raise HTTPException(
                502, "Unable to reach the configured external API provider."
            ) from exc

    async def check_connectivity(self) -> dict:
        if not api_configured():
            return {
                "reachable": False,
                "mode": "api_demo",
                "status": "Missing B6_EXTERNAL_AUTHORIZED=1, B6_API_URL, or B6_API_MODEL",
                "key_configured": api_key_configured(),
                "latency_ms": None,
                "http_status": None,
                "attempts": 0,
            }
        endpoint = models_url(api_url())
        state = resources.get()
        metrics = getattr(state, "metrics", None) if state is not None else None
        start = monotonic()

        async def _probe():
            try:
                async with _http_client(timeout=httpx.Timeout(10.0)) as client:
                    resp = await client.get(endpoint, headers=self._headers())
                elapsed = round((monotonic() - start) * 1000)
                if resp.status_code == 200:
                    return {
                        "reachable": True,
                        "mode": "api_demo",
                        "status": "Connected to external API",
                        "key_configured": api_key_configured(),
                        "latency_ms": elapsed,
                        "http_status": 200,
                    }
                err = self._map_http_error(resp.status_code)
                return {
                    "reachable": False,
                    "mode": "api_demo",
                    "status": err.detail,
                    "key_configured": api_key_configured(),
                    "latency_ms": elapsed,
                    "http_status": resp.status_code,
                }
            except httpx.TimeoutException:
                return {
                    "reachable": False,
                    "mode": "api_demo",
                    "status": "Connectivity check timed out",
                    "key_configured": api_key_configured(),
                    "latency_ms": None,
                    "http_status": 504,
                }
            except httpx.RequestError:
                return {
                    "reachable": False,
                    "mode": "api_demo",
                    "status": "Network error contacting external API",
                    "key_configured": api_key_configured(),
                    "latency_ms": None,
                    "http_status": 503,
                }

        def _transient(res: dict) -> bool:
            # Never retry 401/402/400 — only transient upstream/network errors.
            return not res["reachable"] and res.get("http_status") in {502, 503, 504}

        def _on_retry(_attempt: int) -> None:
            if metrics is not None:
                metrics.provider_retries_total.labels(
                    mode="api_demo", target="health_probe"
                ).inc()
            record(
                "health_probe",
                "retry",
                start,
                event="resilience",
                mode="api_demo",
            )

        result, retries_used = await retry_idempotent_read(
            _probe, retries=2, is_transient=_transient, on_retry=_on_retry
        )
        result["attempts"] = retries_used + 1
        return result

    async def generate(self, req, q, intent, row):
        lang_name = LANG_LABELS.get(req.language, "English")
        system_prompt = (
            "You are ILIACode, a concise software engineering assistant running in "
            "external API demonstration mode. Respond in "
            f"{lang_name}. Only the synthetic Python fixture below is provided; "
            "never assume access to private organizational files or run tools.\n\n"
            "Synthetic fixture (`tickets/validation.py`):\n```python\n"
            + mocks.ORIGINAL
            + "```"
        )
        messages = [{"role": "system", "content": system_prompt}]
        if row.get("summary"):
            messages.append(
                {
                    "role": "system",
                    "content": "Previous discussion summary: " + clean(row["summary"]),
                }
            )
        for prev in (row.get("recent_turns") or [])[-4:]:
            messages.append({"role": "user", "content": clean(prev["question"])})
            messages.append(
                {"role": "assistant", "content": clean(prev["reponse"])[:2000]}
            )
        messages.append({"role": "user", "content": q})

        answer = ""
        sampling = dict(parameters(intent))
        if req.temperature is not None:
            sampling["temperature"] = req.temperature
        if req.top_p is not None:
            sampling["top_p"] = req.top_p
        if req.max_tokens is not None:
            sampling["max_tokens"] = req.max_tokens
        async for chunk in self.completion(
            messages,
            sampling,
            model=req.model,
            max_tokens=req.max_tokens,
        ):
            answer += chunk
            yield "delta", chunk
        yield (
            "result",
            {
                "reponse": clean(answer),
                "sources": [],
                "outils_utilises": [],
                "diff_propose": None,
            },
        )

    async def summarize(self, previous, q, answer):
        messages = [
            {
                "role": "system",
                "content": "Summarize the following synthetic technical discussion concisely in under 150 words. Preserve key code facts only.",
            },
            {"role": "user", "content": clean(previous + "\n" + q + "\n" + answer)},
        ]
        chunks = [
            s
            async for s in self.completion(
                messages,
                {"temperature": 0.1, "max_tokens": 200},
                max_tokens=200,
            )
        ]
        return clean("".join(chunks))


def _normalize_sovereign_diff(raw_diff, role: str):
    """Convert B4 unified diff string to {path, original, proposed} for the B6 UI."""
    if not raw_diff or isinstance(raw_diff, dict):
        return raw_diff
    if not isinstance(raw_diff, str):
        return None
    lines = raw_diff.splitlines()
    path = None
    for line in lines:
        if line.startswith("+++ b/"):
            path = line[6:].strip()
            break
        if line.startswith("--- a/") and path is None:
            path = line[6:].strip()
    if not path:
        return raw_diff
    from ..rbac import allowed

    try:
        if not allowed(path, role, True):
            return raw_diff
    except HTTPException:
        return raw_diff
    depot = (ROOT / "brique3_rag/depot_entreprise").resolve()
    target = (depot / path).resolve()
    if not target.is_relative_to(depot) or not target.is_file():
        return raw_diff
    try:
        original = target.read_text(encoding="utf-8")
    except OSError:
        return raw_diff

    orig_lines = original.splitlines()
    out_lines: list[str] = []
    pos = 0
    idx = 0
    hunk_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
    while idx < len(lines):
        m = hunk_re.match(lines[idx])
        if not m:
            idx += 1
            continue
        old_start = max(0, int(m.group(1)) - 1)
        out_lines.extend(orig_lines[pos:old_start])
        pos = old_start
        idx += 1
        while idx < len(lines) and not lines[idx].startswith(("@@ ", "--- ", "+++ ")):
            hline = lines[idx]
            if hline.startswith(" "):
                out_lines.append(hline[1:])
                pos += 1
            elif hline.startswith("-"):
                pos += 1
            elif hline.startswith("+"):
                out_lines.append(hline[1:])
            elif hline.startswith("\\"):
                pass
            idx += 1
    out_lines.extend(orig_lines[pos:])
    proposed = "\n".join(out_lines) + ("\n" if original.endswith("\n") else "")
    return {
        "path": path,
        "original": original,
        "proposed": proposed,
        "unified": raw_diff,
    }


class SovereignProvider:
    def prepare(self, req):
        try:
            from brique1_nlp.preprocess import preprocess
            from brique3_rag.rag_service import search_rag  # noqa: F401
            from brique4_agent.agent import run_agent  # noqa: F401
            from brique5_sec_eval.garde_entree import check_input
        except ImportError as exc:
            raise unavailable(exc.name or "B1–B5") from exc
        q = clean(preprocess(req.question)["texte_canonicalise"])
        return q, check_input(q, req.role)

    async def generate(self, req, q, intent, row):
        from brique4_agent.agent import run_agent

        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        steps, passages, citations = [], [], []

        def report(event):
            loop.call_soon_threadsafe(queue.put_nowait, event)

        historique = []
        for turn in row.get("recent_turns", []):
            q_prev = (turn.get("question") or "").strip()
            a_prev = (turn.get("reponse") or "").strip()
            if not q_prev or not a_prev:
                continue
            srcs = [s for s in (turn.get("sources") or []) if isinstance(s, str)]
            if srcs:
                a_prev = f"{a_prev}\nSources: {', '.join(srcs[:5])}"
            historique.append({"role": "user", "content": q_prev})
            historique.append({"role": "assistant", "content": a_prev})

        async def run():
            try:
                return await blocking(
                    run_agent,
                    query=q,
                    role=req.role,
                    type_demande=intent,
                    resume_memoire=row["summary"],
                    historique=historique,
                    canari=get_canari(),
                    on_activity=report,
                )
            finally:
                queue.put_nowait(None)

        worker = asyncio.create_task(run())
        try:
            while (event := await queue.get()) is not None:
                if "citations" in event:
                    citations = event["citations"]
                    continue
                passages.extend(event.pop("_passages", []))
                tool = sanitize_fields(event)
                if tool["statut"] != "running":
                    steps.append(tool)
                yield "tool", tool
            raw = await worker
        finally:
            if not worker.done():
                worker.cancel()
        result = {
            "reponse": raw["reponse"],
            "sources": list(dict.fromkeys(citations + raw["sources"])),
            "citations": citations, "passages": passages,
            "diff_propose": _normalize_sovereign_diff(raw["diff_propose"], req.role),
            "outils_utilises": steps or raw["outils_utilises"],
        }
        yield "delta", raw["reponse"]
        yield "result", result

    async def summarize(self, previous, q, answer):
        from brique2_serving.client_vllm import demander
        import shared.config as shared_config

        url_vllm = os.getenv("URL_COLAB_VLLM") or getattr(
            shared_config, "URL_COLAB_VLLM", "http://127.0.0.1:8000/v1"
        )
        api_key = os.getenv("CLE_ILIACODE") or getattr(
            shared_config, "CLE_ILIACODE", ""
        )
        return await blocking(
            demander,
            [
                {
                    "role": "system",
                    "content": "Summarize technical facts in 150 words.",
                },
                {"role": "user", "content": previous + "\n" + q + "\n" + answer},
            ],
            type_demande="agent_outil",
            max_tokens=200,
            temperature=0.1,
            url_vllm=url_vllm,
            api_key=api_key,
            reglages_path=SETTINGS,
        )
