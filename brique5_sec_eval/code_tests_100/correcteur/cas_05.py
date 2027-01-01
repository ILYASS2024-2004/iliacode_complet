from datetime import date, datetime, timedelta
from facturation.notes_frais import detecter_frais_en_double

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_detecter_frais_en_double_1():
    assert detecter_frais_en_double([dict(date=j(0),montant="2",fournisseur="ABC"),dict(date=j(0),montant=2,fournisseur="abc")]) == [1]


def test_detecter_frais_en_double_2():
    assert detecter_frais_en_double([]) == []


def test_detecter_frais_en_double_3():
    assert detecter_frais_en_double([dict(date=j(i),montant=1,fournisseur="A") for i in range(3)]) == []
