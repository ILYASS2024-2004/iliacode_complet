"""Achats fournisseurs : commandes, réceptions, offres et stock (règles fictives)."""

from __future__ import annotations

import math
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable, Mapping

from facturation.calcul import arrondir_monnaie, decimaliser


TOLERANCE_PRIX = Decimal("0.02")
DELAI_FOURNISSEUR_MAX_JOURS = 120


def valider_bon_commande(bon: Mapping[str, Any]) -> list[str]:
    """Retourne les champs manquants ou invalides d'un bon de commande.

    EN: Validate a purchase order.
    Darija: wach bon de commande kamel (واش طلب الشراء كامل).
    """
    erreurs = [champ for champ in ("reference", "fournisseur", "demandeur") if not bon.get(champ)]
    for champ in ("quantite", "prix_unitaire"):
        try:
            if decimaliser(bon.get(champ)) <= 0:
                erreurs.append(champ)
        except (TypeError, ValueError):
            erreurs.append(champ)
    return erreurs


def controler_trois_voies(
    commande: Mapping[str, Any],
    quantite_recue: Any,
    facture: Mapping[str, Any],
) -> list[str]:
    """Compare commande, réception et facture ; 2 % d'écart de prix toléré.

    EN: Three-way match between order, delivery and supplier invoice.
    Darija: nqarno commande m3a li wsel w facture (مقارنة الطلب والتسليم والفاتورة).
    """
    ecarts = []
    if decimaliser(facture["quantite"]) > decimaliser(quantite_recue):
        ecarts.append("QUANTITE_FACTUREE_NON_RECUE")
    if decimaliser(quantite_recue) > decimaliser(commande["quantite"]):
        ecarts.append("LIVRAISON_EXCEDENTAIRE")
    plafond = decimaliser(commande["prix_unitaire"]) * (1 + TOLERANCE_PRIX)
    if decimaliser(facture["prix_unitaire"]) > plafond:
        ecarts.append("PRIX_SUPERIEUR_A_LA_COMMANDE")
    return ecarts


def calculer_echeance_fournisseur(date_facture: date, delai_jours: int = 60) -> date:
    """Retourne la date de règlement ; délai de 1 à 120 jours.

    EN: Compute the supplier payment due date.
    Darija: imta khassna nkhelso l-fournisseur (إمتى نخلصو المورد).
    """
    if not 1 <= delai_jours <= DELAI_FOURNISSEUR_MAX_JOURS:
        raise ValueError("délai fournisseur hors limites")
    return date_facture + timedelta(days=delai_jours)


def choisir_meilleure_offre(offres: Iterable[Mapping[str, Any]]) -> str:
    """Choisit le coût complet le plus bas, puis la livraison la plus rapide.

    EN: Pick the best supplier quote, shipping included.
    Darija: chmen fournisseur rkhes m3a transport (أحسن عرض ديال المورد).
    """
    candidates = list(offres)
    if len(candidates) < 2:
        raise ValueError("deux offres au minimum")
    return min(
        candidates,
        key=lambda offre: (
            decimaliser(offre["prix"]) + decimaliser(offre.get("transport", 0)),
            offre["delai_jours"],
        ),
    )["fournisseur"]


def calculer_cout_moyen_stock(entrees: Iterable[Mapping[str, Any]]) -> Decimal:
    """Calcule le coût unitaire moyen pondéré (CUMP) des entrées en stock.

    EN: Compute the weighted average cost of inventory.
    Darija: taman l-moyen dyal sel3a f stock (متوسط ثمن السلعة).
    """
    quantite, valeur = Decimal("0"), Decimal("0")
    for entree in entrees:
        recu, prix = decimaliser(entree["quantite"]), decimaliser(entree["prix_unitaire"])
        if recu <= 0 or prix < 0:
            raise ValueError("entrée de stock invalide")
        quantite += recu
        valeur += recu * prix
    return arrondir_monnaie(valeur / quantite) if quantite else Decimal("0.00")


def calculer_point_commande(
    consommation_jour: float,
    delai_jours: int,
    stock_securite: int = 0,
) -> int:
    """Retourne le niveau de stock qui déclenche une nouvelle commande.

    EN: Compute the reorder point for stock.
    Darija: imta n3awdo ncommandiw sel3a (إمتى نعاودو نطلبو السلعة).
    """
    if consommation_jour < 0 or delai_jours < 0 or stock_securite < 0:
        raise ValueError("paramètre de stock négatif")
    return math.ceil(consommation_jour * delai_jours) + stock_securite
