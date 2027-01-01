"""Tests réels B6/B4/B3, activés avec ILIACODE_LIVE_TESTS=1."""
import os

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.skipif(
    os.getenv("ILIACODE_LIVE_TESTS") != "1",
    reason="Nécessite le serveur vLLM et l’index RAG local",
)

QUERY = "TCK-1004 doublon connexion lente à Tanger espaces et majuscules"
ARCHIVE = "docs/historique_tickets.md"


def test_ticket_retrieved_from_archive():
    from brique3_rag.rag_service import search_rag

    passages = search_rag(QUERY, "dev", top_k=3)["passages"]
    assert any(p["source"] == ARCHIVE and "TCK-1004" in p["texte"] for p in passages)


@pytest.mark.parametrize(("question", "tool", "source", "answer"), [
    (
        "Utilise lire_fichier sur tickets/astreintes.py, symbole verifier_repos_minimal. "
        "Combien d'heures de repos faut-il ? Donne le nombre en chiffres.",
        "lire_fichier", "tickets/astreintes.py", "11",
    ),
    (
        f"Utilise chercher_dans_depot pour retrouver {QUERY}. Quel est le code erreur ?",
        "chercher_dans_depot", ARCHIVE, "ERR-TCK-014",
    ),
])
def test_sovereign_tool_answer(tmp_path, monkeypatch, question, tool, source, answer):
    from brique6_platform.backend.main import app

    monkeypatch.setenv("AI_MODE", "sovereign")
    monkeypatch.setenv("B6_DATA_DIR", str(tmp_path))
    with TestClient(app) as client:
        client.post("/api/identity").raise_for_status()
        session = client.post("/api/sessions", params={"role": "dev"})
        session.raise_for_status()
        response = client.post("/api/chat", json={
            "role": "dev", "session_id": session.json()["id"], "question": question,
        })
        response.raise_for_status()
        result = response.json()
    assert any(t["nom"] == tool and t["statut"] == "ok" for t in result["outils_utilises"]), result
    assert any(s.startswith(source + ":") for s in result["sources"]), result
    assert answer in result["reponse"], result
