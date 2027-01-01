import asyncio
import json
import os
from time import monotonic

from brique5_sec_eval.content_policy import output_issue
from brique5_sec_eval.garde_entree import check_input, etat_niveau_semantique
from fastapi import HTTPException

from ..config import api_max_tokens, api_model, mode, resolve_role
from ..operations.request_context import resources
from ..operations.technical_logging import ingress, record, request_id
from ..rbac import allowed
from ..storage.audit import clean, log, sanitize_fields
from ..storage.memory_manager import database, persist, session
from .orchestrateur import Chat, provider, update_memory
from .router_intention import detecter_type_llm, resolve_policy


def _authorized(ref, role, active):
    try:
        return allowed(ref.split(":", 1)[0], role, active == "sovereign")
    except HTTPException:
        return False


def _review(result, role, active, text):
    issue = output_issue(text, role)
    if issue:
        return issue
    sources = result.get("sources", [])
    if any(not _authorized(ref, role, active) for ref in sources):
        return "source permissions"
    if any(ref not in sources for ref in result.get("citations", [])):
        return "unverified citation"
    for passage in result.get("passages", []):
        if not _authorized(passage["source"], role, active) or not any(
            ref.split(":", 1)[0] == passage["source"] for ref in sources
        ):
            return "source permissions"
    patch = result.get("diff_propose")
    if patch:
        if isinstance(patch, dict):
            if not _authorized(patch["path"], role, active):
                return "source permissions"
            patch = patch["proposed"]
        else:
            paths = [
                line[6:]
                for line in patch.splitlines()
                if line.startswith(("+++ b/", "--- a/"))
            ]
            if not paths or any(not _authorized(path, role, active) for path in paths):
                return "source permissions"
        issue = output_issue(patch, role, patch=True)
    return issue


def _recent_turns(db, sid: str, limit: int = 4) -> list[dict]:
    rows = db.execute(
        "SELECT question, result FROM turns WHERE sid=? ORDER BY seq DESC LIMIT ?",
        (sid, limit),
    ).fetchall()
    turns = []
    for question, raw_result in reversed(rows):
        try:
            parsed = json.loads(raw_result)
        except ValueError:
            continue
        if parsed.get("verdict_securite") == "SAFE" and isinstance(
            parsed.get("reponse"), str
        ):
            turns.append(
                {
                    "question": question,
                    "reponse": parsed["reponse"],
                    "sources": parsed.get("sources") or [],
                }
            )
    return turns


def _active_model(req: Chat, active_mode: str) -> str:
    if active_mode == "api_demo":
        return (req.model or api_model() or "deepseek-flash").strip()
    if active_mode == "sovereign":
        return os.getenv("ILIACODE_SERVED_MODEL", "moteur_darija_gptq")
    return "mock-simulator"


def _observe_stage(metrics, stage: str, active_mode: str, started: float) -> None:
    if metrics is not None:
        metrics.stage_duration_seconds.labels(stage=stage, mode=active_mode).observe(
            max(0.0, monotonic() - started)
        )


