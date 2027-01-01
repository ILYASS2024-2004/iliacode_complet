"""Compare ChromaDB seul, BM25 seul et la fusion RRF sur le même index et le même Gold.

Usage, depuis la racine du projet, après la construction de l'index :
    python -m brique3_rag.comparer_methodes
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Sequence

from .eval_recall import DEFAULT_CUTOFFS, DEFAULT_ROLES, evaluate_recall, load_chunks, load_gold
from .index_hybride import HybridSearchIndex

BASE_DIR = Path(__file__).resolve().parent
METHODES = ("chromadb", "bm25", "hybride")


def creer_retriever(index: HybridSearchIndex, role: str, methode: str):
    """Retourne un classement d'une seule méthode, avec la même ACL que la production."""
    if methode not in METHODES:
        raise ValueError(f"méthode inconnue : {methode!r}")

    def retrieve(question: str, _candidats: Sequence[dict], limite: int) -> list[dict]:
        if methode == "hybride":
            return [
                r.chunk
                for r in index.search(
                    question,
                    role,
                    top_k=limite,
                    use_reranker=False,
                )
            ]
        # L'union des deux listes tient dans 2 * candidate_k : aucun rang n'est perdu.
        resultats = index.search(
            question,
            role,
            top_k=2 * index.candidate_k,
            use_reranker=False,
        )
        champ = "vector_rank" if methode == "chromadb" else "bm25_rank"
        classes = [r for r in resultats if getattr(r, champ) is not None]
        classes.sort(key=lambda r: getattr(r, champ))
        return [r.chunk for r in classes[:limite]]

    return retrieve


def comparer(index: HybridSearchIndex, gold: dict, chunks: Sequence[dict], role: str) -> dict:
    """Mesure les trois méthodes pour un rôle, au total et par langue."""
    rapport = {}
    for methode in METHODES:
        questions = evaluate_recall(
            gold, chunks, index.policy, roles=[role], retriever=creer_retriever(index, role, methode)
        )["by_role"][role]["questions"]
        groupes = defaultdict(list)
        for question in questions:
            groupes["TOTAL"].append(question)
            groupes[question["language"]].append(question)
        rapport[methode] = {
            langue: {
                "questions": len(groupe),
                **{
                    f"recall@{k}": round(
                        sum(q["metrics"][f"recall@{k}"]["value"] for q in groupe) / len(groupe), 4
                    )
                    for k in DEFAULT_CUTOFFS
                },
            }
            for langue, groupe in sorted(groupes.items())
        }
    return rapport


def main() -> None:
    parser = argparse.ArgumentParser(description="ChromaDB vs BM25 vs hybride, par langue")
    parser.add_argument("--role", choices=DEFAULT_ROLES, default="admin")
    parser.add_argument("--output", type=Path, default=BASE_DIR / "data_index" / "comparaison_methodes.json")
    args = parser.parse_args()

    index = HybridSearchIndex(BASE_DIR / "data_index" / "hybrid_index", BASE_DIR / "acl_policy.json")
    index.load()
    rapport = comparer(
        index,
        load_gold(BASE_DIR / "paires_gold.json"),
        load_chunks(BASE_DIR / "data_index" / "chunks.jsonl"),
        args.role,
    )
    print(f"{'Méthode':<10} {'Langue':<10} {'n':>3}   R@1    R@3    R@5")
    for methode, langues in rapport.items():
        for langue, m in langues.items():
            print(
                f"{methode:<10} {langue:<10} {m['questions']:>3}  "
                f"{m['recall@1']:.3f}  {m['recall@3']:.3f}  {m['recall@5']:.3f}"
            )
    args.output.write_text(json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Rapport : {args.output}")


if __name__ == "__main__":
    main()
