"""Contrats d'abonnement : durée, préavis, indexation et résiliation (règles fictives)."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable, Mapping

from facturation.calcul import arrondir_monnaie, decimaliser


PREAVIS_JOURS = 60
PLAFOND_INDEXATION = Decimal("0.05")
TAUX_INDEMNITE = Decimal("0.50")
PLAFOND_INDEMNITE_MOIS = 6


def calculer_date_fin_contrat(debut: date, mois: int) -> date:
    """Retourne le dernier jour d'un contrat d'une durée en mois.

    EN: Compute the contract end date.
    Darija: imta kaysali l-contrat (إمتى كيسالي العقد).
    """
    if mois < 1:
        raise ValueError("durée du contrat invalide")
    rang = debut.month - 1 + mois
    annee, numero = debut.year + rang // 12, rang % 12 + 1
    dernier = calendar.monthrange(annee, numero)[1]
    if debut.day > dernier:
        return date(annee, numero, dernier)
    return date(annee, numero, debut.day) - timedelta(days=1)


def calculer_date_limite_preavis(fin: date, preavis_jours: int = PREAVIS_JOURS) -> date:
    """Retourne le dernier jour accepté pour demander la résiliation.

    EN: Compute the last day to give cancellation notice.
    Darija: akhir ajal bach l-client y7bes l-contrat (آخر أجل للإشعار).
    """
    if preavis_jours < 0:
        raise ValueError("préavis négatif")
    return fin - timedelta(days=preavis_jours)


def est_reconduit_tacitement(fin: date, demande_resiliation: date | None) -> bool:
    """Indique si le contrat se renouvelle faute de résiliation à temps.

    EN: Tell whether a contract renews automatically.
    Darija: wach l-contrat kayt3awed bo7do (واش العقد كيتجدد بوحدو).
    """
    return demande_resiliation is None or demande_resiliation > calculer_date_limite_preavis(fin)


def indexer_tarif(prix: Any, indice_base: Any, indice_actuel: Any) -> Decimal:
    """Révise un prix selon un indice, hausse limitée à 5 %, sans baisse.

    EN: Apply the yearly price indexation.
    Darija: ch7al kayzid taman kol 3am (الزيادة السنوية ف الثمن).
    """
    montant, base, actuel = decimaliser(prix), decimaliser(indice_base), decimaliser(indice_actuel)
    if montant < 0 or base <= 0 or actuel <= 0:
        raise ValueError("prix ou indice invalide")
    variation = min(max(actuel / base - 1, Decimal("0")), PLAFOND_INDEXATION)
    return arrondir_monnaie(montant * (1 + variation))


def calculer_indemnite_resiliation(mensualite: Any, mois_restants: int) -> Decimal:
    """Facture 50 % des mois restants, dans la limite de six mensualités.

    EN: Compute the early termination fee.
    Darija: ch7al ykhelles ila 7bes l-contrat qbel l-weqt (تعويض فسخ العقد).
    """
    montant = decimaliser(mensualite)
    if montant < 0 or mois_restants < 0:
        raise ValueError("mensualité ou durée négative")
    return arrondir_monnaie(montant * min(TAUX_INDEMNITE * mois_restants, PLAFOND_INDEMNITE_MOIS))


def lister_contrats_a_renegocier(
    contrats: Iterable[Mapping[str, Any]],
    reference: date,
    horizon_jours: int = 30,
) -> list[str]:
    """Liste les clients dont la date limite de préavis approche.

    EN: List contracts whose notice deadline is near.
    Darija: chmen contrats khassna nhedro 3lihom daba (العقود اللي قربات).
    """
    retenus = []
    for contrat in contrats:
        limite = calculer_date_limite_preavis(contrat["fin"])
        if 0 <= (limite - reference).days <= horizon_jours:
            retenus.append((limite, contrat["client"]))
    return [client for _, client in sorted(retenus)]
