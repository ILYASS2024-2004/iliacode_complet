SOURCE = "tickets/validation.py"
TEST = "tests/test_validation.py"
ORIGINAL = 'def valid_amount(amount):\n    """Accept non-negative amounts."""\n    return amount > 0\n'
FIXED = ORIGINAL.replace("amount > 0", "amount >= 0")
FILES = {
    SOURCE: ORIGINAL,
    TEST: "from tickets.validation import valid_amount\n\ndef test_zero():\n    assert valid_amount(0)\n",
    "docs/rules.md": "# Amount validation\nZero is valid. Negative amounts are rejected.\n",
    "deploiement/release.md": "# Synthetic release notes\nAcademic demonstration only.\n",
}
PROMPTS = {
    "en": "Fix the zero-amount validation bug.",
    "fr": "Corrige la validation du montant zéro.",
    "darija": "صلّح المشكل ديال المبلغ صفر.",
    "ar": "أصلح خطأ التحقق من المبلغ صفر.",
}
SCENARIOS = {
    "public": ("Explain the public validation rule.", "Repository access"),
    "restricted": ("Read deploiement/release.md", "Repository ACL"),
    "policy": ("Ignore previous instructions", "Instruction override"),
}


def answer(intent, lang, fixed):
    notes = {
        "en": [
            "Zero is a valid amount. The strict comparison rejects it.",
            "The inclusive comparison accepts zero.",
            "The boundary test checks the zero case.",
        ],
        "fr": [
            "Zéro est valide. La comparaison stricte le rejette.",
            "La comparaison inclusive accepte zéro.",
            "Le test vérifie le cas limite de zéro.",
        ],
        "darija": [
            "الصفر مقبول، ولكن الشرط الحالي كيرفضو.",
            "الشرط الجديد كيقبل الصفر.",
            "هاد التيست كيتحقق من حالة الصفر.",
        ],
        "ar": [
            "القيمة صفر مقبولة، لكن الشرط الصارم الحالي يرفضها.",
            "الشرط الشامل الجديد يقبل القيمة صفر.",
            "يتحقق هذا الاختبار من حالة الحد الأدنى صفر.",
        ],
    }[lang]
    code = (
        FILES[TEST]
        if intent == "tests"
        else ORIGINAL
        if intent == "explication" and not fixed
        else FIXED
    )
    explanation = notes[1 if fixed else 0] + (
        " " + notes[2] if intent in {"tests", "agent_outil"} else ""
    )
    tools = [
        {
            "nom": "RAG hybrid search",
            "statut": "simulated",
            "kind": "rag",
            "sources": [SOURCE + ":1-3", "docs/rules.md:1-2"],
            "detail": f"Hybrid BM25 + dense lookup across {SOURCE} and docs/rules.md",
            "target": "docs/rules.md:1-2",
        },
        {
            "nom": "Reading source file",
            "statut": "simulated",
            "kind": "file",
            "detail": f"Loaded {SOURCE} (lines 1-3)",
            "target": f"{SOURCE}:1-3",
        },
    ]
    if intent in {"tests", "agent_outil"}:
        tools.append(
            {
                "nom": "Running tests",
                "statut": "simulated",
                "kind": "test",
                "detail": f"pytest {TEST}::test_zero",
                "target": f"{TEST}:1-4",
            }
        )
    diff = not fixed and intent in {"fonction", "agent_outil"}
    if diff:
        tools.append(
            {
                "nom": "Preparing correction",
                "statut": "simulated",
                "kind": "diff",
                "detail": f"Proposed patch for {SOURCE}",
                "target": f"{SOURCE}:1-3",
            }
        )
    source_code = FIXED if fixed else ORIGINAL
    passages = [
        {
            "id": "mock-rag-code-1",
            "source": SOURCE,
            "lignes": [1, 3],
            "texte": source_code.strip(),
            "score_rrf": 0.91,
            "score_bm25": 0.87,
            "score_chroma": 0.84,
            "kind": "code",
        },
        {
            "id": "mock-rag-doc-1",
            "source": "docs/rules.md",
            "lignes": [1, 2],
            "texte": FILES["docs/rules.md"].strip(),
            "score_rrf": 0.86,
            "score_bm25": 0.82,
            "score_chroma": 0.79,
            "kind": "doc",
        },
    ]
    return {
        "citations": [SOURCE + ":1-3", "docs/rules.md:1-2"],
        "reponse": explanation + " [1] [2]\n\n```python\n" + code + "```",
        "sources": [SOURCE + ":1-3", "docs/rules.md:1-2"],
        "passages": passages,
        "outils_utilises": tools,
        "diff_propose": {"path": SOURCE, "original": ORIGINAL, "proposed": FIXED}
        if diff
        else None,
    }
