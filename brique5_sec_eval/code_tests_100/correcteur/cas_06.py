import pytest
from tickets.incidents import calculer_priorite_incident


def test_calculer_priorite_incident_1():
    assert calculer_priorite_incident("fort","fort") == "P1"


def test_calculer_priorite_incident_2():
    assert calculer_priorite_incident("moyen","fort") == "P2"


def test_calculer_priorite_incident_3():
    assert calculer_priorite_incident("moyen","moyen") == "P3"


def test_calculer_priorite_incident_4():
    assert calculer_priorite_incident("faible","moyen") == "P4"


def test_calculer_priorite_incident_5():
    with pytest.raises(ValueError):
        calculer_priorite_incident("?", "fort")
