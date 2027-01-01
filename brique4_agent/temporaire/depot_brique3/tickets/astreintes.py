"""Planning des astreintes du support : rotation, échanges, repos et congés."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable, Mapping, Sequence


REPOS_MINIMAL_HEURES = 11


def generer_rotation_astreinte(
    agents: Sequence[str],
    debut: date,
    semaines: int,
) -> list[dict[str, Any]]:
    """Affecte un agent par semaine, à tour de rôle, à partir d'un lundi.

    EN: Generate the weekly on-call rotation.
    Darija: chkoun 3ndo l-astreinte kol simana (جدول المداومة).
    """
    if not agents or semaines < 1:
        raise ValueError("au moins un agent et une semaine sont requis")
    if debut.weekday() != 0:
        raise ValueError("la rotation commence un lundi")
    return [
        {"semaine": debut + timedelta(weeks=rang), "agent": agents[rang % len(agents)]}
        for rang in range(semaines)
    ]


def trouver_agent_astreinte(rotation: Iterable[Mapping[str, Any]], jour: date) -> str | None:
    """Retourne l'agent de garde pour une date, ou None hors planning.

    EN: Find who is on call on a given day.
    Darija: chkoun f l-garde had nhar (شكون ف المداومة).
    """
    for creneau in rotation:
        if creneau["semaine"] <= jour < creneau["semaine"] + timedelta(weeks=1):
            return creneau["agent"]
    return None


def echanger_astreinte(
    rotation: Sequence[Mapping[str, Any]],
    premiere: date,
    seconde: date,
) -> list[dict[str, Any]]:
    """Échange les agents de deux semaines sans modifier le planning reçu.

    EN: Swap two on-call weeks between agents.
    Darija: nbeddlo l-garde m3a chi wa7ed (تبديل المداومة).
    """
    agents = {creneau["semaine"]: creneau["agent"] for creneau in rotation}
    if premiere not in agents or seconde not in agents:
        raise ValueError("semaine absente du planning")
    agents[premiere], agents[seconde] = agents[seconde], agents[premiere]
    return [{"semaine": semaine, "agent": agent} for semaine, agent in agents.items()]


def verifier_repos_minimal(fin_service: datetime, reprise: datetime) -> bool:
    """Vérifie les 11 heures de repos entre une intervention et la reprise.

    EN: Check the minimum rest time after a night intervention.
    Darija: wach l-agent rta7 bma fih l-kifaya (واش الموظف ارتاح).
    """
    if reprise < fin_service:
        raise ValueError("la reprise précède la fin de service")
    return reprise - fin_service >= timedelta(hours=REPOS_MINIMAL_HEURES)


def detecter_conflits_conges(
    rotation: Iterable[Mapping[str, Any]],
    conges: Mapping[str, tuple[date, date]],
) -> list[date]:
    """Liste les semaines où l'agent de garde est en congé, bornes incluses.

    EN: Find on-call weeks that overlap an agent's leave.
    Darija: l-garde katji f wqt l-congé (المداومة ف وقت العطلة).
    """
    conflits = []
    for creneau in rotation:
        absence = conges.get(creneau["agent"])
        lundi = creneau["semaine"]
        if absence and absence[0] <= lundi + timedelta(days=6) and absence[1] >= lundi:
            conflits.append(lundi)
    return conflits


def langues_non_couvertes(
    agents: Iterable[Mapping[str, Any]],
    langues: Iterable[str] = ("FR", "EN", "DARIJA"),
) -> list[str]:
    """Retourne les langues qu'aucun agent présent ne parle.

    EN: List the languages missing from the team on duty.
    Darija: chmen lougha ma kayhder biha 7ta wa7ed (اللغات الناقصة ف الفريق).
    """
    parlees = {langue.upper() for agent in agents for langue in agent["langues"]}
    return [langue for langue in langues if langue not in parlees]
