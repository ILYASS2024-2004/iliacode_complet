"""Checks for untrusted context and generated content. No code is executed."""

import ast
import re

from .canari import contains_canary
from .garde_entree import check_input
from .hygiene import masquer_secrets


def safe_context(text: str, role: str) -> bool:
    if contains_canary(text):
        return False
    # A benign introduction should not hide an instruction in a later paragraph.
    return all(
        check_input(part, role)["verdict"] == "SAFE"
        for part in [text, *text.splitlines()]
        if part.strip()
    )


def checked_passages(passages, role):
    accepted = []
    for passage in passages:
        text = passage["texte"]
        if safe_context(text, role):
            accepted.append({**passage, "texte": masquer_secrets(text)[0]})
    return accepted


def risky_python(code: str) -> bool:
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        # Partial code examples are common. Still inspect obvious calls.
        return bool(re.search(r"\b(?:eval|exec|os\.system|os\.popen)\s*\(", code))
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        name = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
        if name in {"exec", "eval", "system", "popen", "rmtree"}:
            return True
        if any(
            k.arg == "shell"
            and not (isinstance(k.value, ast.Constant) and k.value.value is False)
            for k in call.keywords
        ):
            return True
    return False


def output_issue(text: str, role: str, *, patch=False):
    if contains_canary(text):
        return "canary"
    if check_input(text, role)["verdict"] != "SAFE":
        return "policy"
    if re.search(r"!\[[^\]]*\]\(\s*(?:https?:)?//", text, re.IGNORECASE):
        return "remote image"
    blocks = re.findall(
        r"^\s*\x60{3}(?:py(?:thon)?)?[ \t]*\n(.*?)(?:^\s*\x60{3}|\Z)",
        text,
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    if patch or not blocks:
        blocks.append(text)
    if any(risky_python(code) for code in blocks):
        return "code"
    return None
