"""Cherche pourquoi le reranker est lent et combien de passages suffisent.

Usage, depuis la racine du projet :
    python -m brique3_rag.tester_vitesse

Ne modifie rien : le script mesure la vitesse, puis le recall avec 8, 10, 15 et 20 passages.
"""

from __future__ import annotations

import gc
import time
from collections.abc import Sequence
from pathlib import Path

from .eval_recall import evaluate_recall, load_chunks, load_gold
from .evaluer_final import CUTOFFS, _touche, charger_alternatives
from .index_hybride import HybridSearchIndex

BASE_DIR = Path(__file__).resolve().parent
NOMBRES = (8, 10, 15, 20)


def recall_par_nombre(
    gold: dict,
    chunks: Sequence[dict],
    policy: dict,
    candidats: dict[str, list[dict]],
    scores: dict[str, list[float]],
    alternatives: dict[str, list[dict]],
    role: str = "admin",
) -> dict[int, dict[str, float]]:
    """Recalcule le classement en ne reclassant que les n premiers candidats RRF."""
    rapport = {}
    for nombre in NOMBRES:

        def classer(question, _chunks, limite, n=nombre):
            ordre = sorted(range(min(n, len(candidats[question]))), key=lambda i: (-scores[question][i], i))
            ordre += range(len(ordre), len(candidats[question]))
            return [candidats[question][i] for i in ordre[:limite]]

        questions = evaluate_recall(gold, chunks, policy, [role], CUTOFFS, classer)["by_role"][role]["questions"]
        ligne = {}
        for k in CUTOFFS:
            stricts = [q["metrics"][f"recall@{k}"]["value"] for q in questions]
            larges = [
                1.0
                if any(_touche(c, a) for c in q["retrieved"][:k] for a in alternatives.get(q["id"], ()))
                else strict
                for q, strict in zip(questions, stricts)
            ]
            ligne[f"strict@{k}"] = sum(stricts) / len(stricts)
            ligne[f"large@{k}"] = sum(larges) / len(larges)
        rapport[nombre] = ligne
    return rapport


def main() -> None:
    import torch

    cuda = torch.cuda.is_available()

    def chronometrer(question: str, textes: list[str], lot: int) -> float | None:
        reranker.batch_size = lot
        debut = time.perf_counter()
        try:
            reranker.score(question, textes)
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            return None
        return time.perf_counter() - debut

    def afficher(titre: str, secondes: float | None) -> None:
        libre = f"{torch.cuda.mem_get_info()[0] / 1024**3:.2f} Go libres" if cuda else "CPU"
        print(f"  {titre:<38} {'mémoire pleine' if secondes is None else f'{secondes:6.1f} s'}   {libre}", flush=True)

    index = HybridSearchIndex(BASE_DIR / "data_index" / "hybrid_index", BASE_DIR / "acl_policy.json")
    index.load()
    gold = load_gold(BASE_DIR / "paires_gold.json")
    chunks = load_chunks(BASE_DIR / "data_index" / "chunks.jsonl")
    candidats = {
        pair["question"]: [r.chunk for r in index.search(pair["question"], "admin", max(NOMBRES), use_reranker=False)]
        for pair in gold["pairs"]
    }
    reranker = index._get_reranker()
    if reranker is None:
        raise SystemExit("Reranker absent : voir la commande de téléchargement dans le README.")

    question = gold["pairs"][0]["question"]
    textes = [chunk["text"] for chunk in candidats[question]]
    reranker.score(question, textes[:2])  # échauffement
    print("\n1. Vitesse pour 20 passages")
    afficher("Les deux modèles chargés, lots de 2", chronometrer(question, textes, 2))

    index._embedder = None
    gc.collect()
    if cuda:
        torch.cuda.empty_cache()
    durees = {}
    for lot in (1, 2, 4, 8):
        secondes = chronometrer(question, textes, lot)
        afficher(f"Reranker seul, lots de {lot}", secondes)
        if secondes is not None:
            durees[lot] = secondes
    reranker.batch_size = min(durees, key=durees.get)
    print(f"  Lot le plus rapide : {reranker.batch_size}")

    print("\n2. Lecture des 20 passages pour chaque question")
    scores = {}
    debut = time.perf_counter()
    for numero, (question, passages) in enumerate(candidats.items(), 1):
        scores[question] = list(reranker.score(question, [chunk["text"] for chunk in passages]))
        print(f"  {numero:02d}/{len(candidats)}  {time.perf_counter() - debut:.0f} s", flush=True)
    par_passage = (time.perf_counter() - debut) / sum(map(len, candidats.values()))

    print("\n3. Combien de passages faut-il relire ?")
    print(f"{'':<10}  {'STRICT':<21}  {'AVEC ALTERNATIVES':<21}")
    print("Passages    R@1    R@3    R@5    R@1    R@3    R@5    s/question")
    rapport = recall_par_nombre(gold, chunks, index.policy, candidats, scores, charger_alternatives())
    for nombre, x in rapport.items():
        valeurs = "  ".join(f"{x[f'{sorte}@{k}']:.3f}" for sorte in ("strict", "large") for k in CUTOFFS)
        print(f"{nombre:<10}  {valeurs}  {par_passage * nombre:.1f}")
    index.close()


if __name__ == "__main__":
    main()
