"""Stable public API for ACL-filtered hybrid document search."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .index_hybride import HybridSearchIndex


_BASE_DIR = Path(__file__).resolve().parent
_INDEX_DIR = _BASE_DIR / "data_index" / "hybrid_index"
_ACL_PATH = _BASE_DIR / "acl_policy.json"


@lru_cache(maxsize=1)
def _get_index() -> HybridSearchIndex:
    return HybridSearchIndex(_INDEX_DIR, _ACL_PATH)


def search_rag(
    question: str,
    role: str,
    top_k: int = 3,
    use_reranker: bool = False,
) -> dict:
    """Return authorized passages using RRF, reranked only on request (slower)."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be a non-empty string")
    if not isinstance(role, str) or not role:
        raise ValueError("role must be a non-empty string")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError("top_k must be a positive integer")

    index = _get_index()
    results = index.search(
        question,
        role,
        top_k=top_k,
        use_reranker=use_reranker,
    )
    passages = []
    for result in results:
        chunk = result.chunk
        passages.append({
            "id": chunk["chunk_id"],
            "source": chunk["source"],
            "lignes": [chunk["start_line"], chunk["end_line"]],
            "texte": chunk["text"],
            "score_chroma": (
                result.vector_score if result.vector_score is not None else 0.0
            ),
            "score_bm25": (
                result.bm25_score if result.bm25_score is not None else 0.0
            ),
            "score_rrf": result.rrf_score,
        })
    return {
        "passages": passages,
        "passages_filtres_acl": index.filtered_chunk_count(role),
    }
