from tickets.validation import valider_code_langue


def test_valider_code_langue_1():
    assert valider_code_langue(" darija ") is True


def test_valider_code_langue_2():
    assert valider_code_langue("ES") is False


def test_valider_code_langue_3():
    assert valider_code_langue(2) is False
