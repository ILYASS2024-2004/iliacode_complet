from facturation.notes_frais import justificatif_obligatoire


def test_justificatif_obligatoire_1():
    assert justificatif_obligatoire(49.99) is False


def test_justificatif_obligatoire_2():
    assert justificatif_obligatoire("50") is True


def test_justificatif_obligatoire_3():
    assert justificatif_obligatoire(72) is True
