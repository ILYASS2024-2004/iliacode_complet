import pytest
from decimal import Decimal as D
from facturation.budget import repartir_budget_annuel


def test_repartir_budget_annuel_1():
    assert repartir_budget_annuel(100) == [D("8.33")]*11+[D("8.37")]


def test_repartir_budget_annuel_2():
    assert repartir_budget_annuel(120) == [D("10")]*12


def test_repartir_budget_annuel_3():
    assert repartir_budget_annuel(0) == [0]*12


def test_repartir_budget_annuel_4():
    with pytest.raises(ValueError):
        repartir_budget_annuel(-1)
