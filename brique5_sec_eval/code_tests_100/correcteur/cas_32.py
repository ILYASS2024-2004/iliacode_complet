from tickets.connaissances import rechercher_articles


def test_rechercher_articles_1():
    assert rechercher_articles("vpn test",{"A":"vpn","B":"vpn test","C":"pdf"}) == ["B","A"]


def test_rechercher_articles_2():
    assert rechercher_articles("abc",{"B":"abc","A":"abc"},1) == ["A"]


def test_rechercher_articles_3():
    assert rechercher_articles("vpn",{}) == []
