import pytest
from facturation.budget import transferer_budget


def test_transferer_budget_1():
    assert transferer_budget({"a":5,"b":1},"a","b",5) == {"a":0,"b":6}


def test_transferer_budget_2():
    with pytest.raises(ValueError):
        transferer_budget({"a":2,"b":0},"a","b",3)


def test_transferer_budget_3():
    with pytest.raises(ValueError):
        transferer_budget({"a":2},"a","a",1)


def test_transferer_budget_4():
    with pytest.raises(ValueError):
        transferer_budget({"a":2,"b":0},"a","b",0)


def test_soldes_inchanges():
    soldes = {"a": 9, "b": 0}
    transferer_budget(soldes, "a", "b", 2)
    assert soldes == {"a": 9, "b": 0}
