"""Configuration pytest du dépôt.

Place la racine du dépôt en tête de `sys.path`. Les tests s'exécutent ainsi
depuis n'importe quel dossier, et une copie du dépôt teste son propre code.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "ticket_ouvert(reference): échec attendu tant que le ticket est ouvert"
    )
