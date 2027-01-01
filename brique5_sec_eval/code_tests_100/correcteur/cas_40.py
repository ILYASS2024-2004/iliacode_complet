from datetime import date, datetime, timedelta
from tickets.astreintes import trouver_agent_astreinte

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_trouver_agent_astreinte_1():
    assert trouver_agent_astreinte([dict(semaine=j(0),agent="A")],j(7)) is None


def test_trouver_agent_astreinte_2():
    assert trouver_agent_astreinte([dict(semaine=j(0),agent="A")],j(6)) == "A"


def test_trouver_agent_astreinte_3():
    assert trouver_agent_astreinte([],j(0)) is None
