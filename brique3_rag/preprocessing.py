"""Prétraitement non destructif des documents de la Brique 3."""

from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path


SUPPORTED_EXTENSIONS = {".py", ".md"}
ALLOWED_ROLES = {"admin", "dev", "testeur", "stagiaire"}


@dataclass
class PreprocessedDocument:
    source: str
    document_id: str
    file_type: str
    original_text: str
    processed_text: str
    start_line_count: int
    allowed_roles: list[str]
    ast_tree: ast.Module | None = None
    errors: list[str] = field(default_factory=list)


def normalize_line_endings(text: str) -> str:
    """Normalise les fins de ligne sans changer le nombre de lignes."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def clean_controlled_whitespace(text: str) -> str:
    """Normalise les fins de ligne sans supprimer d'espaces ni de contenu."""
    return normalize_line_endings(text)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_acl_policy(policy_path: str | Path) -> dict[str, list[str]]:
    path = Path(policy_path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Le fichier ACL doit contenir un objet JSON")
    policy: dict[str, list[str]] = {}
    for prefix, roles in raw.items():
        if not isinstance(prefix, str) or not isinstance(roles, list):
            raise ValueError("Format ACL invalide")
        normalized_prefix = prefix.replace("\\", "/").strip("/")
        if not normalized_prefix or any(
            not isinstance(role, str) or role not in ALLOWED_ROLES
            for role in roles
        ):
            raise ValueError(f"Entrée ACL invalide pour {prefix!r}")
        if len(set(roles)) != len(roles):
            raise ValueError(f"Rôle ACL dupliqué pour {prefix!r}")
        if normalized_prefix in policy:
            raise ValueError(f"Préfixe ACL dupliqué après normalisation: {prefix!r}")
        policy[normalized_prefix] = sorted(roles)
    return policy


def resolve_acl(source: str, policy: dict[str, list[str]]) -> list[str]:
    """Refuse par défaut tout chemin sans correspondance ACL exacte ou préfixée."""
    normalized = source.replace("\\", "/").strip("/")
    matches = [
        (prefix, roles)
        for prefix, roles in policy.items()
        if normalized.startswith(prefix + "/") or normalized == prefix
    ]
    if not matches:
        return []
    _, roles = max(matches, key=lambda item: len(item[0]))
    return roles


def load_document(
    file_path: str | Path,
    repository_root: str | Path,
    acl_policy: dict[str, list[str]],
) -> PreprocessedDocument:
    path = Path(file_path)
    root = Path(repository_root)
    source = path.resolve().relative_to(root.resolve()).as_posix()
    data = path.read_bytes()

    original_text = data.decode("utf-8")
    errors: list[str] = []

    processed_text = clean_controlled_whitespace(original_text)
    tree: ast.Module | None = None
    if path.suffix.lower() == ".py":
        try:
            tree = ast.parse(original_text, filename=source)
        except SyntaxError as exc:
            errors.append(
                f"Syntaxe Python invalide à la ligne {exc.lineno}: {exc.msg}"
            )

    allowed_roles = resolve_acl(source, acl_policy)
    if not allowed_roles:
        errors.append("Permissions ACL indéterminées")

    return PreprocessedDocument(
        source=source,
        document_id=sha256_text(original_text),
        file_type=path.suffix.lower().lstrip("."),
        original_text=original_text,
        processed_text=processed_text,
        start_line_count=len(original_text.splitlines()),
        allowed_roles=allowed_roles,
        ast_tree=tree,
        errors=errors,
    )


def preprocess_repository(
    repository_root: str | Path,
    acl_policy_path: str | Path,
) -> list[PreprocessedDocument]:
    root = Path(repository_root)
    policy = load_acl_policy(acl_policy_path)
    documents: list[PreprocessedDocument] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        try:
            documents.append(load_document(path, root, policy))
        except (OSError, UnicodeDecodeError) as exc:
            source = path.resolve().relative_to(root.resolve()).as_posix()
            allowed_roles = resolve_acl(source, policy)
            documents.append(PreprocessedDocument(
                source=source,
                document_id=sha256_text(""),
                file_type=path.suffix.lower().lstrip("."),
                original_text="",
                processed_text="",
                start_line_count=0,
                allowed_roles=allowed_roles,
                errors=[f"{type(exc).__name__}: {exc}"],
            ))
    return documents
