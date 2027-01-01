import re

from ..config import SETTINGS

_AGENT_OUTIL_RE = re.compile(
    r"\b(?:run|lance\w*|ex[ée]cut\w*|pytest|corrig\w*|fix\w*|patch\w*|r[ée]par\w*|"
    r"selleh|salla7|chgh?el|search|cherch\w*|lister|lis|lire\s+(?:le\s+)?fichier|"
    r"inspect\w*|ouvre|diff)\b|propos\w*\s+(?:une\s+|un\s+)?(?:correct\w*|patch|diff)|"
    r"شغل|صلح|صلّح",
    re.I,
)
_TESTS_RE = re.compile(
    r"test\w*|unitaire|assert|اختبار|جرّب|jerr?eb|jereb",
    re.I,
)
_EXPLICATION_RE = re.compile(
    r"expli[qu]{2}\w*|explain|chre[7h]|chra[7h]|شرح|فسر|d[ée]cri\w*|r[ée]sum\w*|"
    r"what\s+does|que\s+fait|[àa]\s+quoi\s+sert|comment\s+fonctionne|c'?est\s+quoi|"
    r"pourquoi|ach\s+katdir|chno\s+katdir|que\s+s'?est-il",
    re.I,
)
_CREATION_RE = re.compile(
    r"\b(?:[ée]cri\w*|cr[ée]e\w*|cr[ée]er|write|impl[ée]ment\w*|g[ée]n[èe]r\w*|"
    r"cod[ae]r|kteb|sawb)\b|كتب|صاوب",
    re.I,
)
_FONCTION_RE = re.compile(
    r"fonctio\w*|function|\bdef\s+\w|[ée]cri\w*|cr[ée]e\w*|cr[ée]er|write|"
    r"impl[ée]ment\w*|g[ée]n[èe]r\w*|code\s+(?:de\s+la|d'une|une|un)|kteb|كتب|دالة|صاوب|sawb",
    re.I,
)


def detecter_type(question: str) -> str:
    """Route la demande vers l'intention la plus pertinente (FR/EN/Darija/AR, tolérant aux fautes)."""
    text = (question or "").strip()
    if not text:
        return "explication"
    if _AGENT_OUTIL_RE.search(text):
        return "agent_outil"
    if _TESTS_RE.search(text):
        return "tests"
    # "explique la fonction" / "chre7 liya l-fonction" -> explication (sauf verbe explicite d'écriture)
    if _EXPLICATION_RE.search(text) and not _CREATION_RE.search(text):
        return "explication"
    if _FONCTION_RE.search(text):
        return "fonction"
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
