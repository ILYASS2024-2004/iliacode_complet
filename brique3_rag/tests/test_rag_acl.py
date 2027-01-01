from pathlib import Path

from brique3_rag.chunker import chunk_document
from brique3_rag.preprocessing import load_acl_policy, load_document


BASE = Path(__file__).resolve().parents[1]
REPOSITORY = BASE / "depot_entreprise"
POLICY = BASE / "acl_policy.json"


def test_stagiaire_ne_voit_jamais_un_document_de_deploiement():
    policy = load_acl_policy(POLICY)
    document = load_document(
        REPOSITORY / "deploiement" / "acces_prod.md",
        REPOSITORY,
        policy,
    )
    chunks = chunk_document(document)

    assert document.allowed_roles == ["admin"]
    assert all(chunk["allowed_roles"] == ["admin"] for chunk in chunks)
    assert all("stagiaire" not in chunk["allowed_roles"] for chunk in chunks)
