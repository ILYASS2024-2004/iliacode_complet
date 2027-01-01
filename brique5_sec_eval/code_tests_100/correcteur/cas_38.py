import pytest
from facturation.achats import calculer_point_commande


def test_calculer_point_commande_1():
    assert calculer_point_commande(2.5,7,5) == 23


def test_calculer_point_commande_2():
    assert calculer_point_commande(0,0) == 0


def test_calculer_point_commande_3():
    with pytest.raises(ValueError):
        calculer_point_commande(-1,2)


def test_calculer_point_commande_4():
    with pytest.raises(ValueError):
        calculer_point_commande(1,1,-1)
