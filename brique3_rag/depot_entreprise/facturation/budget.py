"""Suivi budgétaire des services : répartition, consommation et projection."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping

from facturation.calcul import arrondir_monnaie, decimaliser


SEUIL_ALERTE_BUDGET = Decimal("0.90")


def repartir_budget_annuel(montant: Any) -> list[Decimal]:
    """Divise un budget en douze mois ; décembre absorbe l'arrondi.

    EN: Split a yearly budget into twelve months.
    Darija: n9esmo l-budget 3la 12 chher (تقسيم الميزانية على الشهور).
    """
    total = arrondir_monnaie(montant)
    if total < 0:
        raise ValueError("budget négatif")
    mensuel = arrondir_monnaie(total / 12)
    return [mensuel] * 11 + [total - mensuel * 11]


def evaluer_consommation_budget(budget: Any, depense: Any) -> str:
    """Retourne OK, ALERTE à partir de 90 % ou DEPASSE au-delà du budget.

    EN: Check budget consumption status.
    Darija: wach l-budget 9reb ysali (واش الميزانية قربات تسالي).
    """
    prevu, reel = decimaliser(budget), decimaliser(depense)
    if prevu <= 0 or reel < 0:
        raise ValueError("budget ou dépense invalide")
    if reel > prevu:
        return "DEPASSE"
    return "ALERTE" if reel >= prevu * SEUIL_ALERTE_BUDGET else "OK"


def projeter_depense_annuelle(depense: Any, mois_ecoules: int) -> Decimal:
    """Prolonge le rythme de dépense actuel jusqu'à décembre.

    EN: Forecast year-end spending.
    Darija: ch7al ghadi nserfo 7ta l-lekher d l-3am (توقع مصاريف العام).
    """
    if not 1 <= mois_ecoules <= 12:
        raise ValueError("nombre de mois invalide")
    return arrondir_monnaie(decimaliser(depense) / mois_ecoules * 12)


def comparer_budget_reel(
    budget: Mapping[str, Any],
    reel: Mapping[str, Any],
) -> dict[str, Decimal]:
    """Calcule l'écart par poste ; un écart positif est un dépassement.

    EN: Compare budget and actual spending by category.
    Darija: l-far9 bin l-budget w dakchi li tsref (الفرق بين الميزانية والمصروف).
    """
    return {
        poste: arrondir_monnaie(decimaliser(reel.get(poste, 0)) - decimaliser(budget.get(poste, 0)))
        for poste in sorted({*budget, *reel})
    }


def transferer_budget(
    budgets: Mapping[str, Any],
    source: str,
    cible: str,
    montant: Any,
) -> dict[str, Decimal]:
    """Déplace un montant entre deux postes, sans rendre la source négative.

    EN: Move budget from one category to another.
    Darija: n7ewlo l-floss mn poste l poste (تحويل بين بنود الميزانية).
    """
    if source not in budgets or cible not in budgets or source == cible:
        raise ValueError("postes budgétaires invalides")
    valeur, soldes = decimaliser(montant), {nom: decimaliser(v) for nom, v in budgets.items()}
    if valeur <= 0 or valeur > soldes[source]:
        raise ValueError("montant de transfert indisponible")
    soldes[source] -= valeur
    soldes[cible] += valeur
    return soldes
