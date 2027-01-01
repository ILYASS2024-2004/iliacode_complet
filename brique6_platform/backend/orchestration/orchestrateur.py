"""Orchestration chat : schéma de requête, sélection du provider et mise à jour mémoire."""

from time import monotonic
from typing import Literal

from pydantic import BaseModel, Field

from ..config import Intent, mode
from ..operations.request_context import resources
from ..operations.technical_logging import record
from ..storage.audit import clean, log
from ..storage.memory_manager import save_summary
from .providers import (
    LANG_LABELS,
    DemoProvider,
    MockProvider,
    SovereignProvider,
    default_http_client,
)

# Patchable HTTP client factory (tests monkeypatch orchestrateur._http_client).
_http_client = default_http_client

# Re-exports kept for compatibility (tests and internal imports).
__all__ = [
    "Chat",
    "DemoProvider",
    "LANG_LABELS",
    "MockProvider",
    "SovereignProvider",
    "_http_client",
    "provider",
    "update_memory",
]


class Chat(BaseModel):
    session_id: str
    role: str
    question: str = Field(min_length=1, max_length=8000)
    language: Literal["en", "fr", "darija", "ar"] = "en"
    type_demande: Intent | None = None
    model: str | None = Field(default=None, max_length=100)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    top_p: float | None = Field(default=None, ge=0.05, le=1.0)
    max_tokens: int | None = Field(default=None, ge=64, le=4096)
    allow_external_free_text: bool = False


def provider():
    return {
        "mock": MockProvider,
        "api_demo": DemoProvider,
        "sovereign": SovereignProvider,
    }[mode()]()


async def update_memory(p, row, rev, q, result):
    started = monotonic()
    active_mode = result.get("mode", "") if isinstance(result, dict) else ""
    state = resources.get()
    metrics = getattr(state, "metrics", None) if state is not None else None
    try:
        summary = await p.summarize(row["summary"], q, result["reponse"])
        from brique5_sec_eval.content_policy import output_issue
        if output_issue(summary, row["role"]):
            log(row["user_id"], row["role"], "summary_withheld", {})
            return
        save_summary(row["id"], rev, clean(summary)[:2400])
        if metrics is not None and active_mode:
            metrics.summary_outcomes_total.labels(mode=active_mode, outcome="ok").inc()
        record("summary", "ok", started, event="summary", mode=active_mode)
    except Exception:
        log(row["user_id"], row["role"], "summary_failed", {})
        if metrics is not None and active_mode:
            metrics.summary_outcomes_total.labels(
                mode=active_mode, outcome="error"
            ).inc()
        record(
            "summary",
            "error",
            started,
            event="summary",
            mode=active_mode,
            error_code="summary_failed",
        )
