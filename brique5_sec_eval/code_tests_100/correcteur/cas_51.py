import pytest
from datetime import date, datetime, timedelta
from facturation.contrats import calculer_date_limite_preavis

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_calculer_date_limite_preavis_1():
    assert calculer_date_limite_preavis(j(60)) == j(0)


def test_calculer_date_limite_preavis_2():
    assert calculer_date_limite_preavis(j(20),0) == j(20)


def test_calculer_date_limite_preavis_3():
    with pytest.raises(ValueError):
        calculer_date_limite_preavis(j(0),-1)
