from datetime import date, datetime, timedelta
from tickets.connaissances import article_a_revoir

def j(n):
    return date(2026, 1, 5) + timedelta(days=n)


def test_article_a_revoir_1():
    assert article_a_revoir(j(0),j(180)) is False


def test_article_a_revoir_2():
    assert article_a_revoir(j(0),j(181)) is True


def test_article_a_revoir_3():
    assert article_a_revoir(j(0),j(0)) is False
