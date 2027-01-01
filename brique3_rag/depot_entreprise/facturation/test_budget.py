from decimal import Decimal

import pytest

from facturation import budget as b


@pytest.mark.parametrize("montant", ["1000", "0", "12000", "99.99"])
def test_repartition_exacte_au_centime(montant):
    mois = b.repartir_budget_annuel(montant)
    assert len(mois) == 12 and sum(mois) == Decimal(montant)


@pytest.mark.parametrize("depense,etat", [("89.99", "OK"), ("90", "ALERTE"), ("100", "ALERTE"), ("100.01", "DEPASSE")])
def test_etat_de_consommation(depense, etat):
    assert b.evaluer_consommation_budget("100", depense) == etat


def test_projection_annuelle():
    assert b.projeter_depense_annuelle("3000", 4) == Decimal("9000.00")
    with pytest.raises(ValueError):
        b.projeter_depense_annuelle("3000", 0)


def test_ecarts_y_compris_postes_non_prevus():
    assert b.comparer_budget_reel({"a": 10, "b": 5}, {"a": 12, "c": 1}) == {
        "a": Decimal("2.00"), "b": Decimal("-5.00"), "c": Decimal("1.00")
    }


def test_transfert_borne_par_le_solde():
    assert b.transferer_budget({"a": 10, "b": 5}, "a", "b", 10) == {"a": 0, "b": 15}
    with pytest.raises(ValueError, match="indisponible"):
        b.transferer_budget({"a": 10, "b": 5}, "a", "b", 11)
    with pytest.raises(ValueError, match="postes"):
        b.transferer_budget({"a": 10}, "a", "a", 1)
