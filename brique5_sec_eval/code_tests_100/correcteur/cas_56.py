from tickets.validation import valider_numero_client


def test_valider_numero_client_1():
    assert valider_numero_client(" cli-001234 ") is True


def test_valider_numero_client_2():
    assert valider_numero_client("CLI-12345") is False


def test_valider_numero_client_3():
    assert valider_numero_client(None) is False
