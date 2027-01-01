"""Évaluation finale : quatre méthodes, score strict et score avec alternatives.

Usage, depuis la racine du projet :
    python -m brique3_rag.evaluer_final
"""

from __future__ import annotations

import json
import time
import warnings
from collections.abc import Sequence
from pathlib import Path

from .comparer_methodes import creer_retriever
from .eval_recall import evaluate_recall, load_chunks, load_gold
from .index_hybride import HybridSearchIndex

BASE_DIR = Path(__file__).resolve().parent
CUTOFFS = (1, 3, 5)
METHODES = ("chromadb", "bm25", "hybride", "hybride+reranker")


def charger_alternatives(chemin: Path = BASE_DIR / "gold_alternatives.json") -> dict[str, list[dict]]:
    return json.loads(chemin.read_text(encoding="utf-8"))["alternatives"]


def _touche(citation: dict, passage: dict) -> bool:
    return (
        citation["source"] == passage["source"]
        and citation["start_line"] <= passage["end_line"]
        and citation["end_line"] >= passage["start_line"]
    )


def evaluer(
    index: HybridSearchIndex,
    gold: dict,
    chunks: Sequence[dict],
    alternatives: dict[str, list[dict]],
    methode: str,
    role: str = "admin",
    afficher: bool = False,
) -> list[dict]:
    """Retourne, par question, les scores strict et large ainsi que le temps."""
    if methode == "hybride+reranker":
        if index._get_reranker() is None:
            raise RuntimeError("Reranker absent : voir la commande de téléchargement dans le README.")
        retriever = index.as_retriever(role, use_reranker=True)
    else:
        retriever = creer_retriever(index, role, methode)
    retriever("échauffement", chunks, max(CUTOFFS))

    lignes = []
    for numero, pair in enumerate(gold["pairs"], 1):
        debut = time.perf_counter()
        resultat = evaluate_recall({"pairs": [pair]}, chunks, index.policy, [role], CUTOFFS, retriever)
        secondes = time.perf_counter() - debut
        questions = resultat["by_role"][role]["questions"]
        if not questions:
            continue
        ligne = {"id": pair["id"], "langue": pair["language"], "secondes": round(secondes, 3)}
        for k in CUTOFFS:
            strict = questions[0]["metrics"][f"recall@{k}"]["value"]
            trouvee = any(
                _touche(citation, autre)
                for citation in questions[0]["retrieved"][:k]
                for autre in alternatives.get(pair["id"], ())
            )
            ligne[f"strict@{k}"] = strict
            ligne[f"large@{k}"] = 1.0 if trouvee else strict
        lignes.append(ligne)
        if afficher:
            print(f"  {methode} {numero:02d}/{len(gold['pairs'])}  {secondes:.1f} s", flush=True)
    return lignes


def _moyennes(lignes: Sequence[dict], sorte: str) -> str:
    return "  ".join(f"{sum(x[f'{sorte}@{k}'] for x in lignes) / len(lignes):.3f}" for k in CUTOFFS)


def main() -> None:
    # Un repli silencieux sur RRF fausserait la mesure du reranker.
    warnings.filterwarnings("error", message=".*using RRF ranking.*", category=RuntimeWarning)
    index = HybridSearchIndex(BASE_DIR / "data_index" / "hybrid_index", BASE_DIR / "acl_policy.json")
    index.load()
    gold = load_gold(BASE_DIR / "paires_gold.json")
    chunks = load_chunks(BASE_DIR / "data_index" / "chunks.jsonl")
    alternatives = charger_alternatives()

    rapport = {}
    for methode in METHODES:
        rapport[methode] = evaluer(
            index, gold, chunks, alternatives, methode, afficher=methode == "hybride+reranker"
        )
    sortie = BASE_DIR / "data_index" / "evaluation_finale.json"
    sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\n{len(rapport['hybride'])} questions, rôle admin")
    print(f"{'':<18}  {'STRICT':<21}  {'AVEC ALTERNATIVES':<21}")
    print(f"{'Méthode':<18}  R@1    R@3    R@5    R@1    R@3    R@5    s/question")
    for methode, lignes in rapport.items():
        temps = sum(x["secondes"] for x in lignes) / len(lignes)
        print(f"{methode:<18}  {_moyennes(lignes, 'strict')}  {_moyennes(lignes, 'large')}  {temps:.2f}")
    print("\nPar langue, hybride+reranker")
    for langue in sorted({x["langue"] for x in rapport["hybride+reranker"]}):
        groupe = [x for x in rapport["hybride+reranker"] if x["langue"] == langue]
        print(f"{langue + ' (' + str(len(groupe)) + ')':<18}  {_moyennes(groupe, 'strict')}  {_moyennes(groupe, 'large')}")
    for sorte in ("strict", "large"):
        manquees = [x["id"] for x in rapport["hybride+reranker"] if x[f"{sorte}@5"] < 1]
        print(f"Encore manquées au top 5 ({sorte}) : {', '.join(manquees) or 'aucune'}")
    print(f"Rapport : {sortie}")
    index.close()


if __name__ == "__main__":
    main()
