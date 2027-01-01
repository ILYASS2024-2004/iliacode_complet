"""Compare chunk sizes against the same Gold set and hybrid retrieval settings."""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path
from typing import Sequence

from .chunker import DEFAULT_TOKENIZER, TokenCounter, run_pipeline
from .eval_recall import (
    DEFAULT_CUTOFFS,
    DEFAULT_ROLES,
    _roles_for_source,
    evaluate_recall,
    load_acl_policy,
    load_chunks,
    load_gold,
)
from .index_hybride import DEFAULT_MODEL_ID, HybridSearchIndex, Qwen3Embedder


BASE_DIR = Path(__file__).resolve().parent
CONFIGURATIONS = ((300, 30), (450, 50), (600, 50), (800, 75))
RRF_K = 60
CANDIDATE_K = 50


def _gold_context_coverage(
    pairs: Sequence[dict],
    chunks: Sequence[dict],
    role: str,
    evaluated_ids: set[str],
) -> dict:
    relevant = [
        passage
        for pair in pairs
        if pair["id"] in evaluated_ids
        for passage in pair["relevant_passages"]
    ]
    contained = sum(
        any(
            chunk["source"] == passage["source"]
            and role in chunk["allowed_roles"]
            and chunk["start_line"] <= passage["start_line"]
            and chunk["end_line"] >= passage["end_line"]
            for chunk in chunks
        )
        for passage in relevant
    )
    total = len(relevant)
    return {
        "gold_passages_contained_in_one_chunk": contained,
        "gold_passages_total": total,
        "single_chunk_context_rate": round(contained / total, 4) if total else 0.0,
    }


def _evaluate_role(
    index: HybridSearchIndex,
    gold: dict,
    chunks: Sequence[dict],
    policy: dict[str, set[str]],
    role: str,
) -> dict:
    index.search("warm-up query", role, top_k=5, use_reranker=False)
    durations: list[float] = []
    retriever = index.as_retriever(role, use_reranker=False)

    def timed_retriever(
        question: str,
        candidates: Sequence[dict],
        limit: int,
    ) -> list[dict]:
        import torch

        use_cuda = index._get_embedder().device.startswith("cuda")
        if use_cuda:
            torch.cuda.synchronize()
        started = time.perf_counter()
        try:
            return retriever(question, candidates, limit)
        finally:
            if use_cuda:
                torch.cuda.synchronize()
            durations.append(time.perf_counter() - started)

    result = evaluate_recall(
        gold,
        chunks,
        policy,
        roles=[role],
        cutoffs=DEFAULT_CUTOFFS,
        retriever=timed_retriever,
    )["by_role"][role]
    question_ids = {question["id"] for question in result["questions"]}
    context = _gold_context_coverage(gold["pairs"], chunks, role, question_ids)

    unauthorized_results = sum(
        role not in _roles_for_source(citation["source"], policy)
        for question in result["questions"]
        for citation in question["retrieved"]
    )
    average_seconds = sum(durations) / len(durations) if durations else 0.0
    by_language: dict[str, list[dict]] = {}
    for question in result["questions"]:
        by_language.setdefault(question["language"], []).append(question)
    language_metrics = {
        language: {
            "questions_evaluated": len(questions),
            **{
                f"recall@{cutoff}": round(
                    sum(
                        question["metrics"][f"recall@{cutoff}"]["value"]
                        for question in questions
                    )
                    / len(questions),
                    4,
                )
                for cutoff in DEFAULT_CUTOFFS
            },
        }
        for language, questions in sorted(by_language.items())
    }
    return {
        "summary": result["summary"],
        "by_language": language_metrics,
        "excluded_questions": result["excluded_questions"],
        "mean_search_ms_per_question": round(average_seconds * 1000, 3),
        "searches_timed": len(durations),
        "gold_context": context,
        "unauthorized_results": unauthorized_results,
        "multi_passage_questions": [
            question
            for question in result["questions"]
            if question["requires_multiple_passages"]
        ],
        "questions": result["questions"],
    }


