from datetime import date, datetime, timedelta
from tickets.materiel import est_sous_garantie


def test_est_sous_garantie_1():
    assert est_sous_garantie(date(2025,1,1),12,date(2026,1,1)) is False


def test_est_sous_garantie_2():
    assert est_sous_garantie(date(2025,1,1),12,date(2025,12,31)) is True
