import pytest
from facturation.immobilisations import calculer_amortissement_prorata


def test_calculer_amortissement_prorata_1():
    assert calculer_amortissement_prorata(2400,5) == 1000


def test_calculer_amortissement_prorata_2():
    assert calculer_amortissement_prorata(5,0) == 0


def test_calculer_amortissement_prorata_3():
    assert calculer_amortissement_prorata(24,12) == 24


def test_calculer_amortissement_prorata_4():
    with pytest.raises(ValueError):
        calculer_amortissement_prorata(24,13)
