"""Remboursement des frais professionnels (barèmes fictifs)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Mapping

from facturation.calcul import arrondir_monnaie, decimaliser


PLAFOND_REPAS_MAD = Decimal("150")
TAUX_KM_MAD = Decimal("2.50")
SEUIL_JUSTIFICATIF_MAD = Decimal("50")
DELAI_DEPOT_JOURS = 45


def calculer_frais_kilometriques(kilometres: Any, aller_retour: bool = False) -> Decimal:
    """Rembourse 2,50 MAD par kilomètre parcouru avec un véhicule personnel.

    EN: Compute the mileage allowance.
    Darija: ch7al kayrej3o 3la l-kilométrage (تعويض الكيلومترات).
    """
    distance = decimaliser(kilometres)
    if distance < 0:
        raise ValueError("distance négative")
    return arrondir_monnaie(distance * (2 if aller_retour else 1) * TAUX_KM_MAD)


def calculer_remboursement_repas(montant: Any, convives: int = 1) -> Decimal:
    """Rembourse un repas dans la limite de 150 MAD par personne.

    EN: Compute the reimbursed amount of a business meal.
    Darija: ch7al kayt3ewed 3la l-makla (تعويض الأكل).
    """
    if convives < 1:
        raise ValueError("au moins un convive")
    return arrondir_monnaie(min(decimaliser(montant), PLAFOND_REPAS_MAD * convives))


def justificatif_obligatoire(montant: Any) -> bool:
    """Exige un reçu à partir de 50 MAD.

    EN: Tell whether an expense needs a receipt.
    Darija: wach khass l-bon (واش خاص الوصل).
    """
    return decimaliser(montant) >= SEUIL_JUSTIFICATIF_MAD


def depot_dans_les_delais(date_depense: date, date_depot: date) -> bool:
    """Accepte une dépense déposée dans les 45 jours.

    EN: Check the expense report submission deadline.
    Darija: wach ba9i l-we9t bach ndefe3 note de frais (أجل وضع المصاريف).
    """
    return 0 <= (date_depot - date_depense).days <= DELAI_DEPOT_JOURS


def detecter_frais_en_double(lignes: Iterable[Mapping[str, Any]]) -> list[int]:
    """Retourne la position des dépenses déjà saisies (date, montant, fournisseur).

    EN: Detect duplicate expense claims.
    Darija: nafs l-masrouf m3awed jouj merrat (مصروف مكرر).
    """
    vues, doublons = set(), []
    for position, ligne in enumerate(lignes):
        cle = (ligne["date"], decimaliser(ligne["montant"]), str(ligne["fournisseur"]).casefold())
        if cle in vues:
            doublons.append(position)
        vues.add(cle)
    return doublons
