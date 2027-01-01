import pytest
from datetime import date, datetime, timedelta
from tickets.incidents import detecter_incident_majeur

def h(n):
    return datetime(2026, 1, 5, 8) + timedelta(minutes=n)


def test_detecter_incident_majeur_1():
    assert detecter_incident_majeur([h(30),h(0),h(10)],3,30) is True


def test_detecter_incident_majeur_2():
    assert detecter_incident_majeur([h(0),h(31)],2,30) is False


def test_detecter_incident_majeur_3():
    assert detecter_incident_majeur([],1) is False


def test_detecter_incident_majeur_4():
    with pytest.raises(ValueError):
        detecter_incident_majeur([],0)
