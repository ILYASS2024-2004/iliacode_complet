import pytest
from datetime import date, datetime, timedelta
from facturation.contrats import calculer_date_fin_contrat

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_calculer_date_fin_contrat_1():
    assert calculer_date_fin_contrat(date(2024,1,31),1) == date(2024,2,29)


def test_calculer_date_fin_contrat_2():
    assert calculer_date_fin_contrat(date(2026,1,1),12) == date(2026,12,31)


def test_calculer_date_fin_contrat_3():
    with pytest.raises(ValueError):
        calculer_date_fin_contrat(j(0),0)
