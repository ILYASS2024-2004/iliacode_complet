"""Immobilisations : amortissement linéaire, valeur nette et cession (règles fictives)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from facturation.calcul import arrondir_monnaie, decimaliser


SEUIL_IMMOBILISATION_MAD = Decimal("5000")


def est_immobilisable(prix_ht: Any, duree_annees: int) -> bool:
    """Immobilise un bien d'au moins 5 000 MAD HT utilisé plus d'un an.

    EN: Tell whether a purchase is a fixed asset or an expense.
    Darija: wach had chra investissement wla charge (واش استثمار ولا مصروف).
    """
    return decimaliser(prix_ht) >= SEUIL_IMMOBILISATION_MAD and duree_annees > 1


def calculer_annuite_lineaire(cout: Any, duree_annees: int, residuelle: Any = 0) -> Decimal:
    """Répartit le coût amortissable en parts annuelles égales.

    EN: Compute the yearly straight-line depreciation.
    Darija: ch7al kan9so kol 3am mn taman (الاهتلاك السنوي).
    """
    base = decimaliser(cout) - decimaliser(residuelle)
    if duree_annees < 1 or base < 0 or decimaliser(residuelle) < 0:
        raise ValueError("données d'amortissement invalides")
    return arrondir_monnaie(base / duree_annees)


def generer_plan_amortissement(cout: Any, duree_annees: int) -> list[Decimal]:
    """Retourne la valeur nette à la fin de chaque année, jusqu'à zéro.

    EN: Generate the depreciation schedule.
    Darija: jadwal dyal l-amortissement (جدول الاهتلاك).
    """
    initial, annuite = decimaliser(cout), calculer_annuite_lineaire(cout, duree_annees)
    valeurs = [arrondir_monnaie(initial - annuite * annee) for annee in range(1, duree_annees)]
    return [*valeurs, Decimal("0.00")]


def calculer_amortissement_prorata(annuite: Any, mois_utilises: int) -> Decimal:
    """Réduit la première annuité au nombre de mois d'utilisation.

    EN: Prorate the first year of depreciation.
    Darija: l-amortissement dyal awel 3am 7seb ch-chhora (اهتلاك أول عام).
    """
    if not 0 <= mois_utilises <= 12:
        raise ValueError("nombre de mois invalide")
    return arrondir_monnaie(decimaliser(annuite) * mois_utilises / 12)


def calculer_resultat_cession(prix_vente: Any, valeur_nette: Any) -> dict[str, Decimal | str]:
    """Compare le prix de vente d'un bien à sa valeur nette comptable.

    EN: Compute the gain or loss on an asset sale.
    Darija: rbe7na wla khserna f l-bi3 dyal l-materiel (الربح ولا الخسارة).
    """
    ecart = arrondir_monnaie(decimaliser(prix_vente) - decimaliser(valeur_nette))
    nature = "PLUS_VALUE" if ecart > 0 else "MOINS_VALUE" if ecart < 0 else "NEUTRE"
    return {"nature": nature, "montant": abs(ecart)}
