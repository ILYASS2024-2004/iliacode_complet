import pytest
from facturation.achats import calculer_cout_moyen_stock


def test_calculer_cout_moyen_stock_1():
    assert calculer_cout_moyen_stock([dict(quantite=10,prix_unitaire=20),dict(quantite=30,prix_unitaire=24)]) == 23


def test_calculer_cout_moyen_stock_2():
    assert calculer_cout_moyen_stock([]) == 0


def test_calculer_cout_moyen_stock_3():
    with pytest.raises(ValueError):
        calculer_cout_moyen_stock([dict(quantite=0,prix_unitaire=1)])
