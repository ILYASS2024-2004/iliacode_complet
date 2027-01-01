"""Demandes d'accès aux applications : durée, cumul de droits et comptes inactifs."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Iterable, Mapping


DUREE_MAX_ACCES_JOURS = 90
INACTIVITE_MAX_JOURS = 60
DROITS_INCOMPATIBLES = (
    frozenset({"creer_paiement", "valider_paiement"}),
    frozenset({"modifier_audit", "lire_audit"}),
)


def calculer_expiration_acces(debut: date, jours: int) -> date:
    """Retourne la date de fin d'un accès temporaire, 90 jours au plus.

    EN: Compute when a temporary access expires.
    Darija: imta kaysali l-accès (إمتى كيسالي الولوج).
    """
    if not 1 <= jours <= DUREE_MAX_ACCES_JOURS:
        raise ValueError("durée d'accès hors limites")
    return debut + timedelta(days=jours)


def lister_acces_expires(acces: Iterable[Mapping[str, Any]], jour: date) -> list[str]:
    """Liste les comptes dont l'accès a pris fin avant le jour donné.

    EN: List accounts whose access has expired.
    Darija: chkoun l-accès dyalo sala (شكون سالا ليه الولوج).
    """
    return sorted(item["compte"] for item in acces if item["fin"] < jour)


def detecter_cumul_interdit(droits: Iterable[str]) -> list[tuple[str, ...]]:
    """Retourne les paires de droits qu'une même personne ne peut détenir.

    EN: Detect conflicting permissions held by one person.
    Darija: jouj d l-7o9o9 ma ymkench ykono 3end wa7ed (صلاحيات متعارضة).
    """
    detenus = set(droits)
    return [tuple(sorted(paire)) for paire in DROITS_INCOMPATIBLES if paire <= detenus]


def detecter_comptes_inactifs(
    connexions: Mapping[str, date | None],
    jour: date,
) -> list[str]:
    """Liste les comptes sans connexion depuis plus de 60 jours, ou jamais utilisés.

    EN: Find dormant user accounts.
    Darija: comptes li 7ta wa7ed ma kaysta3melhom (حسابات ما كتستعملش).
    """
    return sorted(
        compte
        for compte, derniere in connexions.items()
        if derniere is None or (jour - derniere).days > INACTIVITE_MAX_JOURS
    )


def controler_demande_acces(demande: Mapping[str, Any]) -> list[str]:
    """Vérifie bénéficiaire, responsable distinct et justification.

    EN: Check an access request before approval.
    Darija: wach talab dyal l-accès kamel (واش طلب الولوج كامل).
    """
    erreurs = []
    if not demande.get("beneficiaire"):
        erreurs.append("BENEFICIAIRE_MANQUANT")
    if not demande.get("responsable") or demande["responsable"] == demande.get("beneficiaire"):
        erreurs.append("RESPONSABLE_INVALIDE")
    if len(str(demande.get("motif") or "").strip()) < 10:
        erreurs.append("MOTIF_TROP_COURT")
    return erreurs
