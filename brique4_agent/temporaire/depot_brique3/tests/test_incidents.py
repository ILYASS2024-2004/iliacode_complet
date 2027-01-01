from datetime import datetime, timedelta

import pytest

from tickets import incidents as i

MIDI = datetime(2026, 12, 7, 12)


@pytest.mark.parametrize(
    "impact,urgence,priorite",
    [("fort", "fort", "P1"), ("fort", "moyen", "P2"), ("moyen", "moyen", "P3"), ("faible", "moyen", "P4")],
)
def test_matrice_de_priorite(impact, urgence, priorite):
    assert i.calculer_priorite_incident(impact, urgence) == priorite


def test_priorite_inconnue_refusee():
    with pytest.raises(ValueError):
        i.calculer_priorite_incident("enorme", "fort")


def test_incident_majeur_sur_fenetre_glissante():
    groupe = [MIDI + timedelta(minutes=7 * n) for n in range(5)]
    assert i.detecter_incident_majeur(groupe)
    assert not i.detecter_incident_majeur(groupe[:4])
    assert not i.detecter_incident_majeur([MIDI + timedelta(minutes=8 * n) for n in range(5)])


def test_coupures_chevauchees_comptees_une_fois():
    def heure(minutes):
        return MIDI + timedelta(minutes=minutes)

    assert i.calculer_minutes_indisponibles([(heure(0), heure(60)), (heure(10), heure(20)), (heure(50), heure(90))]) == 90
    assert i.calculer_minutes_indisponibles([]) == 0
    with pytest.raises(ValueError):
        i.calculer_minutes_indisponibles([(heure(5), heure(0))])


def test_disponibilite():
    assert i.calculer_disponibilite(0) == 100.0
    assert i.calculer_disponibilite(432) == 99.0
    with pytest.raises(ValueError):
        i.calculer_disponibilite(-1)


def test_communication_et_compte_rendu():
    assert i.prochaine_communication("P1", MIDI) == datetime(2026, 12, 7, 12, 30)
    assert i.prochaine_communication("P3", MIDI) is None
    assert i.sections_compte_rendu_manquantes({"cause": "Câble", "impact": " "}) == ["chronologie", "impact", "actions"]
