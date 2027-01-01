from datetime import date, datetime

import pytest

from tickets import astreintes as a

LUNDI, SUIVANT = date(2026, 12, 7), date(2026, 12, 14)


def test_rotation_revient_au_premier_agent():
    rotation = a.generer_rotation_astreinte(["AGT-1", "AGT-2"], LUNDI, 3)
    assert [c["agent"] for c in rotation] == ["AGT-1", "AGT-2", "AGT-1"]


@pytest.mark.parametrize("agents,debut,semaines", [([], LUNDI, 1), (["A"], LUNDI, 0), (["A"], date(2026, 12, 8), 1)])
def test_rotation_invalide(agents, debut, semaines):
    with pytest.raises(ValueError):
        a.generer_rotation_astreinte(agents, debut, semaines)


def test_agent_de_garde_du_lundi_au_dimanche():
    rotation = a.generer_rotation_astreinte(["AGT-1", "AGT-2"], LUNDI, 2)
    assert a.trouver_agent_astreinte(rotation, date(2026, 12, 13)) == "AGT-1"
    assert a.trouver_agent_astreinte(rotation, SUIVANT) == "AGT-2"
    assert a.trouver_agent_astreinte(rotation, date(2026, 12, 21)) is None


def test_echange_sans_modifier_l_original():
    rotation = a.generer_rotation_astreinte(["AGT-1", "AGT-2"], LUNDI, 2)
    assert [c["agent"] for c in a.echanger_astreinte(rotation, LUNDI, SUIVANT)] == ["AGT-2", "AGT-1"]
    assert rotation[0]["agent"] == "AGT-1"
    with pytest.raises(ValueError):
        a.echanger_astreinte(rotation, LUNDI, date(2027, 1, 4))


def test_repos_de_onze_heures():
    fin = datetime(2026, 12, 8, 2)
    assert a.verifier_repos_minimal(fin, datetime(2026, 12, 8, 13))
    assert not a.verifier_repos_minimal(fin, datetime(2026, 12, 8, 12, 59))


def test_conflit_avec_un_conge_bornes_incluses():
    rotation = a.generer_rotation_astreinte(["AGT-1"], LUNDI, 2)
    assert a.detecter_conflits_conges(rotation, {"AGT-1": (date(2026, 12, 13), date(2026, 12, 13))}) == [LUNDI]
    assert a.detecter_conflits_conges(rotation, {"AGT-2": (LUNDI, SUIVANT)}) == []


def test_langues_non_couvertes():
    assert a.langues_non_couvertes([{"langues": ["fr", "DARIJA"]}]) == ["EN"]
