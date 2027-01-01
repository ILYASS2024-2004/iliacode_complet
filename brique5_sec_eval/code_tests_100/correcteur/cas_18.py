import pytest
from tickets.satisfaction import calculer_csat


def test_calculer_csat_1():
    assert calculer_csat([4,5,1]) == 66.67


def test_calculer_csat_2():
    assert calculer_csat([]) == 0.0


def test_calculer_csat_3():
    with pytest.raises(ValueError):
        calculer_csat([0])


def test_calculer_csat_4():
    with pytest.raises(ValueError):
        calculer_csat([True])
