from datetime import date
from decimal import Decimal

import pytest

from facturation import contrats as c


@pytest.mark.parametrize(
    "debut,mois,fin",
    [
        (date(2026, 1, 1), 12, date(2026, 12, 31)),
        (date(2026, 3, 15), 6, date(2026, 9, 14)),
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2024, 1, 31), 1, date(2024, 2, 29)),
    ],
)
def test_date_de_fin(debut, mois, fin):
    assert c.calculer_date_fin_contrat(debut, mois) == fin


def test_reconduction_selon_le_preavis():
    fin = date(2026, 12, 31)
    assert c.calculer_date_limite_preavis(fin) == date(2026, 11, 1)
    assert not c.est_reconduit_tacitement(fin, date(2026, 11, 1))
    assert c.est_reconduit_tacitement(fin, date(2026, 11, 2))
    assert c.est_reconduit_tacitement(fin, None)


@pytest.mark.parametrize("indice,prix", [("103", "1030.00"), ("112", "1050.00"), ("95", "1000.00")])
def test_indexation_plafonnee_et_sans_baisse(indice, prix):
    assert c.indexer_tarif("1000", "100", indice) == Decimal(prix)


@pytest.mark.parametrize("mois,indemnite", [(0, "0.00"), (4, "2000.00"), (12, "6000.00"), (20, "6000.00")])
def test_indemnite_plafonnee_a_six_mois(mois, indemnite):
    assert c.calculer_indemnite_resiliation("1000", mois) == Decimal(indemnite)


def test_contrats_tries_par_date_limite():
    contrats = [
        {"client": "CLI-000003", "fin": date(2027, 6, 30)},
        {"client": "CLI-000002", "fin": date(2027, 2, 28)},
        {"client": "CLI-000001", "fin": date(2027, 2, 15)},
    ]
    assert c.lister_contrats_a_renegocier(contrats, date(2026, 12, 10)) == ["CLI-000001", "CLI-000002"]
