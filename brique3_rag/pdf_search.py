"""Local text-layer search. Callers supply only authorized repository paths."""

import re
from functools import lru_cache


@lru_cache(maxsize=16)
def _extract(path, version):
    from pypdf import PdfReader

    with path.open("rb") as stream:
        reader = PdfReader(stream)
        return tuple(page.extract_text() or "" for page in reader.pages)


def pages(path):
    return _extract(path, path.stat().st_mtime_ns)


def search_pdf(root, paths, query, limit):
    from pypdf.errors import PyPdfError

    terms = set(re.findall(r"\w{3,}", query.casefold())) - {
        "the",
        "and",
        "les",
        "des",
        "pour",
        "dans",
        "pdf",
        "what",
        "how",
        "are",
    }
    hits = []
    skipped = 0
    for name in paths:
        try:
            text = pages(root / name)
        except (
            PyPdfError,
            OSError,
            ValueError,
            KeyError,
            IndexError,
            NotImplementedError,
        ):
            skipped += 1
            continue
        if not any(page.strip() for page in text):
            skipped += 1
        for number, page in enumerate(text, 1):
            for offset in range(0, len(page), 900):
                excerpt = page[offset : offset + 1050].strip()
                score = len(terms.intersection(re.findall(r"\w+", excerpt.casefold())))
                if score:
                    hits.append((score, name, number, excerpt))
    results = []
    seen = set()
    for _, name, number, excerpt in sorted(hits, reverse=True):
        if (name, number) in seen:
            continue
        seen.add((name, number))
        results.append(
            {
                "source": name,
                "lignes": [number, number],
                "page": number,
                "kind": "pdf",
                "texte": excerpt,
                "id": f"{name}:{number}",
            }
        )
        if len(results) == limit:
            break
    return results, skipped
