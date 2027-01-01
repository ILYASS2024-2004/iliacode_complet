import json
import os
import re

from ..config import SETTINGS

VALID_INTENTS = ("fonction", "tests", "explication", "agent_outil")

INTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": list(VALID_INTENTS)},
    },
    "required": ["intent"],
    "additionalProperties": False,
}

_INTENT_SYSTEM_PROMPT = (
    "Tu es le routeur d'intention d'ILIACode. Classe la demande utilisateur "
    "(FR, EN, Darija ou Arabe, même avec fautes d'orthographe) dans EXACTEMENT une catégorie :\n"
    "- agent_outil : exécuter/lancer pytest, corriger/patcher un bug dans un fichier, "
    "chercher/lister/lire un fichier ou un ticket précis du dépôt.\n"
    "- tests : écrire, générer ou concevoir des tests unitaires / pytest / cas de test.\n"
    "- fonction : écrire, créer, coder ou implémenter une fonction, classe ou script.\n"
    "- explication : expliquer du code, résumer, répondre à une question conceptuelle, "
    "saluer ou discuter.\n"
    'Réponds uniquement en JSON : {"intent":"..."}'
)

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


def detecter_type_llm(question: str, *, timeout: float = 4.0) -> tuple[str, str]:
    """Classifie l'intention via vLLM avec JSON Schema déterministe (repli regex si indisponible)."""
    text = (question or "").strip()
    if not text:
        return "explication", "rules_fallback"
    try:
        from brique2_serving.client_vllm import demander
        import shared.config as shared_config

        url_vllm = os.getenv("URL_COLAB_VLLM") or getattr(
            shared_config, "URL_COLAB_VLLM", "http://127.0.0.1:8000/v1"
        )
        api_key = os.getenv("CLE_ILIACODE") or getattr(
            shared_config, "CLE_ILIACODE", ""
        )
        raw = demander(
            [
                {"role": "system", "content": _INTENT_SYSTEM_PROMPT},
                {"role": "user", "content": text[:1000]},
            ],
            type_demande="agent_outil",
            schema_json=INTENT_SCHEMA,
            schema_name="iliacode_intent",
            temperature=0.0,
            max_tokens=24,
            timeout=timeout,
            url_vllm=url_vllm,
            api_key=api_key,
            reglages_path=SETTINGS,
        )
        parsed = json.loads(raw)
        intent = parsed.get("intent") if isinstance(parsed, dict) else None
        if intent in VALID_INTENTS:
            return intent, "llm"
    except Exception:
        pass
    return detecter_type(text), "rules_fallback"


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
    detected_override: str | None = None,
    router_source: str = "rules",
) -> dict:
    """Resolve intent and sampling parameters in one place without inventing unknown engine facts."""
    detected_intent = (
        detected_override
        if detected_override in VALID_INTENTS
        else detecter_type(question)
    )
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
            "router_source": "user" if requested_intent else router_source,
            "generation_profile": generation_profile,
            "model_requested": model_name if active_mode == "api_demo" else None,
            "max_tokens_effective": effective_max_tokens,
            "applied_settings_known": active_mode == "api_demo",
        },
    }
