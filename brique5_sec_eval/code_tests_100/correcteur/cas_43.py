from datetime import date, datetime, timedelta
from tickets.astreintes import detecter_conflits_conges

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_detecter_conflits_conges_1():
    assert detecter_conflits_conges([dict(semaine=j(0),agent="A")],{"A":(j(6),j(7))}) == [j(0)]


def test_detecter_conflits_conges_2():
    assert detecter_conflits_conges([dict(semaine=j(0),agent="A")],{"A":(j(7),j(8))}) == []


def test_detecter_conflits_conges_3():
    assert detecter_conflits_conges([],{}) == []
