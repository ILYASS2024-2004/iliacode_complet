import pytest
from datetime import date, datetime, timedelta
from tickets.incidents import calculer_minutes_indisponibles

def h(n):
    return datetime(2026, 1, 5, 8) + timedelta(minutes=n)


def test_calculer_minutes_indisponibles_1():
    assert calculer_minutes_indisponibles([(h(30),h(80)),(h(0),h(60))]) == 80


def test_calculer_minutes_indisponibles_2():
    assert calculer_minutes_indisponibles([]) == 0


def test_calculer_minutes_indisponibles_3():
    assert calculer_minutes_indisponibles([(h(0),h(5)),(h(8),h(9))]) == 6


def test_calculer_minutes_indisponibles_4():
    with pytest.raises(ValueError):
        calculer_minutes_indisponibles([(h(7),h(4))])
