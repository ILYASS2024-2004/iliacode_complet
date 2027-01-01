"""Enquêtes de satisfaction envoyées après la clôture des tickets."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Iterable, Mapping, Sequence


NOTE_CSAT_SATISFAIT = 4
DELAI_ENTRE_ENQUETES_JOURS = 30


def valider_note_csat(note: Any) -> bool:
    """Vérifie qu'une note de satisfaction est un entier de 1 à 5.

    EN: Validate a customer satisfaction rating.
    Darija: wach n-no9ta dyal l-client s7i7a (نقطة رضا الزبون).
    """
    return isinstance(note, int) and not isinstance(note, bool) and 1 <= note <= 5


def calculer_csat(notes: Iterable[int]) -> float:
    """Retourne le pourcentage de notes supérieures ou égales à 4.

    EN: Compute the CSAT satisfaction percentage.
    Darija: ch7al f lmya dyal clients radyin (نسبة الزبناء الراضيين).
    """
    valeurs = list(notes)
    if any(not valider_note_csat(note) for note in valeurs):
        raise ValueError("note CSAT hors de l'échelle 1 à 5")
    if not valeurs:
        return 0.0
    satisfaits = sum(note >= NOTE_CSAT_SATISFAIT for note in valeurs)
    return round(satisfaits / len(valeurs) * 100, 2)


def calculer_nps(notes: Iterable[int]) -> float:
    """Retourne promoteurs (9-10) moins détracteurs (0-6), entre -100 et 100.

    EN: Compute the Net Promoter Score.
    Darija: wach l-clients kaynes7o bina (واش الزبناء كينصحو بينا).
    """
    valeurs = list(notes)
    if any(isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 10 for n in valeurs):
        raise ValueError("note NPS hors de l'échelle 0 à 10")
    if not valeurs:
        return 0.0
    promoteurs = sum(note >= 9 for note in valeurs)
    detracteurs = sum(note <= 6 for note in valeurs)
    return round((promoteurs - detracteurs) / len(valeurs) * 100, 2)


def detecter_client_insatisfait(notes: Sequence[int], seuil: int = 2, consecutives: int = 2) -> bool:
    """Signale un client dont les dernières notes sont toutes sous le seuil.

    EN: Detect an unhappy customer at risk of leaving.
    Darija: client ma3ajbouch l-7al (زبون ما راضيش).
    """
    if consecutives < 1:
        raise ValueError("consecutives doit être au moins 1")
    dernieres = list(notes)[-consecutives:]
    return len(dernieres) == consecutives and all(note <= seuil for note in dernieres)


def enquete_a_envoyer(
    ticket: Mapping[str, Any],
    derniere_enquete: datetime | None,
    maintenant: datetime,
) -> bool:
    """Autorise une enquête par client tous les 30 jours, après clôture.

    EN: Decide whether to send a satisfaction survey.
    Darija: wach nsifto l-istibyan l l-client (واش نصيفطو الاستبيان).
    """
    if ticket.get("statut") != "cloture":
        return False
    if derniere_enquete is None:
        return True
    return maintenant - derniere_enquete >= timedelta(days=DELAI_ENTRE_ENQUETES_JOURS)


def resumer_satisfaction_par_filiale(
    reponses: Iterable[Mapping[str, Any]],
) -> dict[str, float]:
    """Calcule le CSAT de chaque filiale, trié par nom.

    EN: Compare customer satisfaction between branches.
    Darija: r-rida dyal clients f kol filiale (الرضا حسب الفرع).
    """
    notes: dict[str, list[int]] = {}
    for reponse in reponses:
        notes.setdefault(str(reponse["filiale"]).upper(), []).append(reponse["note"])
    return {filiale: calculer_csat(notes[filiale]) for filiale in sorted(notes)}
