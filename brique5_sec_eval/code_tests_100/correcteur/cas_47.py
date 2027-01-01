import pytest
from decimal import Decimal as D
from facturation.immobilisations import generer_plan_amortissement


def test_generer_plan_amortissement_1():
    assert generer_plan_amortissement(10000,3) == [D("6666.67"),D("3333.34"),0]


def test_generer_plan_amortissement_2():
    assert generer_plan_amortissement(120,1) == [0]


def test_generer_plan_amortissement_3():
    with pytest.raises(ValueError):
        generer_plan_amortissement(10,0)
