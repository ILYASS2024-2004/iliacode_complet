from tickets.validation import valider_reference_facture


def test_valider_reference_facture_1():
    assert valider_reference_facture(" fac-2026-000012 ") is True


def test_valider_reference_facture_2():
    assert valider_reference_facture("FAC-202-000012") is False


def test_valider_reference_facture_3():
    assert valider_reference_facture("FAC-2024-42") is False


def test_valider_reference_facture_4():
    assert valider_reference_facture(42) is False
