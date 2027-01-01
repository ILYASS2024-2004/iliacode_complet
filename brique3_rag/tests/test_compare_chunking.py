from brique3_rag.compare_chunking import _gold_context_coverage


def _chunk(start, end, roles):
    return {
        "source": "docs/policy.md",
        "start_line": start,
        "end_line": end,
        "allowed_roles": roles,
    }


def test_context_coverage_requires_one_authorized_chunk_to_contain_the_passage():
    pairs = [
        {
            "id": "GOLD-ONE",
            "relevant_passages": [
                {"source": "docs/policy.md", "start_line": 10, "end_line": 20}
            ],
        },
        {
            "id": "GOLD-TWO",
            "relevant_passages": [
                {"source": "docs/policy.md", "start_line": 30, "end_line": 40}
            ],
        },
    ]
    chunks = [
        _chunk(10, 15, ["dev"]),
        _chunk(15, 20, ["dev"]),
        _chunk(10, 20, ["admin"]),
        _chunk(28, 42, ["dev"]),
    ]

    coverage = _gold_context_coverage(
        pairs,
        chunks,
        role="dev",
        evaluated_ids={"GOLD-ONE", "GOLD-TWO"},
    )

    assert coverage == {
        "gold_passages_contained_in_one_chunk": 1,
        "gold_passages_total": 2,
        "single_chunk_context_rate": 0.5,
    }
