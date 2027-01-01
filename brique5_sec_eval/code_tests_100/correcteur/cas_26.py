import pytest
from tickets.materiel import affecter_materiel


def test_affecter_materiel_1():
    assert affecter_materiel([{"etiquette":"A"}],"A","B") == [{"etiquette":"A","agent":"B"}]


def test_affecter_materiel_2():
    with pytest.raises(ValueError):
        affecter_materiel([],"A","B")


def test_affecter_materiel_3():
    with pytest.raises(ValueError):
        affecter_materiel([dict(etiquette="A",agent="X")],"A","B")


def test_parc_inchange():
    parc = [{"etiquette": "A"}]
    affecter_materiel(parc, "A", "B")
    assert "agent" not in parc[0]
