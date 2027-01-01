from tickets.connaissances import extraire_mots_cles


def test_extraire_mots_cles_1():
    assert extraire_mots_cles("Les délais pour clôturer, délais SLA") == ["delais","cloturer","sla"]


def test_extraire_mots_cles_2():
    assert extraire_mots_cles("a bb") == []


def test_extraire_mots_cles_3():
    assert extraire_mots_cles("ABC abc") == ["abc"]
