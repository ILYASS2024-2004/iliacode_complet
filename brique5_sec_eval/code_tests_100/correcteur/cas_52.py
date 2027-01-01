from datetime import date, datetime, timedelta
from facturation.contrats import est_reconduit_tacitement

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_est_reconduit_tacitement_1():
    assert est_reconduit_tacitement(j(60),j(0)) is False


def test_est_reconduit_tacitement_2():
    assert est_reconduit_tacitement(j(60),j(1)) is True


def test_est_reconduit_tacitement_3():
    assert est_reconduit_tacitement(j(60),None) is True
