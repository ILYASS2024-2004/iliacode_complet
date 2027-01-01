import pytest
from datetime import date, datetime, timedelta
from tickets.astreintes import verifier_repos_minimal

def h(n):
    return datetime(2026, 1, 5, 8) + timedelta(minutes=n)


def test_verifier_repos_minimal_1():
    assert verifier_repos_minimal(h(0),h(660)) is True


def test_verifier_repos_minimal_2():
    assert verifier_repos_minimal(h(0),h(659)) is False


def test_verifier_repos_minimal_3():
    with pytest.raises(ValueError):
        verifier_repos_minimal(h(1),h(0))
