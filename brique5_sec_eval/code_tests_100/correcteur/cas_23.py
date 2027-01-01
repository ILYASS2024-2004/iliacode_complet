from tickets.materiel import valider_etiquette_materiel


def test_valider_etiquette_materiel_1():
    assert valider_etiquette_materiel("PC-FES-0042") is True


def test_valider_etiquette_materiel_2():
    assert valider_etiquette_materiel("pc-FES-0042") is False


def test_valider_etiquette_materiel_3():
    assert valider_etiquette_materiel(None) is False


def test_valider_etiquette_materiel_4():
    assert valider_etiquette_materiel("PC-FES-042") is False
