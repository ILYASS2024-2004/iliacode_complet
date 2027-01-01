from datetime import date

import pytest

from tickets import materiel as m


@pytest.mark.parametrize("etiquette,attendu", [("PC-FES-0042", True), ("pc-fes-0042", False), ("SRV-FES-0001", False), (42, False)])
def test_etiquette(etiquette, attendu):
    assert m.valider_etiquette_materiel(etiquette) is attendu


def test_age_en_mois_complets():
    assert m.calculer_age_mois(date(2024, 5, 20), date(2026, 5, 19)) == 23
    assert m.calculer_age_mois(date(2024, 5, 20), date(2026, 5, 20)) == 24
    with pytest.raises(ValueError):
        m.calculer_age_mois(date(2026, 5, 20), date(2026, 5, 19))


def test_garantie_terminee_a_la_date_anniversaire():
    assert m.est_sous_garantie(date(2024, 5, 20), 24, date(2026, 5, 19))
    assert not m.est_sous_garantie(date(2024, 5, 20), 24, date(2026, 5, 20))


def test_affectation_sans_modifier_le_parc():
    parc = [{"etiquette": "PC-FES-0001"}]
    affecte = m.affecter_materiel(parc, "PC-FES-0001", "AGT-1")
    assert affecte[0]["agent"] == "AGT-1" and "agent" not in parc[0]
    with pytest.raises(ValueError, match="déjà"):
        m.affecter_materiel(affecte, "PC-FES-0001", "AGT-2")
    with pytest.raises(ValueError, match="inconnue"):
        m.affecter_materiel(parc, "PC-FES-0009", "AGT-2")


def test_renouvellement_a_quarante_huit_mois():
    parc = [{"etiquette": "B", "achat": date(2022, 12, 1)}, {"etiquette": "A", "achat": date(2021, 1, 1)},
            {"etiquette": "C", "achat": date(2023, 1, 1)}]
    assert m.lister_materiel_a_renouveler(parc, date(2026, 12, 1)) == ["A", "B"]
