from datetime import date, datetime, timedelta
from tickets.incidents import prochaine_communication

def h(n):
    return datetime(2026, 1, 5, 8) + timedelta(minutes=n)


def test_prochaine_communication_1():
    assert prochaine_communication("P1",h(0)) == h(30)


def test_prochaine_communication_2():
    assert prochaine_communication("P2",h(10)) == h(130)


def test_prochaine_communication_3():
    assert prochaine_communication("P3",h(0)) is None
