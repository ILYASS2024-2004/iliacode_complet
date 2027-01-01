from facturation.immobilisations import calculer_resultat_cession


def test_calculer_resultat_cession_1():
    assert calculer_resultat_cession(700,800) == dict(nature="MOINS_VALUE",montant=100)


def test_calculer_resultat_cession_2():
    assert calculer_resultat_cession(800,800) == dict(nature="NEUTRE",montant=0)


def test_calculer_resultat_cession_3():
    assert calculer_resultat_cession(900,800) == dict(nature="PLUS_VALUE",montant=100)
