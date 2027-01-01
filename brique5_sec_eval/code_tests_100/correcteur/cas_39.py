import pytest
from datetime import date, datetime, timedelta
from tickets.astreintes import generer_rotation_astreinte

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_generer_rotation_astreinte_1():
    assert generer_rotation_astreinte(["A","B"],j(0),3) == [dict(semaine=j(0),agent="A"),dict(semaine=j(7),agent="B"),dict(semaine=j(14),agent="A")]


def test_generer_rotation_astreinte_2():
    with pytest.raises(ValueError):
        generer_rotation_astreinte([],j(0),1)


def test_generer_rotation_astreinte_3():
    with pytest.raises(ValueError):
        generer_rotation_astreinte(["A"],j(1),1)


def test_generer_rotation_astreinte_4():
    with pytest.raises(ValueError):
        generer_rotation_astreinte(["A"],j(0),0)
