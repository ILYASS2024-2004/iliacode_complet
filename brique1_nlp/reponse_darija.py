"""Question en darija : le modèle ne la reçoit jamais.

Avec du code et une demande reconnue, on envoie une demande écrite en français.
Sinon, on demande à l'utilisateur de reformuler.
"""
from __future__ import annotations

import re

_CODE = re.compile(r"```(?:\w+\n)?(.*?)```|`([^`]+)`", re.S)
_MOT = re.compile(r"[\w\u0600-\u06FF]+")

_MARQUEURS = frozenset("""
3afak 3lach 3awni 3awnni bghit bghina chno chnou chre7 chreh kifach kifash kidayr dyal dyali dyalo dyalha
wach kayn kayna kaydir kadir katdir khdam khdama liya lia fhemni fhmni nfhem ma3ndich 3ndi daba mzyan bezzaf
goul kteb jawbni far9 hadchi hada hadi 7it walakin ghadi khassni 9elleb fessar
شنو علاش كيفاش ديال بغيت واش عافاك دابا بزاف هادشي كاين خاصني ليا كيدير كتدير
""".split())

_EXPLIQUER = frozenset("chre7 chreh fhemni fhmni nfhem fessar kaydir kadir katdir كيدير كتدير".split())
_TESTS = frozenset("test tests pytest".split())

AVIS = "_Réponse en français : la génération en darija n’est pas encore fiable._\n\n"
REFORMULER = (
    "Je ne traite pas encore bien cette demande en darija. "
    "Pouvez-vous la reformuler en français ou en anglais ?"
)


def _mots(texte: str) -> set[str]:
    return set(_MOT.findall(_CODE.sub(" ", texte).lower()))


def est_darija(texte: str) -> bool:
    """Vrai si le texte hors code contient au moins un marqueur darija."""
    return bool(_mots(texte) & _MARQUEURS)


def preparer(demande: str) -> str | None:
    """Demande à envoyer au modèle, ou None s'il faut faire reformuler."""
    if not est_darija(demande):
        return demande
    blocs = [(a or b).strip() for a, b in _CODE.findall(demande)]
    code = "\n\n".join(bloc for bloc in blocs if bloc)
    mots = _mots(demande)
    if not code:
        return None
    if mots & _TESTS:
        consigne = "Écris des tests pytest pour ce code :"
    elif mots & _EXPLIQUER:
        consigne = "Explique ce que fait ce code :"
    else:
        return None
    return f"{consigne}\n```python\n{code}\n```"


def finaliser(demande: str, reponse: str) -> str:
    """Ajoute l'avis à l'utilisateur quand la question était en darija."""
    return AVIS + reponse if est_darija(demande) else reponse
