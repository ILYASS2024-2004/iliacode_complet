import json
from pathlib import PurePosixPath

from fastapi import HTTPException

from .config import ROOT, unavailable


def validate(path):
    if (
        not path
        or PurePosixPath(path).is_absolute()
        or any(x in {".", "..", ""} for x in path.split("/"))
        or "\\" in path
        or "\x00" in path
    ):
        raise HTTPException(400, "Invalid repository path")


def allowed(path, role, sovereign=False):
    validate(path)
    if sovereign:
        try:
            policy = json.loads(
                (ROOT / "brique3_rag/acl_policy.json").read_text(encoding="utf-8")
            )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise unavailable("B3 repository ACL") from exc
        if not isinstance(policy, dict):
            raise unavailable("B3 repository ACL")
        folders = [k for k in policy if k.endswith("/") and path.startswith(k)]
        if folders:
            roles = policy[max(folders, key=len)]
            return isinstance(roles, list) and role in roles
        if any(k.endswith("/") for k in policy):
            return False
        prefixes = policy.get(role)
        if not isinstance(prefixes, list) or not all(
            isinstance(x, str) for x in prefixes
        ):
            raise unavailable("B3 repository ACL")
        return any(path.startswith(p.rstrip("/") + "/") for p in prefixes)
    return not path.startswith("deploiement/") or role == "admin"