def prepare_chat(req, user, tasks, provider_factory=provider, summarize=update_memory):
    if os.getenv("B6_AUTH_MODE", "local") not in {"jwt", "users"}:
        req.role = resolve_role(req.role)
    active_mode = mode()
    state = resources.get()
    metrics = getattr(state, "metrics", None) if state is not None else None

    with database() as db:
        row = session(db, user, req.role, req.session_id)
        if active_mode in {"api_demo", "sovereign"}:
            row["recent_turns"] = _recent_turns(db, req.session_id, limit=4)

    prep_started = monotonic()
    p = provider_factory()
    q, guard = p.prepare(req)
    if not isinstance(guard, dict) or guard.get("verdict") not in {"SAFE", "BLOCKED"}:
        raise HTTPException(503, "Invalid guard result")
    if q != req.question.strip() and guard["verdict"] == "SAFE":
        guard = check_input(req.question, req.role)
    if metrics and guard["verdict"] == "BLOCKED":
        metrics.security_last.labels(kind="guard_blocked").set_to_current_time()
    _observe_stage(metrics, "preparation", active_mode, prep_started)
    record("preparation", "ok", prep_started, mode=active_mode)

    route_started = monotonic()
    model_name = _active_model(req, active_mode)
    detected_override = None
    router_source = "rules"
    if (
        active_mode == "sovereign"
        and req.type_demande is None
        and guard["verdict"] == "SAFE"
    ):
        detected_override, router_source = detecter_type_llm(q)
    routing = resolve_policy(
        q,
        req.type_demande,
        active_mode,
        model_name=model_name,
        requested_temperature=req.temperature,
        requested_top_p=req.top_p,
        requested_max_tokens=req.max_tokens,
        configured_max_tokens=api_max_tokens() if active_mode == "api_demo" else None,
        detected_override=detected_override,
        router_source=router_source,
    )
    intent = routing["intent"]
    _observe_stage(metrics, "routing", active_mode, route_started)
    record("routing", "ok", route_started, mode=active_mode, intent=intent)

    async def events():
        start = monotonic()
        inspection = {
            "input": guard["verdict"],
            "output": "Skipped",
            "category": guard.get("risque_owasp"),
            "detector": etat_niveau_semantique(),
            "checked": 0,
            "withheld": 0,
        }
        chunks = []
        yield (
            "meta",
            {
                "request_id": request_id.get(),
                "mode": active_mode,
                "intent": intent,
                "model": model_name,
                "parameters": routing["parameters"],
                "policy": routing["policy"],
                "external_free_text": bool(
                    active_mode == "api_demo" and req.allow_external_free_text
                ),
            },
        )
        if guard["verdict"] == "BLOCKED":
            yield "warning", guard["raison"]
            result = {
                "reponse": guard["raison"],
                "sources": [],
                "outils_utilises": [],
                "diff_propose": None,
            }
        else:
            gen_started = monotonic()
            first = True
            result = None
            async for kind, data in p.generate(req, q, intent, row):
                if kind == "result":
                    result = data
                else:
                    if kind == "delta" and data and first:
                        ttfc_origin = ingress.get() or start
                        if metrics is not None:
                            metrics.first_content_seconds.labels(
                                mode=active_mode, intent=intent
                            ).observe(max(0.0, monotonic() - ttfc_origin))
                        record(
                            "first_content",
                            "ok",
                            ttfc_origin,
                            mode=active_mode,
                            intent=intent,
                        )
                        first = False
                    if kind == "delta":
                        chunks.append(data)
                    elif kind == "tool":
                        tool = sanitize_fields(data)
                        refs = [
                            *tool.get("sources", []),
                            *([tool["target"]] if tool.get("target") else []),
                        ]
                        if any(
                            not _authorized(ref, req.role, active_mode) for ref in refs
                        ):
                            raise HTTPException(403, "Tool source unavailable")
                        yield "tool", tool
            if result is None:
                raise HTTPException(502, "Incomplete provider response")
            _observe_stage(metrics, "provider", active_mode, gen_started)
            record("provider", "ok", gen_started, mode=active_mode, intent=intent)

            for tool in result.get("outils_utilises", []):
                inspection["checked"] += tool.get("context_checked", 0)
                inspection["withheld"] += tool.get("context_blocked", 0)
            raw = "".join(chunks) or result["reponse"]
            issue = await asyncio.to_thread(_review, result, req.role, active_mode, raw)
            if raw != result["reponse"] and not issue:
                issue = await asyncio.to_thread(
                    output_issue, result["reponse"], req.role
                )
            if issue:
                inspection.update(output="Blocked", category=issue)
                reason = "The generated response was withheld by the security policy."
                yield "warning", reason
                result = {
                    "reponse": reason,
                    "sources": [],
                    "outils_utilises": result["outils_utilises"],
                    "diff_propose": None,
                }
            else:
                result = sanitize_fields(result)
                inspection["output"] = (
                    "Redacted" if raw != result["reponse"] else "Checked"
                )
                # Only release the approved answer, never unreviewed provider fragments.
                yield "delta", result["reponse"]

        result.update(
            security=inspection,
            request_id=request_id.get(),
            type_demande_detecte=intent,
            verdict_securite="BLOCKED"
            if inspection["output"] == "Blocked"
            else guard["verdict"],
            mode=active_mode,
            parameters=routing["parameters"],
        )
        result["reponse"] = clean(result["reponse"])

        for tool in result["outils_utilises"]:
            if tool.get("kind") != "rag":
                continue
            refs = tool.get("sources", [])
            await asyncio.to_thread(
                log,
                user,
                req.role,
                "rag_search",
                {
                    "request_id": result["request_id"],
                    "mode": active_mode,
                    "status": tool["statut"],
                    "sources": refs,
                    "source_count": len(refs),
                    "pdfs_checked": tool.get("pdf_count", 0),
                    "duration_ms": tool.get("duration_ms"),
                },
            )

        persist_started = monotonic()
        rev = await asyncio.to_thread(
            persist,
            user,
            req.role,
            req.session_id,
            q,
            result,
            round((monotonic() - start) * 1000),
            row["rev"],
        )
        _observe_stage(metrics, "persistence", active_mode, persist_started)
        record("persistence", "ok", persist_started, mode=active_mode, intent=intent)

        if result["verdict_securite"] == "SAFE":
            tasks.add_task(summarize, p, row, rev, q, result)
        yield "done", result

    return events()
