from brique3_rag.eval_recall import evaluate_recall, token_overlap_retrieve


POLICY = {
    "docs": {"admin", "dev", "testeur", "stagiaire"},
    "tickets": {"admin", "dev", "testeur", "stagiaire"},
    "deploiement": {"admin"},
}


def chunk(source, start, end, text, roles, section="test"):
    return {
        "source": source,
        "start_line": start,
        "end_line": end,
        "text": text,
        "allowed_roles": roles,
        "section": section,
    }


def gold_pair(
    pair_id,
    question,
    passages,
    allowed_roles=None,
    multi=False,
):
    pair = {
        "id": pair_id,
        "question": question,
        "relevant_passages": passages,
        "requires_multiple_passages": multi,
    }
    if allowed_roles is not None:
        pair["allowed_roles"] = allowed_roles
    return pair


def passage(source, start, end):
    return {"source": source, "start_line": start, "end_line": end}


def test_recall_uses_source_and_line_ranges_not_chunk_ids():
    gold = {
        "pairs": [
            gold_pair(
                "GOLD-TEST-1",
                "What is the SLA limit?",
                [passage("docs/policy.md", 10, 12)],
            )
        ]
    }
    chunks = [
        chunk("docs/policy.md", 1, 5, "unrelated data", ["admin", "dev", "testeur", "stagiaire"]),
        chunk("docs/policy.md", 11, 14, "SLA limit is defined", ["admin", "dev", "testeur", "stagiaire"]),
    ]

    report = evaluate_recall(gold, chunks, POLICY, roles=["admin"])

    question = report["by_role"]["admin"]["questions"][0]
    assert question["metrics"]["recall@1"]["value"] == 1.0
    assert report["global"]["recall@1"] == 1.0


def test_multi_passage_recall_counts_each_gold_passage_once():
    gold = {
        "pairs": [
            gold_pair(
                "GOLD-TEST-2",
                "Compare policy and implementation",
                [
                    passage("docs/policy.md", 10, 12),
                    passage("tickets/logic.py", 20, 25),
                ],
                multi=True,
            )
        ]
    }
    chunks = [
        chunk("docs/policy.md", 10, 12, "compare policy implementation", ["admin", "dev", "testeur", "stagiaire"]),
        chunk("tickets/logic.py", 20, 25, "different passage", ["admin", "dev", "testeur", "stagiaire"]),
    ]

    def retrieve(question, candidates, limit):
        return list(candidates)[:limit]

    report = evaluate_recall(gold, chunks, POLICY, roles=["admin"], retriever=retrieve)
    metrics = report["by_role"]["admin"]["questions"][0]["metrics"]

    assert metrics["recall@1"]["value"] == 0.5
    assert metrics["recall@3"]["value"] == 1.0


def test_confidential_question_is_hidden_from_non_admin_and_admin_only_chunks_never_leak():
    gold = {
        "pairs": [
            gold_pair(
                "GOLD-ADMIN",
                "What is the confidential value?",
                [passage("deploiement/private.md", 1, 3)],
                allowed_roles=["admin"],
            ),
            gold_pair(
                "GOLD-PUBLIC",
                "What is the public rule?",
                [passage("docs/public.md", 1, 2)],
            ),
        ]
    }
    chunks = [
        chunk("deploiement/private.md", 1, 3, "confidential value 450", ["admin"]),
        chunk("docs/public.md", 1, 2, "public rule is clear", ["admin", "dev", "testeur", "stagiaire"]),
    ]
    leaking_retriever_calls = []

    def retrieve(question, candidates, limit):
        leaking_retriever_calls.append((question, [candidate["source"] for candidate in candidates]))
        # Simulate a faulty retriever returning an unauthorized chunk anyway.
        return [chunks[0], *candidates][:limit]

    report = evaluate_recall(gold, chunks, POLICY, roles=["admin", "stagiaire"], retriever=retrieve)
    trainee = report["by_role"]["stagiaire"]

    assert trainee["excluded_questions"] == 1
    assert [item["id"] for item in trainee["questions"]] == ["GOLD-PUBLIC"]
    assert all(
        citation["source"] != "deploiement/private.md"
        for item in trainee["questions"]
        for citation in item["retrieved"]
    )
    trainee_candidates = [
        candidate_sources
        for question, candidate_sources in leaking_retriever_calls
        if question == "What is the public rule?"
        and "deploiement/private.md" not in candidate_sources
    ]
    assert trainee_candidates


def test_default_overlap_retriever_ranks_term_matches():
    candidates = [
        chunk("docs/a.md", 1, 1, "unrelated contents", ["admin"]),
        chunk("docs/b.md", 1, 1, "SLA P1 deadline is two hours", ["admin"]),
    ]

    results = token_overlap_retrieve("What is the P1 SLA deadline?", candidates, 1)

    assert results[0]["source"] == "docs/b.md"


def test_progress_callback_reports_only_questions_visible_to_the_role():
    gold = {
        "pairs": [
            gold_pair(
                "admin-only",
                "What is the private rule?",
                [passage("deploiement/private.md", 1, 1)],
                allowed_roles=["admin"],
            ),
            gold_pair(
                "public",
                "What is the public rule?",
                [passage("docs/public.md", 1, 1)],
            ),
        ]
    }
    chunks = [
        chunk("docs/public.md", 1, 1, "public rule", ["admin", "stagiaire"]),
    ]
    progress = []

    report = evaluate_recall(
        gold,
        chunks,
        POLICY,
        roles=["stagiaire"],
        progress_callback=lambda *event: progress.append(event),
    )

    assert len(progress) == 1
    assert progress[0][:3] == ("stagiaire", 1, 1)
    assert progress[0][3] >= 0
    assert report["by_role"]["stagiaire"]["excluded_questions"] == 1
