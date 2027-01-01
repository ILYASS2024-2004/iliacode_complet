import pytest
from decimal import Decimal as D
from facturation.notes_frais import calculer_frais_kilometriques


def test_calculer_frais_kilometriques_1():
    assert calculer_frais_kilometriques(60) == D("150")


def test_calculer_frais_kilometriques_2():
    assert calculer_frais_kilometriques(3,True) == D("15")


def test_calculer_frais_kilometriques_3():
    assert calculer_frais_kilometriques(0) == 0


def test_calculer_frais_kilometriques_4():
    with pytest.raises(ValueError):
        calculer_frais_kilometriques(-1)
