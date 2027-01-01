import pytest
from facturation.notes_frais import calculer_remboursement_repas


def test_calculer_remboursement_repas_1():
    assert calculer_remboursement_repas(180) == 150


def test_calculer_remboursement_repas_2():
    assert calculer_remboursement_repas(350,2) == 300


def test_calculer_remboursement_repas_3():
    assert calculer_remboursement_repas(80,2) == 80


def test_calculer_remboursement_repas_4():
    with pytest.raises(ValueError):
        calculer_remboursement_repas(120,0)
