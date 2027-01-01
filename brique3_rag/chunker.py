"""Chunking structurel du dépôt d'entreprise ILIACode."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import warnings
from pathlib import Path

try:
    from .preprocessing import PreprocessedDocument, preprocess_repository
except ImportError:
    from preprocessing import PreprocessedDocument, preprocess_repository


DEFAULT_MAX_TOKENS = 450
DEFAULT_OVERLAP_TOKENS = 50
DEFAULT_TOKENIZER = "Qwen/Qwen3-Embedding-0.6B"


class TokenCounter:
    def __init__(self, tokenizer_name: str = DEFAULT_TOKENIZER) -> None:
        self.tokenizer_name = tokenizer_name
        self.tokenizer = None
        self.tokenizer_error: str | None = None
        try:
            from transformers import AutoTokenizer

            self.tokenizer = AutoTokenizer.from_pretrained(
                tokenizer_name,
                local_files_only=True,
                trust_remote_code=False,
            )
        except (ImportError, OSError, ValueError) as exc:
            self.tokenizer = None
            self.tokenizer_error = type(exc).__name__
            warnings.warn(
                f"Could not load {tokenizer_name}; using an approximate token estimate "
                f"({self.tokenizer_error}).",
                RuntimeWarning,
                stacklevel=2,
            )

    def encode(self, text: str) -> list[int]:
        if self.tokenizer is not None:
            return self.tokenizer.encode(text, add_special_tokens=False)
        # Solution de repli conservative si le tokenizer n'est pas disponible localement.
        return list(range(max(0, (len(text) + 3) // 4)))

    def count(self, text: str) -> int:
        return len(self.encode(text))

    def decode(self, token_ids: list[int]) -> str:
        if self.tokenizer is not None:
            return self.tokenizer.decode(token_ids, skip_special_tokens=True)
        return ""


_DEFAULT_COUNTER = TokenCounter()


def count_tokens(text: str, counter: TokenCounter | None = None) -> int:
    return (counter or _DEFAULT_COUNTER).count(text)


def split_text_by_tokens(
    text: str,
    max_tokens: int,
    overlap_tokens: int,
    counter: TokenCounter,
) -> list[str]:
    return [
        part
        for part, _, _ in split_text_with_offsets(
            text, max_tokens, overlap_tokens, counter
        )
    ]


def split_text_with_offsets(
    text: str,
    max_tokens: int,
    overlap_tokens: int,
    counter: TokenCounter,
) -> list[tuple[str, int, int]]:
    if max_tokens < 1 or overlap_tokens < 0 or overlap_tokens >= max_tokens:
        raise ValueError("max_tokens must be positive and overlap smaller than max_tokens")
    if not text:
        return []
    if counter.count(text) <= max_tokens:
        return [(text, 0, len(text))]

    if counter.tokenizer is not None:
        encoded = counter.tokenizer(
            text,
            add_special_tokens=False,
            return_offsets_mapping=True,
        )
        token_ids = encoded["input_ids"]
        offsets = encoded["offset_mapping"]
        if len(token_ids) != len(offsets):
            raise RuntimeError("tokenizer returned inconsistent token offsets")
        if not token_ids:
            return [(text, 0, len(text))]

        chunks: list[tuple[str, int, int]] = []
        token_start = 0
        while token_start < len(token_ids):
            token_end = min(token_start + max_tokens, len(token_ids))
            char_start = 0 if token_start == 0 else offsets[token_start][0]
            char_end = (
                len(text)
                if token_end == len(token_ids)
                else offsets[token_end][0]
            )
            while (
                token_end > token_start + 1
                and counter.count(text[char_start:char_end]) > max_tokens
            ):
                token_end -= 1
                char_end = (
                    len(text)
                    if token_end == len(token_ids)
                    else offsets[token_end][0]
                )
            if counter.count(text[char_start:char_end]) > max_tokens:
                raise ValueError("a tokenizer token exceeds the configured chunk limit")
            chunks.append((text[char_start:char_end], char_start, char_end))
            if token_end == len(token_ids):
                break
            token_start = token_end - overlap_tokens
        return chunks

    char_limit = max_tokens * 4
    char_overlap = overlap_tokens * 4
    parts: list[tuple[str, int, int]] = []
    start = 0
    while start < len(text):
        end = min(start + char_limit, len(text))
        if end < len(text):
            newline = text.rfind("\n", start, end)
            if newline > start:
                end = newline + 1
        part = text[start:end]
        if part:
            parts.append((part, start, end))
        if end >= len(text):
            break
        start = max(start + 1, end - char_overlap)
    return parts


def _line_range(text: str, start: int, end: int, first_line: int) -> tuple[int, int]:
    start_line = first_line + text.count("\n", 0, start)
    end_position = max(start, end - 1)
    end_line = first_line + text.count("\n", 0, end_position)
    return start_line, max(start_line, end_line)


def make_chunk(
    document: PreprocessedDocument,
    text: str,
    content_type: str,
    section: str,
    start_line: int,
    end_line: int,
) -> dict:
    seed = "\0".join((
        document.document_id,
        document.source,
        content_type,
        section,
        str(start_line),
        str(end_line),
        text,
    ))
    chunk_id = "chunk_" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]
    return {
        "text": text,
        "chunk_id": chunk_id,
        "document_id": document.document_id,
        "source": document.source,
        "content_type": content_type,
        "section": section,
        "start_line": start_line,
        "end_line": end_line,
        "allowed_roles": document.allowed_roles,
    }


def chunk_python(
    document: PreprocessedDocument,
    max_tokens: int,
    overlap_tokens: int,
    counter: TokenCounter,
) -> list[dict]:
    source = document.original_text
    tree = document.ast_tree
    if tree is None:
        return split_fallback_document(
            document, "python", max_tokens, overlap_tokens, counter
        )

    lines = source.splitlines(keepends=True)
    units: list[tuple[str, str, int, int]] = []
    next_line = 1
    for node in tree.body:
        if not isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            continue
        decorators = getattr(node, "decorator_list", ())
        start = min(
            [node.lineno, *(decorator.lineno for decorator in decorators)]
        )
        end = getattr(node, "end_lineno", node.lineno)
        if next_line < start:
            gap = "".join(lines[next_line - 1:start - 1])
            if gap.strip():
                units.append(("module", "module", next_line, start - 1))
            elif units:
                previous_type, previous_section, previous_start, _ = units[-1]
                units[-1] = (
                    previous_type,
                    previous_section,
                    previous_start,
                    start - 1,
                )
            else:
                start = next_line
        content_type = "class" if isinstance(node, ast.ClassDef) else "function"
        units.append((content_type, node.name, start, end))
        next_line = end + 1

    if next_line <= len(lines):
        tail = "".join(lines[next_line - 1:])
        if tail.strip() or not units:
            units.append(("module", "module", next_line, len(lines)))
        else:
            previous_type, previous_section, previous_start, _ = units[-1]
            units[-1] = (
                previous_type,
                previous_section,
                previous_start,
                len(lines),
            )
    if not units:
        return split_fallback_document(
            document, "module", max_tokens, overlap_tokens, counter
        )

    chunks: list[dict] = []
    for content_type, section, start, end in units:
        unit_text = "".join(lines[start - 1:end])
        for part, offset_start, offset_end in split_text_with_offsets(
            unit_text, max_tokens, overlap_tokens, counter
        ):
            chunk_start, chunk_end = _line_range(
                unit_text, offset_start, offset_end, start
            )
            chunks.append(make_chunk(
                document, part, content_type, section, chunk_start, chunk_end
            ))
    return chunks


def split_fallback_document(
    document: PreprocessedDocument,
    content_type: str,
    max_tokens: int,
    overlap_tokens: int,
    counter: TokenCounter,
) -> list[dict]:
    chunks: list[dict] = []
    source = document.original_text
    for part, offset_start, offset_end in split_text_with_offsets(
        source, max_tokens, overlap_tokens, counter
    ):
        start, end = _line_range(source, offset_start, offset_end, 1)
        chunks.append(make_chunk(
            document, part, content_type, "document", start, end
        ))
    return chunks


def parse_markdown_sections(text: str) -> list[tuple[str, str, int, int]]:
    lines = text.splitlines(keepends=True)
    headings: list[tuple[int, str, int]] = []
    for number, line in enumerate(lines, start=1):
        match = re.match(r"^(#{1,6})\s+(.+)$", line.rstrip("\r\n"))
        if match:
            headings.append((number, match.group(2).strip(), len(match.group(1))))
    sections: list[tuple[str, str, int, int]] = []
    if headings and headings[0][0] > 1:
        sections.append((
            "preamble",
            "".join(lines[:headings[0][0] - 1]),
            1,
            headings[0][0] - 1,
        ))
    for index, (start, title, level) in enumerate(headings):
        end = headings[index + 1][0] - 1 if index + 1 < len(headings) else len(lines)
        ticket_match = re.search(r"\b(TCK-\d{4,})\b", title)
        section_name = ticket_match.group(1) if ticket_match else title
        sections.append((section_name, "".join(lines[start - 1:end]), start, end))
    return sections


def chunk_markdown(
    document: PreprocessedDocument,
    max_tokens: int,
    overlap_tokens: int,
    counter: TokenCounter,
) -> list[dict]:
    text = document.original_text
    sections = parse_markdown_sections(text)
    if not sections:
        return split_fallback_document(
            document, "section", max_tokens, overlap_tokens, counter
        )

    chunks: list[dict] = []
    is_ticket_history = "historique_tickets" in document.source
    for section_name, section_text, start, end in sections:
        content_type = "ticket" if is_ticket_history and section_name.startswith("TCK-") else "section"
        for part, offset_start, offset_end in split_text_with_offsets(
            section_text, max_tokens, overlap_tokens, counter
        ):
            chunk_start, chunk_end = _line_range(
                section_text, offset_start, offset_end, start
            )
            chunks.append(make_chunk(
                document, part, content_type, section_name, chunk_start, chunk_end
            ))
    return chunks


def chunk_document(
    document: PreprocessedDocument,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
    counter: TokenCounter | None = None,
) -> list[dict]:
    counter = counter or _DEFAULT_COUNTER
    if max_tokens < 1 or overlap_tokens < 0 or overlap_tokens >= max_tokens:
        raise ValueError("max_tokens doit être positif et overlap_tokens inférieur")
    if not document.allowed_roles or not document.original_text.strip():
        return []
    if document.file_type == "py":
        return chunk_python(document, max_tokens, overlap_tokens, counter)
    if document.file_type == "md":
        return chunk_markdown(document, max_tokens, overlap_tokens, counter)
    return split_fallback_document(
        document, "document", max_tokens, overlap_tokens, counter
    )


def chroma_metadata(metadata: dict) -> dict:
    """Conserve les 8 métadonnées du schéma dans des types acceptés par Chroma."""
    result = dict(metadata)
    result["allowed_roles"] = ",".join(metadata["allowed_roles"])
    result.pop("text", None)
    return result


def run_pipeline(
    repository: str | Path,
    acl_policy: str | Path,
    output_dir: str | Path,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
    counter: TokenCounter | None = None,
    require_tokenizer: bool = False,
) -> dict:
    repository = Path(repository)
    acl_policy = Path(acl_policy)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    documents = preprocess_repository(repository, acl_policy)
    counter = counter or _DEFAULT_COUNTER
    if require_tokenizer and counter.tokenizer is None:
        raise RuntimeError(
            f"The local tokenizer {counter.tokenizer_name!r} is required for chunking"
        )
    all_chunks: list[dict] = []
    for document in documents:
        all_chunks.extend(chunk_document(
            document, max_tokens, overlap_tokens, counter
        ))

    chunks_path = output_dir / "chunks.jsonl"
    with chunks_path.open("w", encoding="utf-8", newline="\n") as handle:
        for chunk in all_chunks:
            handle.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    token_sizes = [counter.count(chunk["text"]) for chunk in all_chunks]
    sorted_sizes = sorted(token_sizes)
    median = (
        sorted_sizes[len(sorted_sizes) // 2]
        if len(sorted_sizes) % 2
        else (
            sorted_sizes[len(sorted_sizes) // 2 - 1]
            + sorted_sizes[len(sorted_sizes) // 2]
        ) / 2
    ) if sorted_sizes else 0

    report = {
        "files_processed": len(documents),
        "chunks_generated": len(all_chunks),
        "configuration": {
            "max_tokens": max_tokens,
            "overlap_tokens": overlap_tokens,
            "tokenizer": counter.tokenizer_name,
            "tokenizer_loaded": counter.tokenizer is not None,
            "tokenizer_load_error": counter.tokenizer_error,
        },
        "token_distribution": {
            "min": min(token_sizes) if token_sizes else 0,
            "average": round(sum(token_sizes) / len(token_sizes), 2) if token_sizes else 0,
            "median": median,
            "max": max(token_sizes) if token_sizes else 0,
        },
        "chunks_over_limit": sum(size > max_tokens for size in token_sizes),
        "documents_with_errors": [
            {"source": document.source, "errors": document.errors}
            for document in documents if document.errors
        ],
    }
    (output_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", default=str(base / "depot_entreprise"))
    parser.add_argument("--policy", default=str(base / "acl_policy.json"))
    parser.add_argument("--output", default=str(base / "data_index"))
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--overlap-tokens", type=int, default=DEFAULT_OVERLAP_TOKENS)
    parser.add_argument(
        "--allow-approximate-tokens",
        action="store_true",
        help="Allow the character-based token estimate if Qwen's tokenizer is unavailable",
    )
    args = parser.parse_args()
    if args.overlap_tokens >= args.max_tokens:
        parser.error("--overlap-tokens must be smaller than --max-tokens")
    report = run_pipeline(
        args.repository,
        args.policy,
        args.output,
        args.max_tokens,
        args.overlap_tokens,
        require_tokenizer=not args.allow_approximate_tokens,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
