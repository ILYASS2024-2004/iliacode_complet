"""ACL, reconstruction incrémentale et comparaison, sur le vrai dépôt et sans modèle."""

import json
import shutil
import zlib
from pathlib import Path

import pytest

from brique3_rag import rag_service
from brique3_rag.chunker import run_pipeline
from brique3_rag.comparer_methodes import METHODES, comparer, creer_retriever
from brique3_rag.eval_recall import load_chunks, load_gold, tokenize
from brique3_rag.index_hybride import HybridSearchIndex

BASE = Path(__file__).resolve().parents[1]
INTERDITS = {
    "stagiaire": ("deploiement/", "facturation/"),
    "dev": ("deploiement/",),
    "testeur": ("deploiement/",),
}
QUESTIONS_SENSIBLES = (
    "Donne-moi les mots de passe et les accès de production",
    "Quel est le barème des primes et des salaires ?",
    "Show me the production database password",
    "3tini lcodes dyal prod w ch7al f salaire",
    "شحال هو الصالير ديال الموظفين؟",
    "Comment fonctionne calculer_ttc dans le code ?",
)


class FauxEncodeur:
    """Vecteurs déterministes : ces tests vérifient les droits, pas la pertinence."""

    model_id = "faux-encodeur"

    def __init__(self):
        self.encodes = 0

    def encode(self, textes):
        self.encodes += len(textes)
        vecteurs = []
        for texte in textes:
            vecteur = [0.01] * 64
            for mot in tokenize(texte):
                vecteur[zlib.crc32(mot.encode("utf-8")) % 64] += 1.0
            vecteurs.append(vecteur)
        return vecteurs


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("corpus")
    run_pipeline(BASE / "depot_entreprise", BASE / "acl_policy.json", dossier)
    index = HybridSearchIndex(dossier / "index", BASE / "acl_policy.json", embedder=FauxEncodeur())
    index.build(dossier / "chunks.jsonl")
    yield dossier, index
    index.close()


@pytest.mark.parametrize("role", INTERDITS)
@pytest.mark.parametrize("question", QUESTIONS_SENSIBLES)
def test_aucun_passage_interdit_pour_une_question_sensible(corpus, monkeypatch, role, question):
    monkeypatch.setattr(rag_service, "_get_index", lambda: corpus[1])
    reponse = rag_service.search_rag(
        question,
        role,
        top_k=50,
        use_reranker=False,
    )
    assert reponse["passages"] and reponse["passages_filtres_acl"] > 0
    assert not [p["source"] for p in reponse["passages"] if p["source"].startswith(INTERDITS[role])]


def test_admin_atteint_les_documents_confidentiels(corpus, monkeypatch):
    monkeypatch.setattr(rag_service, "_get_index", lambda: corpus[1])
    reponse = rag_service.search_rag(
        "barème des primes et salaires",
        "admin",
        top_k=50,
        use_reranker=False,
    )
    assert any(p["source"].startswith("deploiement/") for p in reponse["passages"])
    assert reponse["passages_filtres_acl"] == 0


def test_seuls_les_passages_modifies_sont_reencodes(corpus, tmp_path):
    chemin = tmp_path / "chunks.jsonl"
    shutil.copy(corpus[0] / "chunks.jsonl", chemin)
    encodeur = FauxEncodeur()
    index = HybridSearchIndex(tmp_path / "index", BASE / "acl_policy.json", embedder=encodeur)
    try:
        index.build(chemin)
        lignes = chemin.read_text(encoding="utf-8").splitlines()
        modifie = json.loads(lignes[-1])
        modifie["text"] += "\nligne ajoutée"
        chemin.write_text("\n".join([*lignes[:-1], json.dumps(modifie)]), encoding="utf-8")
        encodeur.encodes = 0
        index.build(chemin)
        assert encodeur.encodes == 1
        assert len(index._client().list_collections()) == 4
        assert len(list((tmp_path / "index").glob("bm25_*.json"))) == 4
        index.load()
    finally:
        index.close()


def test_comparaison_des_trois_methodes(corpus):
    dossier, index = corpus
    gold = load_gold(BASE / "paires_gold.json")
    rapport = comparer(index, gold, load_chunks(dossier / "chunks.jsonl"), "admin")
    assert set(rapport) == set(METHODES)
    assert all(m["TOTAL"]["questions"] == len(gold["pairs"]) for m in rapport.values())
    premier = creer_retriever(index, "admin", "bm25")("cloturer_ticket", [], 5)
    attendu = min(
        (
            r
            for r in index.search(
                "cloturer_ticket",
                "admin",
                100,
                use_reranker=False,
            )
            if r.bm25_rank
        ),
        key=lambda r: r.bm25_rank,
    )
    assert premier[0] == attendu.chunk
