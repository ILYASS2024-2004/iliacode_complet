import pytest
from tickets.incidents import calculer_disponibilite


def test_calculer_disponibilite_1():
    assert calculer_disponibilite(432) == 99.0


def test_calculer_disponibilite_2():
    assert calculer_disponibilite(0,1) == 100


def test_calculer_disponibilite_3():
    assert calculer_disponibilite(1,1) == 99.931


def test_calculer_disponibilite_4():
    with pytest.raises(ValueError):
        calculer_disponibilite(-1)


def test_calculer_disponibilite_5():
    with pytest.raises(ValueError):
        calculer_disponibilite(1441,1)


def test_calculer_disponibilite_6():
    with pytest.raises(ValueError):
        calculer_disponibilite(0,0)
