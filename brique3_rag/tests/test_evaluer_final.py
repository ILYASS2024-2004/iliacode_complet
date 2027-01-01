from pathlib import Path

from brique3_rag import rag_service
from brique3_rag.eval_recall import load_chunks, load_gold
from brique3_rag.evaluer_final import METHODES, charger_alternatives, evaluer
from brique3_rag.tests.test_corpus_reel import BASE, corpus  # noqa: F401
from brique3_rag.tester_vitesse import recall_par_nombre


def test_alternatives_citent_le_vrai_corpus():
    ids = {pair["id"] for pair in load_gold(BASE / "paires_gold.json")["pairs"]}
    alternatives = charger_alternatives()
    assert set(alternatives) <= ids
    for passages in alternatives.values():
        for passage in passages:
            lignes = Path(BASE / "depot_entreprise" / passage["source"]).read_text(encoding="utf-8").splitlines()
            extrait = [ligne.strip() for ligne in lignes[passage["start_line"] - 1 : passage["end_line"]]]
            assert extrait == passage["quote"].splitlines()


def test_score_large_jamais_inferieur_au_strict(corpus):  # noqa: F811
    dossier, index = corpus

    class RerankerNeutre:
        def score(self, query, passages):
            return [0.0] * len(passages)

    index._reranker, index._reranker_checked = RerankerNeutre(), True
    try:
        gold, chunks = load_gold(BASE / "paires_gold.json"), load_chunks(dossier / "chunks.jsonl")
        rapport = {m: evaluer(index, gold, chunks, charger_alternatives(), m) for m in METHODES}
    finally:
        index._reranker, index._reranker_checked = None, False
    for lignes in rapport.values():
        assert len(lignes) == len(gold["pairs"])
        assert all(x[f"large@{k}"] >= x[f"strict@{k}"] for x in lignes for k in (1, 3, 5))
    # Un reranker neutre conserve l'ordre RRF.
    assert [x["strict@5"] for x in rapport["hybride+reranker"]] == [x["strict@5"] for x in rapport["hybride"]]


def test_nombre_de_passages_relus(corpus):  # noqa: F811
    dossier, index = corpus
    gold, chunks = load_gold(BASE / "paires_gold.json"), load_chunks(dossier / "chunks.jsonl")
    candidats = {
        p["question"]: [r.chunk for r in index.search(p["question"], "admin", 20, use_reranker=False)]
        for p in gold["pairs"]
    }
    neutres = {q: [0.0] * len(c) for q, c in candidats.items()}
    rapport = recall_par_nombre(gold, chunks, index.policy, candidats, neutres, charger_alternatives())
    # Des scores égaux conservent l'ordre RRF, quel que soit le nombre relu.
    assert len({tuple(x.values()) for x in rapport.values()}) == 1


def test_reranker_desactive_par_defaut_dans_l_api(corpus, monkeypatch):  # noqa: F811
    class RerankerInterdit:
        def score(self, query, passages):
            raise AssertionError("le reranker ne doit pas être appelé")

    index = corpus[1]
    monkeypatch.setattr(index, "_reranker", RerankerInterdit())
    monkeypatch.setattr(index, "_reranker_checked", True)
    monkeypatch.setattr(rag_service, "_get_index", lambda: index)
    assert len(rag_service.search_rag("SLA P1", "dev", top_k=5)["passages"]) == 5
