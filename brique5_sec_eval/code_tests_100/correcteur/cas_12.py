import pytest
from facturation.budget import evaluer_consommation_budget


def test_evaluer_consommation_budget_1():
    assert evaluer_consommation_budget(100,90) == "ALERTE"


def test_evaluer_consommation_budget_2():
    assert evaluer_consommation_budget(100,100) == "ALERTE"


def test_evaluer_consommation_budget_3():
    assert evaluer_consommation_budget(100,101) == "DEPASSE"


def test_evaluer_consommation_budget_4():
    assert evaluer_consommation_budget("100","89.99") == "OK"


def test_evaluer_consommation_budget_5():
    with pytest.raises(ValueError):
        evaluer_consommation_budget(0,1)


def test_evaluer_consommation_budget_6():
    with pytest.raises(ValueError):
        evaluer_consommation_budget(20,-1)
