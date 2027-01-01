from datetime import date, datetime, timedelta
from tickets.satisfaction import enquete_a_envoyer

def h(n):
    return datetime(2026, 1, 5, 8) + timedelta(minutes=n)


def test_enquete_a_envoyer_1():
    assert enquete_a_envoyer({"statut":"cloture"},h(0),h(43200)) is True


def test_enquete_a_envoyer_2():
    assert enquete_a_envoyer({"statut":"cloture"},None,h(0)) is True


def test_enquete_a_envoyer_3():
    assert enquete_a_envoyer({},None,h(0)) is False


def test_enquete_a_envoyer_4():
    assert enquete_a_envoyer({"statut":"cloture"},h(0),h(1)) is False
