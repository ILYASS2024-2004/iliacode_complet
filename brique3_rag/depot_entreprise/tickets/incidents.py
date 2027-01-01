"""Gestion des incidents majeurs : gravité, communication et disponibilité."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Iterable, Mapping, Sequence


NIVEAUX = {"faible": 1, "moyen": 2, "fort": 3}
FREQUENCE_COMMUNICATION_MINUTES = {"P1": 30, "P2": 120}
SECTIONS_COMPTE_RENDU = ("chronologie", "cause", "impact", "actions")


def calculer_priorite_incident(impact: str, urgence: str) -> str:
    """Croise impact et urgence pour obtenir une priorité de P1 à P4.

    EN: Derive the incident priority from impact and urgency.
    Darija: ch7al khatir l-incident (درجة خطورة العطل).
    """
    if impact not in NIVEAUX or urgence not in NIVEAUX:
        raise ValueError("impact ou urgence inconnu")
    total = NIVEAUX[impact] + NIVEAUX[urgence]
    return {6: "P1", 5: "P2", 4: "P3"}.get(total, "P4")


def detecter_incident_majeur(
    signalements: Iterable[datetime],
    seuil: int = 5,
    fenetre_minutes: int = 30,
) -> bool:
    """Signale une panne générale si assez d'alertes tombent dans la fenêtre.

    EN: Detect a major outage from a burst of reports.
    Darija: wach l-3otl 3end kolchi (واش العطل عند كلشي).
    """
    if seuil < 1:
        raise ValueError("seuil invalide")
    instants, largeur = sorted(signalements), timedelta(minutes=fenetre_minutes)
    return any(
        fin - debut <= largeur for debut, fin in zip(instants, instants[seuil - 1:])
    )


def calculer_minutes_indisponibles(periodes: Iterable[tuple[datetime, datetime]]) -> int:
    """Additionne les coupures sans compter deux fois celles qui se chevauchent.

    EN: Compute total downtime, merging overlapping outages.
    Darija: ch7al dyal d9aye9 w service wa9ef (مدة التوقف).
    """
    total, limite = timedelta(0), None
    for debut, fin in sorted(periodes):
        if fin < debut:
            raise ValueError("période inversée")
        depart = debut if limite is None else max(debut, limite)
        if fin > depart:
            total += fin - depart
        limite = fin if limite is None else max(limite, fin)
    return int(total.total_seconds() // 60)


def calculer_disponibilite(minutes_panne: int, jours: int = 30) -> float:
    """Retourne le pourcentage de disponibilité sur une période.

    EN: Compute service uptime.
    Darija: nisba li khdem fiha s-service (نسبة اشتغال الخدمة).
    """
    total = jours * 24 * 60
    if total <= 0 or not 0 <= minutes_panne <= total:
        raise ValueError("durée de panne ou période invalide")
    return round((total - minutes_panne) / total * 100, 3)


def prochaine_communication(priorite: str, derniere: datetime) -> datetime | None:
    """Donne l'heure du prochain message client ; None hors P1 et P2.

    EN: Schedule the next status update to customers.
    Darija: imta n3awdo nkhebro l-clients (إمتى نعاودو نخبرو الزبناء).
    """
    minutes = FREQUENCE_COMMUNICATION_MINUTES.get(priorite)
    return None if minutes is None else derniere + timedelta(minutes=minutes)


def sections_compte_rendu_manquantes(compte_rendu: Mapping[str, Any]) -> Sequence[str]:
    """Liste les sections vides d'un compte rendu d'incident.

    EN: Find the missing sections of a postmortem.
    Darija: chno na9es f t-ta9rir dyal l-3otl (شنو ناقص ف التقرير).
    """
    return [nom for nom in SECTIONS_COMPTE_RENDU if not str(compte_rendu.get(nom) or "").strip()]