def compare_configurations(
    repository: Path = BASE_DIR / "depot_entreprise",
    acl_path: Path = BASE_DIR / "acl_policy.json",
    gold_path: Path = BASE_DIR / "paires_gold.json",
) -> dict:
    counter = TokenCounter(DEFAULT_TOKENIZER)
    if counter.tokenizer is None:
        raise RuntimeError(
            f"Cannot compare chunking without local tokenizer {DEFAULT_TOKENIZER}"
        )

    embedder = Qwen3Embedder(DEFAULT_MODEL_ID)
    import torch

    parameter_devices = sorted({
        str(parameter.device)
        for parameter in embedder._model.parameters()
    })
    expected_device = "cuda" if torch.cuda.is_available() else "cpu"
    if not parameter_devices or any(
        not device.startswith(expected_device) for device in parameter_devices
    ):
        raise RuntimeError(
            f"Qwen parameters are not on the expected {expected_device} device: "
            f"{parameter_devices}"
        )
    if embedder.device.startswith("cuda"):
        torch.cuda.synchronize()
    embedder.encode_queries(["chunking benchmark warm-up"])
    if embedder.device.startswith("cuda"):
        torch.cuda.synchronize()

    print(f"Embedding device: {embedder.device} ({embedder.device_name})", flush=True)
    gold = load_gold(gold_path)
    policy = load_acl_policy(acl_path)
    configurations = []

    with tempfile.TemporaryDirectory(prefix="ilia-b3-chunking-") as temporary_root:
        root = Path(temporary_root)
        open_indexes: list[HybridSearchIndex] = []
        try:
            for max_tokens, overlap_tokens in CONFIGURATIONS:
                config_directory = root / f"{max_tokens}-{overlap_tokens}"
                chunks_directory = config_directory / "chunks"
                chunks_report = run_pipeline(
                    repository,
                    acl_path,
                    chunks_directory,
                    max_tokens=max_tokens,
                    overlap_tokens=overlap_tokens,
                    counter=counter,
                    require_tokenizer=True,
                )
                chunks_path = chunks_directory / "chunks.jsonl"
                chunks = load_chunks(chunks_path)
                index = HybridSearchIndex(
                    config_directory / "index",
                    acl_path,
                    embedder=embedder,
                    rrf_k=RRF_K,
                    candidate_k=CANDIDATE_K,
                )
                open_indexes.append(index)
                build_started = time.perf_counter()
                manifest = index.build(chunks_path)
                build_seconds = time.perf_counter() - build_started

                reloaded_index = HybridSearchIndex(
                    config_directory / "index",
                    acl_path,
                    embedder=embedder,
                    rrf_k=RRF_K,
                    candidate_k=CANDIDATE_K,
                )
                open_indexes.append(reloaded_index)
                reloaded_index.load()
                by_role = {
                    role: _evaluate_role(
                        reloaded_index,
                        gold,
                        chunks,
                        policy,
                        role,
                    )
                    for role in DEFAULT_ROLES
                }
                macro_recall = {
                    f"recall@{cutoff}": round(
                        sum(
                            by_role[role]["summary"][f"recall@{cutoff}"]
                            for role in DEFAULT_ROLES
                        )
                        / len(DEFAULT_ROLES),
                        4,
                    )
                    for cutoff in DEFAULT_CUTOFFS
                }
                configurations.append({
                    "chunk_size": max_tokens,
                    "overlap": overlap_tokens,
                    "chunks_generated": chunks_report["chunks_generated"],
                    "chunks_over_limit": chunks_report["chunks_over_limit"],
                    "token_distribution": chunks_report["token_distribution"],
                    "documents_with_errors": chunks_report["documents_with_errors"],
                    "index_generation": manifest["generation"],
                    "rrf_k": manifest["rrf_k"],
                    "candidate_k": manifest["candidate_k"],
                    "index_build_seconds": round(build_seconds, 3),
                    "macro_recall_by_role": macro_recall,
                    "mean_search_ms_per_question": round(
                        sum(
                            by_role[role]["mean_search_ms_per_question"]
                            * by_role[role]["searches_timed"]
                            for role in DEFAULT_ROLES
                        )
                        / max(
                            1,
                            sum(
                                by_role[role]["searches_timed"]
                                for role in DEFAULT_ROLES
                            ),
                        ),
                        3,
                    ),
                    "by_role": by_role,
                })
                print(
                    f"Completed {max_tokens}/{overlap_tokens}: "
                    f"{chunks_report['chunks_generated']} chunks, "
                    f"macro Recall@5={macro_recall['recall@5']}",
                    flush=True,
                )
        finally:
            for open_index in reversed(open_indexes):
                open_index.close()

    configurations.sort(
        key=lambda item: (
            -item["macro_recall_by_role"]["recall@5"],
            -item["macro_recall_by_role"]["recall@3"],
            -item["macro_recall_by_role"]["recall@1"],
            -sum(
                item["by_role"][role]["gold_context"]["single_chunk_context_rate"]
                for role in DEFAULT_ROLES
            ) / len(DEFAULT_ROLES),
            item["mean_search_ms_per_question"],
            item["chunks_generated"],
        )
    )
    return {
        "tokenizer": counter.tokenizer_name,
        "embedding_model": embedder.model_id,
        "embedding_device": embedder.device,
        "embedding_device_name": embedder.device_name,
        "embedding_parameter_devices": parameter_devices,
        "cuda_available": torch.cuda.is_available(),
        "retrieval": {
            "rrf_k": RRF_K,
            "candidate_k": CANDIDATE_K,
            "cutoffs": list(DEFAULT_CUTOFFS),
            "roles": list(DEFAULT_ROLES),
        },
        "ranking_rule": (
            "Highest macro Recall@5 across the four roles; ties break by "
            "Recall@3, Recall@1, single-chunk Gold context rate, mean search "
            "latency, then chunk count."
        ),
        "best_configuration": {
            "chunk_size": configurations[0]["chunk_size"],
            "overlap": configurations[0]["overlap"],
        },
        "configurations": configurations,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare the four specified chunk configurations with real Qwen."
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Write the full report JSON here; defaults to stdout.",
    )
    args = parser.parse_args()
    report = compare_configurations()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"Full report written to {args.output}")
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    print(
        "Ranking:",
        ", ".join(
            f"{item['chunk_size']}/{item['overlap']} "
            f"(macro R@5={item['macro_recall_by_role']['recall@5']})"
            for item in report["configurations"]
        ),
    )


if __name__ == "__main__":
    main()
