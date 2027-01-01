from tickets.satisfaction import valider_note_csat


def test_valider_note_csat_1():
    assert valider_note_csat(5) is True


def test_valider_note_csat_2():
    assert valider_note_csat(1) is True


def test_valider_note_csat_3():
    assert valider_note_csat(True) is False


def test_valider_note_csat_4():
    assert valider_note_csat(4.0) is False


def test_valider_note_csat_5():
    assert valider_note_csat(6) is False


def test_valider_note_csat_6():
    assert valider_note_csat(0) is False
