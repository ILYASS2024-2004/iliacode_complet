import pytest
from datetime import date, datetime, timedelta
from tickets.materiel import calculer_age_mois

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_calculer_age_mois_1():
    assert calculer_age_mois(j(0),j(0)) == 0


def test_calculer_age_mois_2():
    assert calculer_age_mois(date(2025,12,20),date(2026,1,19)) == 0


def test_calculer_age_mois_3():
    assert calculer_age_mois(date(2025,12,20),date(2026,1,20)) == 1


def test_calculer_age_mois_4():
    with pytest.raises(ValueError):
        calculer_age_mois(j(1),j(0))
