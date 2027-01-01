from decimal import Decimal

import pytest

from facturation.calcul import (
    appliquer_remise,
    calculer_ttc,
    determiner_niveau_relance,
    emettre_avoir,
    generer_ecritures_cgnc,
    generer_facture_detaillee,
    valider_mentions_legales_facture,
    verifier_equilibre_journal,
)


@pytest.mark.parametrize(
    "montant,taux,attendu",
    [
        ("0", "0.20", "0.00"),
        ("1", "0.20", "1.20"),
        ("10", "0.20", "12.00"),
        ("125.50", "0.20", "150.60"),
        ("1000", "0.14", "1140.00"),
        ("99.99", "0.10", "109.99"),
        ("10", "0.07", "10.70"),
        ("10", "0", "10.00"),
        ("10.005", "0.20", "12.01"),
        ("250.25", "0.20", "300.30"),
    ],
)
def test_calcul_ttc_arrondit_avec_decimal(montant, taux, attendu):
    assert calculer_ttc(montant, taux) == Decimal(attendu)


@pytest.mark.parametrize(
    "montant,taux,attendu",
    [
        ("100", "0", "100.00"),
        ("100", "0.10", "90.00"),
        ("100", "0.15", "85.00"),
        ("100", "0.20", "85.00"),
        ("125.50", "0.05", "119.23"),
        ("990", "0.12", "871.20"),
    ],
)
def test_appliquer_remise_respecte_le_plafond(montant, taux, attendu):
    assert appliquer_remise(montant, taux) == Decimal(attendu)


@pytest.mark.parametrize(
    "retard,niveau",
    [(0, "AUCUNE"), (14, "AUCUNE"), (15, "RELANCE_1"), (30, "RELANCE_2"), (60, "SUSPENSION")],
)
def test_niveau_relance_utilise_les_seuils_documentes(retard, niveau):
    assert determiner_niveau_relance(retard) == niveau


def test_ecritures_facture_sont_equilibrees():
    facture = {"total_ht": Decimal("100.00"), "total_tva": Decimal("20.00")}
    assert verifier_equilibre_journal(generer_ecritures_cgnc(facture))


def test_ecritures_detectent_un_journal_desiquilibre():
    lignes = [{"debit": Decimal("10"), "credit": Decimal("0")}]
    assert not verifier_equilibre_journal(lignes)

def test_taux_hors_grille_refuse():
    with pytest.raises(ValueError, match="grille"):
        calculer_ttc("100", "0.33")


def test_plafond_superieur_exige_une_derogation():
    with pytest.raises(ValueError, match="dérogation"):
        appliquer_remise("100", "0.18", plafond="0.18")
    assert appliquer_remise("100", "0.18", plafond="0.18", derogation_direction=True) == Decimal("82.00")


def test_avoir_superieur_au_ttc_refuse():
    with pytest.raises(ValueError, match="TTC"):
        emettre_avoir("FAC-2026-000001", "121", "Erreur de saisie", total_ttc="120")


def test_mentions_if_et_rc_obligatoires():
    assert {"if_fiscal", "rc"} <= set(valider_mentions_legales_facture({}))


def test_ventilation_tva_egale_au_total_de_la_facture():
    ligne = {"libelle": "Service", "quantite": "2.5", "prix_unitaire_ht": "0.05"}
    facture = generer_facture_detaillee(
        [{**ligne, "taux_tva": "0.20"}, {**ligne, "taux_tva": "0.2"}],
        "FAC-2026-000001",
    )
    assert facture["ventilation_tva"] == {"0.20": facture["total_tva"]}
