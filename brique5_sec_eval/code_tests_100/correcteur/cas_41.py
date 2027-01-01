import pytest
from datetime import date, datetime, timedelta
from tickets.astreintes import echanger_astreinte

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_echanger_astreinte_1():
    assert echanger_astreinte([dict(semaine=j(0),agent="A"),dict(semaine=j(7),agent="B")],j(0),j(7)) == [dict(semaine=j(0),agent="B"),dict(semaine=j(7),agent="A")]


def test_echanger_astreinte_2():
    with pytest.raises(ValueError):
        echanger_astreinte([],j(0),j(7))


def test_rotation_inchangee():
    rotation = [dict(semaine=j(0),agent="A"), dict(semaine=j(7),agent="B")]
    echanger_astreinte(rotation, j(0), j(7))
    assert rotation[0]["agent"] == "A"
