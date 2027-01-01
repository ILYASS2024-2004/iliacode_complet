import pytest
from facturation.contrats import calculer_indemnite_resiliation


def test_calculer_indemnite_resiliation_1():
    assert calculer_indemnite_resiliation(1000,4) == 2000


def test_calculer_indemnite_resiliation_2():
    assert calculer_indemnite_resiliation(1000,20) == 6000


def test_calculer_indemnite_resiliation_3():
    assert calculer_indemnite_resiliation(500,0) == 0


def test_calculer_indemnite_resiliation_4():
    with pytest.raises(ValueError):
        calculer_indemnite_resiliation(20,-1)
