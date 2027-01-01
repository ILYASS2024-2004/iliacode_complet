from tickets.incidents import sections_compte_rendu_manquantes


def test_sections_compte_rendu_manquantes_1():
    assert sections_compte_rendu_manquantes({"impact":" ","cause":"x"}) == ["chronologie","impact","actions"]


def test_sections_compte_rendu_manquantes_2():
    assert sections_compte_rendu_manquantes({}) == ["chronologie","cause","impact","actions"]


def test_sections_compte_rendu_manquantes_3():
    assert sections_compte_rendu_manquantes(dict.fromkeys(["chronologie","cause","impact","actions"],"OK")) == []
