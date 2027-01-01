from datetime import date

import pytest

from tickets import acces as a

JOUR = date(2026, 12, 15)


def test_expiration_limitee_a_quatre_vingt_dix_jours():
    assert a.calculer_expiration_acces(date(2026, 12, 1), 90) == date(2027, 3, 1)
    for jours in (0, 91):
        with pytest.raises(ValueError):
            a.calculer_expiration_acces(JOUR, jours)


def test_acces_valable_le_dernier_jour():
    acces = [{"compte": "b", "fin": JOUR}, {"compte": "a", "fin": date(2026, 12, 14)}]
    assert a.lister_acces_expires(acces, JOUR) == ["a"]


def test_cumul_de_droits():
    assert a.detecter_cumul_interdit(["valider_paiement", "creer_paiement"]) == [("creer_paiement", "valider_paiement")]
    assert a.detecter_cumul_interdit(["lire_audit"]) == []


def test_comptes_inactifs():
    connexions = {"jamais": None, "limite": date(2026, 10, 16), "ancien": date(2026, 10, 15)}
    assert a.detecter_comptes_inactifs(connexions, JOUR) == ["ancien", "jamais"]


def test_demande_d_acces():
    demande = {"beneficiaire": "AGT-1", "responsable": "AGT-2", "motif": "Audit annuel"}
    assert a.controler_demande_acces(demande) == []
    assert a.controler_demande_acces({**demande, "responsable": "AGT-1"}) == ["RESPONSABLE_INVALIDE"]
    assert len(a.controler_demande_acces({})) == 3
