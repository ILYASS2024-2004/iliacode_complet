import pytest
from datetime import date, datetime, timedelta
from facturation.achats import calculer_echeance_fournisseur

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_calculer_echeance_fournisseur_1():
    assert calculer_echeance_fournisseur(j(0)) == j(60)


def test_calculer_echeance_fournisseur_2():
    assert calculer_echeance_fournisseur(j(1),120) == j(121)


def test_calculer_echeance_fournisseur_3():
    with pytest.raises(ValueError):
        calculer_echeance_fournisseur(j(0),0)


def test_calculer_echeance_fournisseur_4():
    with pytest.raises(ValueError):
        calculer_echeance_fournisseur(j(0),121)
