from datetime import date
from decimal import Decimal

import pytest

from facturation import achats as a

COMMANDE = {"quantite": 10, "prix_unitaire": "100"}


def test_bon_de_commande():
    bon = {"reference": "BC-1", "fournisseur": "F1", "demandeur": "AGT-1", **COMMANDE}
    assert a.valider_bon_commande(bon) == []
    assert a.valider_bon_commande({**bon, "fournisseur": "", "quantite": 0}) == ["fournisseur", "quantite"]
    assert a.valider_bon_commande({}) == ["reference", "fournisseur", "demandeur", "quantite", "prix_unitaire"]


@pytest.mark.parametrize(
    "recu,quantite,prix,ecarts",
    [
        (10, 10, "102", []),
        (8, 10, "100", ["QUANTITE_FACTUREE_NON_RECUE"]),
        (12, 10, "100", ["LIVRAISON_EXCEDENTAIRE"]),
        (10, 10, "102.01", ["PRIX_SUPERIEUR_A_LA_COMMANDE"]),
    ],
)
def test_controle_trois_voies(recu, quantite, prix, ecarts):
    assert a.controler_trois_voies(COMMANDE, recu, {"quantite": quantite, "prix_unitaire": prix}) == ecarts


def test_echeance_fournisseur():
    assert a.calculer_echeance_fournisseur(date(2026, 12, 1)) == date(2027, 1, 30)
    with pytest.raises(ValueError):
        a.calculer_echeance_fournisseur(date(2026, 12, 1), 121)


def test_offre_au_cout_complet_puis_au_delai():
    offres = [
        {"fournisseur": "F1", "prix": 900, "transport": 200, "delai_jours": 2},
        {"fournisseur": "F2", "prix": 1000, "delai_jours": 9},
        {"fournisseur": "F3", "prix": 1000, "delai_jours": 5},
    ]
    assert a.choisir_meilleure_offre(offres) == "F3"
    with pytest.raises(ValueError):
        a.choisir_meilleure_offre(offres[:1])


def test_cout_moyen_pondere():
    entrees = [{"quantite": 10, "prix_unitaire": 20}, {"quantite": 30, "prix_unitaire": 24}]
    assert a.calculer_cout_moyen_stock(entrees) == Decimal("23.00")
    assert a.calculer_cout_moyen_stock([]) == Decimal("0.00")


def test_point_de_commande_arrondi_au_superieur():
    assert a.calculer_point_commande(2.5, 7, 5) == 23
