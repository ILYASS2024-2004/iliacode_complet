from tickets.connaissances import sujets_sans_article


def test_sujets_sans_article_1():
    assert sujets_sans_article(["vpn"]*3+["pdf"]*4+["a"],["pdf"]) == ["vpn"]


def test_sujets_sans_article_2():
    assert sujets_sans_article([],[]) == []


def test_sujets_sans_article_3():
    assert sujets_sans_article(["b","a"],[],1) == ["a","b"]
