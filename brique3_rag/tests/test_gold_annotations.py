import ast
import json
from pathlib import Path

from brique3_rag.chunker import parse_markdown_sections
from brique3_rag.preprocessing import load_acl_policy, resolve_acl


BASE = Path(__file__).resolve().parents[1]
REPOSITORY = BASE / "depot_entreprise"
GOLD_PATH = BASE / "paires_gold.json"
POLICY_PATH = BASE / "acl_policy.json"


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _sections(path: Path, text: str) -> set[str]:
    if path.suffix == ".md":
        return {
            name
            for name, _, _, _ in parse_markdown_sections(text)
        }
    tree = ast.parse(text)
    return {
        "module",
        *(
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        ),
    }


def test_gold_citations_match_real_sources_and_acl():
    gold = json.loads(
        GOLD_PATH.read_text(encoding="utf-8"),
        object_pairs_hook=_unique_object,
    )
    policy = load_acl_policy(POLICY_PATH)

    assert len(gold["pairs"]) == 38
    assert len({pair["id"] for pair in gold["pairs"]}) == 38

    for pair in gold["pairs"]:
        if pair["id"] in {"GOLD-029", "GOLD-030"}:
            assert pair.get("allowed_roles") == ["admin"]
        passages = pair["relevant_passages"]
        assert pair.get("requires_multiple_passages", False) == (len(passages) > 1)
        passage_roles = []

        for passage in passages:
            source_path = REPOSITORY / Path(passage["source"])
            text = source_path.read_text(encoding="utf-8")
            lines = text.splitlines()
            start, end = passage["start_line"], passage["end_line"]
            assert 1 <= start <= end <= len(lines), pair["id"]

            excerpt = lines[start - 1:end]
            quote_lines = [
                line.strip()
                for line in passage.get("quote", "").splitlines()
                if line.strip()
            ]
            assert quote_lines, pair["id"]
            assert all(
                any(quote in source_line for source_line in excerpt)
                for quote in quote_lines
            ), pair["id"]
            assert passage["section"] in _sections(source_path, text), pair["id"]
            passage_roles.append(set(resolve_acl(passage["source"], policy)))

        source_roles = set.intersection(*passage_roles)
        allowed_roles = set(pair.get("allowed_roles", source_roles))
        assert allowed_roles and allowed_roles <= source_roles, pair["id"]
