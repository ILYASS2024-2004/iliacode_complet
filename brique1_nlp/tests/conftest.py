"""Rend le paquet ``brique1_nlp`` importable, quel que soit le nom du dossier cloné."""
import importlib.util
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]

if "brique1_nlp" not in sys.modules:
    spec = importlib.util.spec_from_file_location(
        "brique1_nlp", RACINE / "__init__.py", submodule_search_locations=[str(RACINE)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["brique1_nlp"] = module
    spec.loader.exec_module(module)
