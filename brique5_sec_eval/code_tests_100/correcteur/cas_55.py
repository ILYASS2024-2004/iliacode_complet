from datetime import date, datetime, timedelta
from facturation.contrats import lister_contrats_a_renegocier

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_lister_contrats_a_renegocier_1():
    assert lister_contrats_a_renegocier([dict(fin=j(90),client="B"),dict(fin=j(60),client="A"),dict(fin=j(91),client="C")],j(0)) == ["A","B"]


def test_lister_contrats_a_renegocier_2():
    assert lister_contrats_a_renegocier([],j(0)) == []
