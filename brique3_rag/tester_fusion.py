"""Essaie d'autres réglages de la fusion RRF sans modifier la recherche de production.

Usage, depuis la racine du projet, après la construction de l'index :
    python -m brique3_rag.tester_fusion
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from rank_bm25 import BM25Okapi

from .eval_recall import evaluate_recall, load_chunks, load_gold, tokenize
from .index_hybride import HybridSearchIndex

BASE_DIR = Path(__file__).resolve().parent
MOTS_VIDES = frozenset(
    "le la les l un une des du de d et ou a à au aux en dans sur est sont il on qui que quoi quel "
    "quelle quels quelles comment combien pour par si se ce ne pas the an of to is are do does how what "
    "which who when where why in on for and with it be must was did wach ch7al fin chno chmen imta kifach "
    "chkoun f w dyal mn li had chi 3la واش شحال فين شنو شكون إمتى كيفاش علاش هي هو ديال ف من على و".split()
)
# (nom, poids de ChromaDB, poids de BM25, retirer les mots vides de BM25)
REGLAGES = (
    ("ChromaDB seul", 1, 0, False),
    ("BM25 seul", 0, 1, False),
    ("Hybride actuel", 1, 1, False),
    ("Hybride, Chroma x2", 2, 1, False),
    ("Hybride, Chroma x3", 3, 1, False),
    ("Hybride, sans mots vides", 1, 1, True),
    ("Chroma x2, sans mots vides", 2, 1, True),
    ("Chroma x3, sans mots vides", 3, 1, True),
)


def _rangs_sans_mots_vides(index: HybridSearchIndex, role: str, question: str, cache: dict) -> dict[str, int]:
    donnees = index._role_data[role]
    if role not in cache:
        textes = [[m for m in mots if m not in MOTS_VIDES] for mots in donnees["tokens"]]
        cache[role] = (textes, BM25Okapi(textes))
    textes, bm25 = cache[role]
    mots = [m for m in tokenize(question) if m not in MOTS_VIDES]
    if not mots:
        return {}
    scores = bm25.get_scores(mots)
    presents = [i for i, t in enumerate(textes) if set(mots) & set(t)]
    presents.sort(key=lambda i: (-float(scores[i]), i))
    return {donnees["chunks"][i]["chunk_id"]: rang for rang, i in enumerate(presents, 1)}


def mesurer(index: HybridSearchIndex, gold: dict, chunks: Sequence[dict], role: str = "admin") -> list[dict]:
    """Retourne le recall de chaque réglage, à partir des mêmes rangs."""
    index._ensure_loaded()
    par_id = {chunk["chunk_id"]: chunk for chunk in index._role_data[role]["chunks"]}
    limite, k, cache, rangs = index.candidate_k, index.rrf_k, {}, {}
    for pair in gold["pairs"]:
        question = pair["question"]
        # top_k = tout le corpus du rôle : les deux classements sont complets.
        resultats = index.search(
            question,
            role,
            top_k=len(par_id),
            use_reranker=False,
        )
        rangs[question] = (
            {r.chunk["chunk_id"]: r.vector_rank for r in resultats if r.vector_rank},
            {r.chunk["chunk_id"]: r.bm25_rank for r in resultats if r.bm25_rank},
            _rangs_sans_mots_vides(index, role, question, cache),
        )

    lignes = []
    for nom, poids_chroma, poids_bm25, filtrer in REGLAGES:

        def classer(question, _candidats, nombre, pc=poids_chroma, pb=poids_bm25, f=filtrer):
            chroma, bm25, bm25_filtre = rangs[question]
            scores: dict[str, float] = {}
            for poids, liste in ((pc, chroma), (pb, bm25_filtre if f else bm25)):
                for identifiant, rang in liste.items():
                    if poids and rang <= limite:
                        scores[identifiant] = scores.get(identifiant, 0.0) + poids / (k + rang)
            ordre = sorted(scores, key=lambda i: (-scores[i], i))
            return [par_id[i] for i in ordre[:nombre]]

        questions = evaluate_recall(gold, chunks, index.policy, roles=[role], retriever=classer)["by_role"][role][
            "questions"
        ]
        lignes.append({
            "reglage": nom,
            "questions": len(questions),
            **{
                f"recall@{c}": sum(q["metrics"][f"recall@{c}"]["value"] for q in questions) / len(questions)
                for c in (1, 3, 5)
            },
        })
    return lignes


def main() -> None:
    index = HybridSearchIndex(BASE_DIR / "data_index" / "hybrid_index", BASE_DIR / "acl_policy.json")
    lignes = mesurer(
        index,
        load_gold(BASE_DIR / "paires_gold.json"),
        load_chunks(BASE_DIR / "data_index" / "chunks.jsonl"),
    )
    print(f"{'Réglage':<28}   R@1    R@3    R@5   ({lignes[0]['questions']} questions, rôle admin)")
    for x in lignes:
        print(f"{x['reglage']:<28}  {x['recall@1']:.3f}  {x['recall@3']:.3f}  {x['recall@5']:.3f}")


if __name__ == "__main__":
    main()
