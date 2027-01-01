from datetime import date, datetime, timedelta
from facturation.notes_frais import depot_dans_les_delais

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_depot_dans_les_delais_1():
    assert depot_dans_les_delais(j(0),j(45)) is True


def test_depot_dans_les_delais_2():
    assert depot_dans_les_delais(j(0),j(46)) is False


def test_depot_dans_les_delais_3():
    assert depot_dans_les_delais(j(1),j(0)) is False


def test_depot_dans_les_delais_4():
    assert depot_dans_les_delais(j(2),j(2)) is True
