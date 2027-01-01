from datetime import date
from decimal import Decimal

import pytest

from facturation import notes_frais as n


def test_frais_kilometriques():
    assert n.calculer_frais_kilometriques(60) == Decimal("150.00")
    assert n.calculer_frais_kilometriques(60, aller_retour=True) == Decimal("300.00")
    with pytest.raises(ValueError):
        n.calculer_frais_kilometriques(-1)


@pytest.mark.parametrize("montant,convives,attendu", [(120, 1, "120.00"), (200, 1, "150.00"), (400, 3, "400.00")])
def test_repas_plafonne_par_personne(montant, convives, attendu):
    assert n.calculer_remboursement_repas(montant, convives) == Decimal(attendu)


def test_justificatif_des_cinquante_dirhams():
    assert n.justificatif_obligatoire("50") and not n.justificatif_obligatoire("49.99")


def test_delai_de_depot():
    assert n.depot_dans_les_delais(date(2026, 11, 1), date(2026, 12, 16))
    assert not n.depot_dans_les_delais(date(2026, 11, 1), date(2026, 12, 17))
    assert not n.depot_dans_les_delais(date(2026, 11, 2), date(2026, 11, 1))


def test_doublon_malgre_la_casse():
    ligne = {"date": date(2026, 12, 1), "montant": "80", "fournisseur": "Hotel Atlas"}
    assert n.detecter_frais_en_double([ligne, {**ligne, "montant": "81"}, {**ligne, "fournisseur": "HOTEL ATLAS"}]) == [2]
