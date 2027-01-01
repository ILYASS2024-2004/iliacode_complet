"""Parc informatique prêté aux agents : garantie, affectation et renouvellement."""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Iterable, Mapping, Sequence


AGE_RENOUVELLEMENT_MOIS = 48


def valider_etiquette_materiel(etiquette: Any) -> bool:
    """Vérifie une étiquette d'inventaire du type PC-FES-0042.

    EN: Validate an asset tag.
    Darija: wach l-étiquette dyal l-materiel s7i7a (رقم الجهاز).
    """
    return isinstance(etiquette, str) and bool(re.fullmatch(r"(?:PC|ECR|IMP|TEL)-[A-Z]{3}-\d{4}", etiquette))


def calculer_age_mois(achat: date, jour: date) -> int:
    """Retourne le nombre de mois complets depuis l'achat.

    EN: Compute the age of a device in months.
    Darija: ch7al f 3mer l-PC (شحال ف عمر الجهاز).
    """
    if jour < achat:
        raise ValueError("date antérieure à l'achat")
    return (jour.year - achat.year) * 12 + jour.month - achat.month - (jour.day < achat.day)


def est_sous_garantie(achat: date, garantie_mois: int, jour: date) -> bool:
    """Indique si un matériel est encore couvert par la garantie.

    EN: Tell whether a device is still under warranty.
    Darija: wach l-garantie mazal khdama (واش الضمان مازال).
    """
    return calculer_age_mois(achat, jour) < garantie_mois


def affecter_materiel(
    parc: Sequence[Mapping[str, Any]],
    etiquette: str,
    agent: str,
) -> list[dict[str, Any]]:
    """Attribue un matériel libre à un agent, sans modifier le parc reçu.

    EN: Assign a laptop or device to an employee.
    Darija: n3tiw PC l chi agent (نعطيو جهاز للموظف).
    """
    resultat = [dict(item) for item in parc]
    for item in resultat:
        if item["etiquette"] == etiquette:
            if item.get("agent"):
                raise ValueError("matériel déjà attribué")
            item["agent"] = agent
            return resultat
    raise ValueError("étiquette inconnue")


def lister_materiel_a_renouveler(parc: Iterable[Mapping[str, Any]], jour: date) -> list[str]:
    """Liste les matériels d'au moins 48 mois, du plus ancien au plus récent.

    EN: List devices due for replacement.
    Darija: chmen PC khasso ytbeddel (الأجهزة اللي خاصها تتبدل).
    """
    anciens = [
        (item["achat"], item["etiquette"])
        for item in parc
        if calculer_age_mois(item["achat"], jour) >= AGE_RENOUVELLEMENT_MOIS
    ]
    return [etiquette for _, etiquette in sorted(anciens)]
