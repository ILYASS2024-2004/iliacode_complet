"""Evaluate chunk retrieval against source-and-line Gold annotations.

The default retriever is a small token-overlap baseline for diagnostics only.
It is not BM25, vector retrieval, or hybrid retrieval.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Callable, Iterable, Sequence

try:
    from .preprocessing import load_acl_policy as _load_acl_policy
except ImportError:
    from preprocessing import load_acl_policy as _load_acl_policy


DEFAULT_ROLES = ("admin", "dev", "testeur", "stagiaire")
DEFAULT_CUTOFFS = (1, 3, 5)
Chunk = dict
Retriever = Callable[[str, Sequence[Chunk], int], Sequence[Chunk]]


def _normalize_source(value: str) -> str:
    return value.replace("\\", "/").strip("/")


def _safe_source(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("source must be a non-empty relative path")
    source = _normalize_source(value)
    if source.startswith("/") or any(part in {".", ".."} for part in source.split("/")):
        raise ValueError(f"unsafe relative source path: {value!r}")
    return source


def load_gold(path: str | Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    _validate_gold(data)
    return data


def load_chunks(path: str | Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                chunk = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid chunk JSON on line {line_number}") from exc
            _validate_chunk(chunk, line_number)
            chunks.append(chunk)
    return chunks


def load_acl_policy(path: str | Path) -> dict[str, set[str]]:
    return {
        prefix: set(roles)
        for prefix, roles in _load_acl_policy(path).items()
    }


def _validate_gold(data: object) -> None:
    if not isinstance(data, dict) or not isinstance(data.get("pairs"), list):
        raise ValueError("Gold data must contain a pairs array")
    seen_ids: set[str] = set()
    for pair in data["pairs"]:
        if not isinstance(pair, dict):
            raise ValueError("each Gold pair must be an object")
        pair_id = pair.get("id")
        if not isinstance(pair_id, str) or not pair_id or pair_id in seen_ids:
            raise ValueError("Gold pair IDs must be non-empty and unique")
        seen_ids.add(pair_id)
        if not isinstance(pair.get("question"), str) or not pair["question"].strip():
            raise ValueError(f"{pair_id}: question must be a non-empty string")
        passages = pair.get("relevant_passages")
        if not isinstance(passages, list) or not passages:
            raise ValueError(f"{pair_id}: at least one relevant passage is required")
        for passage in passages:
            if not isinstance(passage, dict):
                raise ValueError(f"{pair_id}: each passage must be an object")
            _safe_source(passage.get("source"))
            for field in ("start_line", "end_line"):
                value = passage.get(field)
                if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                    raise ValueError(f"{pair_id}: {field} must be a positive integer")
            if passage["end_line"] < passage["start_line"]:
                raise ValueError(f"{pair_id}: passage line range is reversed")
        if "allowed_roles" in pair and not _is_role_list(pair["allowed_roles"]):
            raise ValueError(f"{pair_id}: allowed_roles must be a list of role names")


def _is_role_list(value: object) -> bool:
    return isinstance(value, list) and all(
        isinstance(role, str) and role for role in value
    )


def _validate_chunk(chunk: object, line_number: int | None = None) -> None:
    label = f"chunk line {line_number}" if line_number is not None else "chunk"
    if not isinstance(chunk, dict):
        raise ValueError(f"{label}: expected a JSON object")
    _safe_source(chunk.get("source"))
    if not isinstance(chunk.get("text"), str):
        raise ValueError(f"{label}: text must be a string")
    for field in ("start_line", "end_line"):
        value = chunk.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{label}: {field} must be a positive integer")
    if chunk["end_line"] < chunk["start_line"]:
        raise ValueError(f"{label}: line range is reversed")
    roles = chunk.get("allowed_roles")
    if not _is_role_list(roles):
        raise ValueError(f"{label}: allowed_roles must be a list of role names")


def _roles_for_source(source: str, policy: dict[str, set[str]]) -> set[str]:
    normalized = _safe_source(source)
    matches = [
        (prefix, roles)
        for prefix, roles in policy.items()
        if normalized == prefix or normalized.startswith(prefix + "/")
    ]
    if not matches:
        return set()
    longest = max(len(prefix) for prefix, _ in matches)
    most_specific = [roles for prefix, roles in matches if len(prefix) == longest]
    if any(roles != most_specific[0] for roles in most_specific[1:]):
        return set()
    return most_specific[0]


def _pair_roles(pair: dict, policy: dict[str, set[str]]) -> set[str]:
    source_roles = [
        _roles_for_source(passage["source"], policy)
        for passage in pair["relevant_passages"]
    ]
    if not source_roles or any(not roles for roles in source_roles):
        return set()
    allowed = set.intersection(*source_roles)
    if "allowed_roles" in pair:
        allowed.intersection_update(pair["allowed_roles"])
    return allowed


def _chunk_is_authorized(chunk: Chunk, role: str, policy: dict[str, set[str]]) -> bool:
    source_roles = _roles_for_source(chunk["source"], policy)
    return role in source_roles and role in chunk["allowed_roles"]


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)


def token_overlap_retrieve(
    question: str,
    chunks: Sequence[Chunk],
    limit: int,
) -> list[Chunk]:
    """Rank chunks by normalized query-term overlap; diagnostic, not a production retriever."""
    query_terms = set(tokenize(question))
    if not query_terms or limit <= 0:
        return []

    scored: list[tuple[float, int, Chunk]] = []
    for position, chunk in enumerate(chunks):
        chunk_terms = set(tokenize(chunk["text"]))
        score = len(query_terms & chunk_terms) / len(query_terms)
        scored.append((score, position, chunk))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [chunk for score, _, chunk in scored[:limit] if score > 0]


def _retrieved_passages(
    retrieved: Sequence[Chunk],
    passages: Sequence[dict],
) -> set[int]:
    covered: set[int] = set()
    for passage_index, passage in enumerate(passages):
        source = _normalize_source(passage["source"])
        for chunk in retrieved:
            if _normalize_source(chunk["source"]) != source:
                continue
            if (
                chunk["start_line"] <= passage["end_line"]
                and chunk["end_line"] >= passage["start_line"]
            ):
                covered.add(passage_index)
                break
    return covered


def _citation(chunk: Chunk) -> dict:
    """Return only non-sensitive location metadata for an authorized result."""
    return {
        "source": chunk["source"],
        "section": chunk.get("section"),
        "start_line": chunk["start_line"],
        "end_line": chunk["end_line"],
    }


def _safe_retrieve(
    retriever: Retriever,
    question: str,
    allowed_chunks: Sequence[Chunk],
    role: str,
    policy: dict[str, set[str]],
    limit: int,
) -> list[Chunk]:
    returned = retriever(question, allowed_chunks, limit)
    if not isinstance(returned, Sequence):
        raise TypeError("retriever must return a sequence of chunks")
    safe_results: list[Chunk] = []
    for chunk in returned:
        if not isinstance(chunk, dict):
            raise TypeError("retriever returned a non-object chunk")
        _validate_chunk(chunk)
        if _chunk_is_authorized(chunk, role, policy):
            safe_results.append(chunk)
    return safe_results[:limit]


def _question_result(
    pair: dict,
    chunks: Sequence[Chunk],
    role: str,
    policy: dict[str, set[str]],
    retriever: Retriever,
    cutoffs: Sequence[int],
) -> dict:
    allowed_chunks = [
        chunk for chunk in chunks if _chunk_is_authorized(chunk, role, policy)
    ]
    retrieved = _safe_retrieve(
        retriever,
        pair["question"],
        allowed_chunks,
        role,
        policy,
        max(cutoffs),
    )
    relevant_count = len(pair["relevant_passages"])
    metrics: dict[str, dict] = {}
    for cutoff in cutoffs:
        covered = _retrieved_passages(retrieved[:cutoff], pair["relevant_passages"])
        metrics[f"recall@{cutoff}"] = {
            "value": round(len(covered) / relevant_count, 4),
            "relevant_passages_found": len(covered),
            "relevant_passages_total": relevant_count,
        }
    return {
        "id": pair["id"],
        "language": pair.get("language", "unknown"),
        "question": pair["question"],
        "requires_multiple_passages": pair.get("requires_multiple_passages", False),
        "metrics": metrics,
        "retrieved": [_citation(chunk) for chunk in retrieved[:max(cutoffs)]],
    }


def _aggregate(question_results: Sequence[dict], cutoffs: Sequence[int]) -> dict:
    summary: dict[str, float | int] = {"questions_evaluated": len(question_results)}
    for cutoff in cutoffs:
        key = f"recall@{cutoff}"
        summary[key] = round(
            sum(result["metrics"][key]["value"] for result in question_results)
            / len(question_results),
            4,
        ) if question_results else 0.0
    return summary


def evaluate_recall(
    gold: dict,
    chunks: Sequence[Chunk],
    acl_policy: dict[str, set[str]],
    roles: Sequence[str] = DEFAULT_ROLES,
    cutoffs: Sequence[int] = DEFAULT_CUTOFFS,
    retriever: Retriever = token_overlap_retrieve,
    progress_callback: Callable[[str, int, int, float], None] | None = None,
) -> dict:
    """Evaluate passage-level Recall@k separately for each role."""
    _validate_gold(gold)
    if not cutoffs or any(
        isinstance(cutoff, bool) or not isinstance(cutoff, int) or cutoff < 1
        for cutoff in cutoffs
    ):
        raise ValueError("cutoffs must contain positive integers")
    if not roles or any(not isinstance(role, str) or not role for role in roles):
        raise ValueError("roles must contain role names")
    for chunk in chunks:
        _validate_chunk(chunk)

    by_role: dict[str, dict] = {}
    for role in roles:
        visible_results: list[dict] = []
        visible_pairs = [
            pair
            for pair in gold["pairs"]
            if role in _pair_roles(pair, acl_policy)
        ]
        for index, pair in enumerate(visible_pairs, start=1):
            started = time.perf_counter()
            visible_results.append(
                _question_result(pair, chunks, role, acl_policy, retriever, cutoffs)
            )
            if progress_callback is not None:
                progress_callback(
                    role,
                    index,
                    len(visible_pairs),
                    time.perf_counter() - started,
                )
        by_role[role] = {
            "summary": _aggregate(visible_results, cutoffs),
            "excluded_questions": len(gold["pairs"]) - len(visible_pairs),
            "questions": visible_results,
        }

    # Aggregate scores use the maximally authorized role. Question-level details
    # remain scoped to each role under by_role and are omitted from this summary.
    global_results = by_role.get("admin")
    if global_results is None:
        global_results = next(iter(by_role.values()))
    return {
        "retriever": getattr(retriever, "__name__", type(retriever).__name__),
        "metric": "mean passage-level recall at k",
        "cutoffs": list(cutoffs),
        "global": global_results["summary"],
        "by_role": by_role,
    }


def main() -> None:
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Evaluate Recall@k from Gold source-line passages and chunks."
    )
    parser.add_argument("--gold", default=str(base / "paires_gold.json"))
    parser.add_argument("--chunks", default=str(base / "data_index" / "chunks.jsonl"))
    parser.add_argument("--acl", default=str(base / "acl_policy.json"))
    parser.add_argument(
        "--role",
        action="append",
        choices=DEFAULT_ROLES,
        help="Role(s) to report; repeat to select several. Defaults to all roles.",
    )
    parser.add_argument(
        "--progress",
        action="store_true",
        help="Print per-question progress and elapsed time to stderr.",
    )
    args = parser.parse_args()

    def report_progress(role: str, completed: int, total: int, elapsed: float) -> None:
        print(
            f"[{role}] {completed}/{total} - {elapsed:.2f}s/question",
            file=sys.stderr,
            flush=True,
        )

    report = evaluate_recall(
        load_gold(args.gold),
        load_chunks(args.chunks),
        load_acl_policy(args.acl),
        roles=args.role or DEFAULT_ROLES,
        progress_callback=report_progress if args.progress else None,
    )
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
