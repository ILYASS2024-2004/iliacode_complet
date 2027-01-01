from pathlib import Path

from brique3_rag.preprocessing import (
    load_acl_policy,
    load_document,
    preprocess_repository,
    resolve_acl,
)


BASE = Path(__file__).resolve().parents[1]
REPOSITORY = BASE / "depot_entreprise"
POLICY = BASE / "acl_policy.json"


def test_repository_is_read_in_utf8():
    documents = preprocess_repository(REPOSITORY, POLICY)

    assert len(documents) == 34
    assert all(document.original_text for document in documents)
    assert any(
        document.source == "conftest.py"
        and "Permissions ACL indéterminées" in document.errors
        for document in documents
    )


def test_python_ast_is_preserved():
    policy = load_acl_policy(POLICY)
    document = load_document(
        REPOSITORY / "tickets" / "astreintes.py",
        REPOSITORY,
        policy,
    )

    assert document.ast_tree is not None
    assert "3ndo l-astreinte" in document.original_text


def test_acl_is_read_from_policy_not_hardcoded():
    policy = load_acl_policy(POLICY)

    assert resolve_acl("tickets/acces.py", policy) == [
        "admin", "dev", "stagiaire", "testeur"
    ]
    assert resolve_acl("facturation/calcul.py", policy) == [
        "admin", "dev", "testeur"
    ]
    assert resolve_acl("deploiement/acces_prod.md", policy) == ["admin"]
    assert resolve_acl("unknown/file.md", policy) == []
