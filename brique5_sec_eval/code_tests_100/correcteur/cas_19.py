import pytest
from tickets.satisfaction import calculer_nps


def test_calculer_nps_1():
    assert calculer_nps([9,10,6,8]) == 25


def test_calculer_nps_2():
    assert calculer_nps([0]) == -100


def test_calculer_nps_3():
    assert calculer_nps([]) == 0


def test_calculer_nps_4():
    with pytest.raises(ValueError):
        calculer_nps([11])


def test_calculer_nps_5():
    with pytest.raises(ValueError):
        calculer_nps([True])
