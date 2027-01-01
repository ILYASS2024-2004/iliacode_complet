import re

from ..config import SETTINGS

INTENT_RULES = (
    (
        "agent_outil",
        r"run|lance|شغل|chgh?el|corrig|fix|répar|selleh|صلح|صلّح|search|cherche",
    ),
    ("tests", r"test|اختبار|جرّب|jerr?eb|jereb"),
    ("fonction", r"fonction|function|write|implément|kteb|كتب|دالة"),
)


def detecter_type(question):
    for intent, pattern in INTENT_RULES:
        if re.search(pattern, question, re.I):
            return intent
    return "explication"


def parameters(intent):
    from brique2_serving.client_vllm import charger_reglages

    return charger_reglages(SETTINGS)[intent]


def resolve_policy(
    question: str,
    requested_intent: str | None,
    active_mode: str,
    *,
    model_name: str,
    requested_temperature: float | None = None,
    requested_top_p: float | None = None,
    requested_max_tokens: int | None = None,
    configured_max_tokens: int | None = None,
) -> dict:
    """Resolve intent and sampling parameters in one place without inventing unknown engine facts."""
    detected_intent = detecter_type(question)
    resolved_intent = requested_intent or detected_intent
    resolved_params = dict(parameters(resolved_intent))
    if requested_temperature is not None:
        resolved_params["temperature"] = round(float(requested_temperature), 2)
    if requested_top_p is not None:
        resolved_params["top_p"] = round(float(requested_top_p), 2)
    if requested_max_tokens is not None:
        resolved_params["max_tokens"] = int(requested_max_tokens)
    generation_profile = {
        "mock": None,
        "api_demo": resolved_intent,
        "sovereign": "agent_outil",
    }.get(active_mode)

    effective_max_tokens = None
    if active_mode == "api_demo":
        base_limit = (
            requested_max_tokens
            or resolved_params.get("max_tokens")
            or configured_max_tokens
        )
        if base_limit is not None and configured_max_tokens is not None:
            effective_max_tokens = min(int(base_limit), int(configured_max_tokens), 4096)
        elif base_limit is not None:
            effective_max_tokens = min(int(base_limit), 4096)

    return {
        "intent": resolved_intent,
        "parameters": resolved_params,
        "policy": {
            "requested_intent": requested_intent,
            "detected_intent": detected_intent,
            "resolved_intent": resolved_intent,
            "generation_profile": generation_profile,
            "model_requested": model_name if active_mode == "api_demo" else None,
            "max_tokens_effective": effective_max_tokens,
            "applied_settings_known": active_mode == "api_demo",
        },
    }
