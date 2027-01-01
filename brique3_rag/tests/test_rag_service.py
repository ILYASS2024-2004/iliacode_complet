import json

import pytest

from brique3_rag import rag_service
from brique3_rag.index_hybride import HybridSearchIndex


POLICY = {
    "docs/": ["admin", "dev", "testeur", "stagiaire"],
    "deploiement/": ["admin"],
}


class StubEmbedder:
    model_id = "service-test-embedder"

    def encode(self, texts):
        return [
            [
                float("sla" in text.casefold()),
                float("secret" in text.casefold()),
            ]
            for text in texts
        ]


def make_chunk(chunk_id, source, text, roles, start):
    return {
        "text": text,
        "chunk_id": chunk_id,
        "document_id": f"doc-{source}",
        "source": source,
        "content_type": "section",
        "section": chunk_id,
        "start_line": start,
        "end_line": start + 2,
        "allowed_roles": roles,
    }


def test_public_api_obeys_acl_and_returns_shared_contract(tmp_path, monkeypatch):
    acl_path = tmp_path / "acl_policy.json"
    acl_path.write_text(json.dumps(POLICY), encoding="utf-8")
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        make_chunk(
            "public",
            "docs/help.md",
            "P1 SLA response takes two hours",
            ["admin", "dev", "testeur", "stagiaire"],
            10,
        ),
        make_chunk(
            "private",
            "deploiement/prod.md",
            "Private production secret",
            ["admin"],
            1,
        ),
    ]
    chunks_path.write_text(
        "".join(json.dumps(chunk) + "\n" for chunk in chunks),
        encoding="utf-8",
    )
    index = HybridSearchIndex(
        tmp_path / "index",
        acl_path,
        embedder=StubEmbedder(),
    )
    index.build(chunks_path)
    monkeypatch.setattr(rag_service, "_get_index", lambda: index)

    trainee_result = rag_service.search_rag(
        "P1 SLA response",
        "stagiaire",
        top_k=3,
        use_reranker=False,
    )

    assert set(trainee_result) == {"passages", "passages_filtres_acl"}
    assert trainee_result["passages_filtres_acl"] == 1
    assert trainee_result["passages"]
    assert set(trainee_result["passages"][0]) == {
        "id",
        "source",
        "lignes",
        "texte",
        "score_chroma",
        "score_bm25",
        "score_rrf",
    }
    assert all(
        "deploiement/" not in passage["source"]
        and "secret" not in passage["texte"].casefold()
        for passage in trainee_result["passages"]
    )

    admin_result = rag_service.search_rag(
        "private production secret",
        "admin",
        top_k=5,
        use_reranker=False,
    )
    assert len(admin_result["passages"]) <= 5
    assert any(
        passage["source"] == "deploiement/prod.md"
        for passage in admin_result["passages"]
    )


@pytest.mark.parametrize(
    ("question", "role", "top_k"),
    [
        ("", "dev", 3),
        ("question", "", 3),
        ("question", "dev", 0),
        ("question", "dev", True),
    ],
)
def test_public_api_rejects_invalid_arguments(question, role, top_k):
    with pytest.raises(ValueError):
        rag_service.search_rag(question, role, top_k)
