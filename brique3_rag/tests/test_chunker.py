import ast
import json
from pathlib import Path

from brique3_rag.chunker import (
    chroma_metadata,
    chunk_document,
    chunk_python,
    count_tokens,
    run_pipeline,
    split_text_with_offsets,
)
from brique3_rag.preprocessing import (
    PreprocessedDocument,
    load_acl_policy,
    load_document,
)


BASE = Path(__file__).resolve().parents[1]
REPOSITORY = BASE / "depot_entreprise"
POLICY = BASE / "acl_policy.json"
METADATA_KEYS = {
    "chunk_id",
    "document_id",
    "source",
    "content_type",
    "section",
    "start_line",
    "end_line",
    "allowed_roles",
}


def test_python_chunk_preserves_structure_and_metadata():
    policy = load_acl_policy(POLICY)
    document = load_document(REPOSITORY / "tickets" / "astreintes.py", REPOSITORY, policy)
    chunks = chunk_document(document)

    assert chunks
    assert any("generer_rotation_astreinte" in chunk["text"] for chunk in chunks)
    assert all(set(chunk) == METADATA_KEYS | {"text"} for chunk in chunks)
    assert all(chunk["start_line"] >= 1 for chunk in chunks)
    assert all(chunk["allowed_roles"] for chunk in chunks)


def test_markdown_ticket_history_never_mixes_tickets():
    policy = load_acl_policy(POLICY)
    document = load_document(
        REPOSITORY / "docs" / "historique_tickets.md",
        REPOSITORY,
        policy,
    )
    chunks = chunk_document(document)
    ticket_chunks = [chunk for chunk in chunks if chunk["content_type"] == "ticket"]

    assert ticket_chunks
    assert all(chunk["section"].startswith("TCK-") for chunk in ticket_chunks)


def test_chunk_ids_are_stable_and_acl_is_loaded():
    policy = load_acl_policy(POLICY)
    document = load_document(
        REPOSITORY / "deploiement" / "acces_prod.md",
        REPOSITORY,
        policy,
    )
    first = chunk_document(document)
    second = chunk_document(document)

    assert first == second
    assert all(chunk["allowed_roles"] == ["admin"] for chunk in first)


def test_chunk_sizes_and_chroma_metadata_types():
    policy = load_acl_policy(POLICY)
    document = load_document(REPOSITORY / "docs" / "conventions.md", REPOSITORY, policy)
    chunks = chunk_document(document, max_tokens=300, overlap_tokens=30)

    assert all(count_tokens(chunk["text"]) <= 300 for chunk in chunks)
    metadata = chroma_metadata(chunks[0])
    assert isinstance(metadata["allowed_roles"], str)
    assert "text" not in metadata


def test_real_pipeline_output(tmp_path):
    report = run_pipeline(REPOSITORY, POLICY, tmp_path)
    chunks = [
        json.loads(line)
        for line in (tmp_path / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    assert report["files_processed"] == 34
    assert report["chunks_generated"] > 0
    assert report["chunks_over_limit"] == 0
    assert all(chunk["text"].strip() for chunk in chunks)


def test_python_chunking_preserves_module_code_and_multilingual_text():
    source = (
        '# Préambule\n'
        'GREETING = "مرحبا 🌿"\n'
        '\n'
        'def saluer():\n'
        '    """Hello, salam 3likom."""\n'
        '    return "bonjour"\n'
        '\n'
        '\n'
        'def answer():\n'
        '    return "hello"\n'
        '\n'
        'TRAILING = "شكرا"\n'
    )
    document = PreprocessedDocument(
        source="synthetic.py",
        document_id="synthetic",
        file_type="py",
        original_text=source,
        processed_text=source,
        start_line_count=len(source.splitlines()),
        allowed_roles=["admin"],
        ast_tree=ast.parse(source),
    )

    class CharacterCounter:
        tokenizer = None

        def count(self, text):
            return len(text)

    chunks = chunk_python(document, 1000, 50, CharacterCounter())

    assert "".join(chunk["text"] for chunk in chunks) == source
    assert any("مرحبا 🌿" in chunk["text"] for chunk in chunks)
    assert any("salam 3likom" in chunk["text"] for chunk in chunks)
    assert any("شكرا" in chunk["text"] for chunk in chunks)


def test_tokenizer_offsets_keep_multilingual_source_slices_intact():
    text = "Français العربية Darija 3likom"

    class CharacterTokenizer:
        def __call__(self, value, **kwargs):
            return {
                "input_ids": list(range(len(value))),
                "offset_mapping": [(index, index + 1) for index in range(len(value))],
            }

    class CharacterCounter:
        tokenizer = CharacterTokenizer()

        def count(self, value):
            return len(value)

    chunks = split_text_with_offsets(text, 12, 3, CharacterCounter())

    assert chunks
    assert all(part == text[start:end] for part, start, end in chunks)
    assert all(len(part) <= 12 for part, _, _ in chunks)
    assert chunks[0][1] == 0
    assert chunks[-1][2] == len(text)
    assert all(
        previous[2] > current[1]
        for previous, current in zip(chunks, chunks[1:])
    )
