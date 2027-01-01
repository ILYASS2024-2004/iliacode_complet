from datetime import datetime

import pytest

from tickets import satisfaction as s


@pytest.mark.parametrize("note,attendu", [(1, True), (5, True), (0, False), (6, False), (True, False), (4.0, False)])
def test_note_csat(note, attendu):
    assert s.valider_note_csat(note) is attendu


def test_csat_compte_les_notes_quatre_et_cinq():
    assert s.calculer_csat([5, 4, 3, 1]) == 50.0
    assert s.calculer_csat([]) == 0.0
    with pytest.raises(ValueError, match="CSAT"):
        s.calculer_csat([5, 7])


def test_nps_ignore_les_neutres():
    assert s.calculer_nps([10, 9, 8, 7, 6]) == 20.0
    assert s.calculer_nps([0]) == -100.0
    with pytest.raises(ValueError, match="NPS"):
        s.calculer_nps([11])


def test_client_insatisfait_sur_les_dernieres_notes():
    assert s.detecter_client_insatisfait([5, 2, 1])
    assert not s.detecter_client_insatisfait([1, 1, 3])
    assert not s.detecter_client_insatisfait([1])


def test_enquete_limitee_a_une_tous_les_trente_jours():
    clos, maintenant = {"statut": "cloture"}, datetime(2026, 12, 31)
    assert s.enquete_a_envoyer(clos, None, maintenant)
    assert s.enquete_a_envoyer(clos, datetime(2026, 12, 1), maintenant)
    assert not s.enquete_a_envoyer(clos, datetime(2026, 12, 2), maintenant)
    assert not s.enquete_a_envoyer({"statut": "resolu"}, None, maintenant)


def test_satisfaction_par_filiale():
    reponses = [{"filiale": "RABAT", "note": 5}, {"filiale": "fes", "note": 2}, {"filiale": "FES", "note": 4}]
    assert s.resumer_satisfaction_par_filiale(reponses) == {"FES": 50.0, "RABAT": 100.0}
