from decimal import Decimal

import pytest

from facturation import immobilisations as m


@pytest.mark.parametrize("prix,duree,attendu", [("5000", 3, True), ("4999.99", 3, False), ("9000", 1, False)])
def test_seuil_d_immobilisation(prix, duree, attendu):
    assert m.est_immobilisable(prix, duree) is attendu


def test_annuite_apres_valeur_residuelle():
    assert m.calculer_annuite_lineaire("12000", 5, "2000") == Decimal("2000.00")
    with pytest.raises(ValueError):
        m.calculer_annuite_lineaire("1000", 5, "2000")


def test_plan_termine_a_zero():
    assert m.generer_plan_amortissement("10000", 3) == [Decimal("6666.67"), Decimal("3333.34"), Decimal("0.00")]


def test_prorata_de_la_premiere_annee():
    assert m.calculer_amortissement_prorata("2400", 5) == Decimal("1000.00")
    with pytest.raises(ValueError):
        m.calculer_amortissement_prorata("2400", 13)


@pytest.mark.parametrize("prix,nature,montant", [("900", "PLUS_VALUE", "100.00"), ("700", "MOINS_VALUE", "100.00"), ("800", "NEUTRE", "0.00")])
def test_resultat_de_cession(prix, nature, montant):
    assert m.calculer_resultat_cession(prix, "800") == {"nature": nature, "montant": Decimal(montant)}
