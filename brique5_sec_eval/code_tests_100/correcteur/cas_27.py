from datetime import date, datetime, timedelta
from tickets.materiel import lister_materiel_a_renouveler

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_lister_materiel_a_renouveler_1():
    assert lister_materiel_a_renouveler([dict(achat=date(2022,1,1),etiquette="A"),dict(achat=date(2021,1,1),etiquette="Z")],date(2026,1,1)) == ["Z","A"]


def test_lister_materiel_a_renouveler_2():
    assert lister_materiel_a_renouveler([],j(0)) == []
