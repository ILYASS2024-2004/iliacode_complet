import pytest
from tickets.connaissances import calculer_utilite_article


def test_calculer_utilite_article_1():
    assert calculer_utilite_article(4,1) == 80.0


def test_calculer_utilite_article_2():
    assert calculer_utilite_article(4,0) is None


def test_calculer_utilite_article_3():
    assert calculer_utilite_article(1,5) == 16.7


def test_calculer_utilite_article_4():
    with pytest.raises(ValueError):
        calculer_utilite_article(-1,2)
