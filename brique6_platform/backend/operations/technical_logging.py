"""Journal technique à champs fermés, indépendant de l'audit métier.

Ne journalise jamais de prompt, réponse générée, clé API, cookie, session_id,
URL avec paramètres de requête, exception brute ni code privé.
"""
import json
import logging
from contextvars import ContextVar
from datetime import datetime, timezone
from time import monotonic

request_id = ContextVar("b6_request_id", default="")
ingress = ContextVar("b6_ingress", default=0.0)
logger = logging.getLogger("uvicorn.error.b6")

ALLOWED_STAGES = {
    "admission",
    "preparation",
    "routing",
    "provider",
    "first_content",
    "persistence",
    "termination",
    "summary",
    "health_probe",
    "circuit",
}
ALLOWED_OUTCOMES = {
    "ok",
    "success",
    "blocked",
    "error",
    "timeout",
    "conflict",
    "cancelled",
    "rejected",
    "retry",
    "open",
    "half_open",
    "closed",
}
ALLOWED_MODES = {"mock", "api_demo", "sovereign", ""}
ALLOWED_INTENTS = {"fonction", "tests", "explication", "agent_outil", ""}


def _bound(value: str | None, allowed: set[str], fallback: str = "") -> str:
    return value if isinstance(value, str) and value in allowed else fallback


def record(
    stage: str,
    outcome: str,
    started: float,
    *,
    event: str = "orchestration",
    mode: str = "",
    intent: str = "",
    error_code: str = "",
) -> dict:
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id.get(),
        "event": event if event in {"orchestration", "resilience", "summary"} else "orchestration",
        "stage": _bound(stage, ALLOWED_STAGES, "other"),
        "outcome": _bound(outcome, ALLOWED_OUTCOMES, "error"),
        "duration_ms": max(0.0, round((monotonic() - started) * 1000, 2)),
    }
    safe_mode = _bound(mode, ALLOWED_MODES, "")
    if safe_mode:
        payload["mode"] = safe_mode
    safe_intent = _bound(intent, ALLOWED_INTENTS, "")
    if safe_intent:
        payload["intent"] = safe_intent
    if error_code and error_code.replace("_", "").isalnum() and len(error_code) <= 32:
        payload["error_code"] = error_code
    logger.info(json.dumps(payload, separators=(",", ":")))
    return payload
