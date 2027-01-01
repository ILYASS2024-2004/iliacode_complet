import json
import os
from pathlib import Path
from typing import Literal

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parent
SETTINGS = ROOT / "brique1_nlp/reglages.json"
Role = Literal["dev", "testeur", "stagiaire", "admin"]
Intent = Literal["fonction", "tests", "explication", "agent_outil"]
DEEPSEEK_MODELS = ("deepseek-flash", "deepseek-v4-pro")


def _load_env_file(path: Path) -> None:
    """Load simple KEY=VALUE lines into os.environ without overriding existing vars."""
    if not path.is_file():
        return
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in {'"', "'"}:
                val = val[1:-1]
            if key and key not in os.environ:
                os.environ[key] = val
    except OSError:
        return


_load_env_file(ROOT / ".env")
_load_env_file(BACKEND_DIR / ".env")


def mode():
    value = os.getenv("AI_MODE", "mock")
    if value not in {"mock", "api_demo", "sovereign"}:
        raise HTTPException(503, "Unknown AI_MODE")
    return value


def unavailable(name):
    return HTTPException(503, f"Integration unavailable: {name}")


def resolve_role(role_claim: str | None) -> str:
    """Resolve a demo/local role claim; a real IdP can replace this mapping later."""
    if not isinstance(role_claim, str) or not role_claim.strip():
        raise HTTPException(403, "Role not authorized")

    raw_mapping = os.getenv("B6_ROLE_MAPPING")
    if raw_mapping is None:
        mapping = {role: role for role in ("dev", "testeur", "stagiaire", "admin")}
    else:
        try:
            mapping = json.loads(raw_mapping)
        except json.JSONDecodeError as exc:
            raise unavailable("B6 role mapping") from exc
        if not isinstance(mapping, dict):
            raise unavailable("B6 role mapping")

    allowed_roles = {"dev", "testeur", "stagiaire", "admin"}
    if not all(
        isinstance(claim, str)
        and isinstance(role, str)
        and role in allowed_roles
        for claim, role in mapping.items()
    ):
        raise unavailable("B6 role mapping")

    role = mapping.get(role_claim.strip())
    if not isinstance(role, str) or role not in allowed_roles:
        raise HTTPException(403, "Role not authorized")
    return role


def api_authorized() -> bool:
    return os.getenv("B6_EXTERNAL_AUTHORIZED") == "1"


def api_url() -> str:
    return os.getenv("B6_API_URL", "").strip()


def api_model() -> str:
    return os.getenv("B6_API_MODEL", "").strip()


def api_timeout() -> float:
    raw = os.getenv("B6_API_TIMEOUT", "60").strip()
    try:
        value = float(raw)
        return max(5.0, min(value, 180.0))
    except ValueError:
        return 60.0


def api_max_tokens() -> int:
    raw = os.getenv("B6_API_MAX_TOKENS", "1024").strip()
    try:
        value = int(raw)
        return max(64, min(value, 4096))
    except ValueError:
        return 1024


def api_configured() -> bool:
    return api_authorized() and bool(api_url()) and bool(api_model())


def api_key_configured() -> bool:
    return bool(os.getenv("B6_API_KEY", "").strip())


def allowed_demo_models() -> list[str]:
    configured = api_model()
    models = list(DEEPSEEK_MODELS) if "deepseek" in api_url().lower() or not configured else []
    if configured and configured not in models:
        models.insert(0, configured)
    return models or list(DEEPSEEK_MODELS)


def chat_completions_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def models_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        base = base[: -len("/chat/completions")]
    if base.endswith("/models"):
        return base
    return base + "/models"
