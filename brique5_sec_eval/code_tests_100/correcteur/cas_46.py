import pytest
from decimal import Decimal as D
from facturation.immobilisations import calculer_annuite_lineaire


def test_calculer_annuite_lineaire_1():
    assert calculer_annuite_lineaire(12000,5,2000) == 2000


def test_calculer_annuite_lineaire_2():
    assert calculer_annuite_lineaire(100,3) == D("33.33")


def test_calculer_annuite_lineaire_3():
    with pytest.raises(ValueError):
        calculer_annuite_lineaire(100,0)


def test_calculer_annuite_lineaire_4():
    with pytest.raises(ValueError):
        calculer_annuite_lineaire(50,2,60)
