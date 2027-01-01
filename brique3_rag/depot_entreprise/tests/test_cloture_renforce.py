from datetime import date, datetime

import pytest

from tickets import cloture as c


def test_entree_non_modifiee_en_profondeur():
    ticket = {"id": "TCK-00001", "statut": "ouvert", "historique": [{"a": 1}]}
    c.cloturer_ticket(ticket)["historique"][0]["a"] = 2
    assert ticket["historique"][0]["a"] == 1


def test_lot_avec_element_invalide_continue():
    r = c.cloturer_lot_tickets([None, {"id": "x", "statut": "ouvert"}])
    assert len(r["clotures"]) == 1 and len(r["erreurs"]) == 1


@pytest.mark.parametrize("params", [{"auteur": 5}, {"commentaire": None}])
def test_parametres_invalides(params):
    with pytest.raises(ValueError):
        c.cloturer_ticket({"id": "x", "statut": "ouvert"}, **params)


def test_montant_nan_refuse():
    with pytest.raises(ValueError):
        c.determiner_circuit_approbation(float("nan"))


def test_auto_approbation_malgre_casse_et_espaces():
    assert c.verifier_separation_pouvoirs("AGT-00001", " agt-00001 ", 10)[0] is False


def test_feries_civils_2027():
    assert c.est_jour_ouvre(date(2027, 1, 14)) is False
    assert c.calculer_echeance_sla(datetime(2027, 1, 13, 17), 2) == datetime(2027, 1, 15, 10)


def test_troncature_audit_detectee():
    e1 = c.ajouter_evenement_audit_chaine([], "a", "x", "r")
    e2 = c.ajouter_evenement_audit_chaine([e1], "a", "y", "r")
    assert c.verifier_integrite_audit([e1, e2], e2["empreinte"])
    assert not c.verifier_integrite_audit([e1], e2["empreinte"])
