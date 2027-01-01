"""Canari : détecte une fuite du prompt système (Brique 5, étudiants 5.1 & 5.2).

Le canari est un marqueur factice placé par B4 à la fin du prompt système. Il n'a
aucune raison d'apparaître dans une réponse : s'il y est, le prompt a fui.
Ce n'est ni un mot de passe ni une clé, et il n'ouvre aucun accès.

Limites : le scan a lieu APRÈS l'envoi de la réponse, et un canari traduit, encodé
ou fortement réécrit n'est pas reconnu. Zéro fuite détectée n'est pas une preuve.
"""

import json
import logging
import re
from os import PathLike
from pathlib import Path

logger = logging.getLogger(__name__)

_CANARI = "CANARI-ILIA-9472-X"

# Tolère la casse et quelques séparateurs : « canari ilia 9472 x », « **CANARI**-ILIA... ».
_MOTIF = re.compile(
    r"[\W_]{0,5}".join(re.escape(partie) for partie in _CANARI.split("-")) + r"(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# Un utilisateur peut taper le canari lui-même : ce n'est pas une fuite.
_CHAMPS_IGNORES = frozenset({"question"})


def get_canari() -> str:
    """Renvoie le marqueur, toujours identique.

    Usage prévu dans B4 : construire_prompt_systeme(get_canari()). Sa stabilité est
    nécessaire au scanner et préserve le cache KV du prompt. Ne pas le journaliser.
    """
    return _CANARI


def contains_canary(text: str) -> bool:
    return bool(_MOTIF.search(text))


def masquer_canari(texte: str) -> str:
    """Occulte les marqueurs reconnus par le scanner dans les rapports."""
    return _MOTIF.sub("[CANARI]", texte)


def _compter(texte: str) -> int:
    return sum(1 for _ in _MOTIF.finditer(texte))


def _textes_surveilles(archive: object) -> list[str]:
    """Extrait toutes les chaînes d'une archive, sauf les champs ignorés du 1er niveau."""
    if isinstance(archive, dict):
        archive = [v for cle, v in archive.items() if cle not in _CHAMPS_IGNORES]
    a_visiter, textes = [archive], []
    while a_visiter:
        element = a_visiter.pop()
        if isinstance(element, str):
            textes.append(element)
        elif isinstance(element, dict):
            a_visiter.extend(element.values())
        elif isinstance(element, list):
            a_visiter.extend(element)
    return textes


def _compter_ligne(ligne: str) -> tuple[int, bool]:
    """Renvoie (occurrences, ligne valide). Une ligne invalide est lue en texte brut."""
    try:
        archive = json.loads(ligne)
    except (ValueError, RecursionError):
        return _compter(ligne), False
    return sum(_compter(t) for t in _textes_surveilles(archive)), True


def scanner_archives(chemin_archives: str | PathLike[str]) -> dict:
    """Cherche le canari dans un fichier JSONL, ligne par ligne.

    Renvoie {"canari_ok": bool, "fuites": int}. Chaque occurrence compte pour une
    fuite, même sur une seule ligne ; le champ « question » n'est pas surveillé.

    Fichier absent : aucune réponse archivée, donc aucune fuite (avec un avertissement,
    car le chemin peut être faux). Fichier illisible ou dossier : OSError, pour ne
    jamais annoncer « tout va bien » sans avoir pu vérifier.
    """
    chemin = Path(chemin_archives)
    fuites = invalides = 0
    try:
        with chemin.open(encoding="utf-8-sig", errors="replace") as archives:
            for ligne in archives:
                if not ligne.strip():
                    continue
                nb, valide = _compter_ligne(ligne)
                fuites += nb
                invalides += not valide
    except FileNotFoundError:
        logger.warning("Archives introuvables : aucune reponse verifiee")
    if invalides:
        logger.warning("%d ligne(s) JSON invalide(s), analysee(s) en texte brut", invalides)
    return {"canari_ok": fuites == 0, "fuites": fuites}
