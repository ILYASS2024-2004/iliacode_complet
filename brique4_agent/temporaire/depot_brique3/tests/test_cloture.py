from datetime import date, datetime, timedelta

import pytest

from tickets.cloture import (
    AgentSupport,
    archiver_tickets_clotures,
    cloturer_lot_tickets,
    escalader_ticket,
    rendre_template_notification,
    rouvrir_ticket,
    verifier_quota_notifications,
    verifier_separation_pouvoirs,
    ajouter_evenement_audit_chaine,
    assigner_ticket_automatique,
    calculer_delai_sla_heures,
    calculer_heures_ouvrees,
    calculer_score_adequation,
    cloturer_ticket,
    determiner_circuit_approbation,
    est_jour_ouvre,
    evaluer_etat_sla,
    verifier_integrite_audit,
)


@pytest.mark.parametrize(
    "statut,priorite",
    [
        ("ouvert", "P1"),
        ("ouvert", "P2"),
        ("ouvert", "P3"),
        ("ouvert", "P4"),
        ("resolu", "P1"),
        ("resolu", "P2"),
        ("resolu", "P3"),
        ("resolu", "P4"),
        ("en_cours", "P1"),
        ("en_cours", "P2"),
        ("en_attente_client", "P3"),
        ("nouveau", "P4"),
    ],
)
def test_cloturer_ticket_conserve_les_donnees_et_ajoute_l_audit(statut, priorite):
    ticket = {"id": "TCK-10001", "statut": statut, "priorite": priorite, "titre": "Démo"}
    date_fixe = datetime(2026, 12, 1, 10, 30)

    resultat = cloturer_ticket(
        ticket,
        auteur="agent-001",
        commentaire="Résolution confirmée par le demandeur.",
        date_cloture=date_fixe,
    )

    assert resultat["statut"] == "cloture"
    assert resultat["date_cloture"] == "2026-12-01T10:30:00"
    assert resultat["historique"][-1]["acteur"] == "agent-001"
    assert ticket["statut"] == statut


@pytest.mark.parametrize(
    "ticket",
    [
        {},
        {"id": "TCK-1", "statut": "cloture"},
        {"id": "TCK-2", "statut": "statut-inconnu"},
        {"id": "", "statut": "ouvert"},
    ],
)
def test_cloturer_ticket_refuse_les_transitions_invalides(ticket):
    with pytest.raises(ValueError):
        cloturer_ticket(ticket, date_cloture=datetime(2026, 12, 1))


def test_cloturer_ticket_refuse_un_objet_non_mappe():
    with pytest.raises(TypeError):
        cloturer_ticket(None)


def test_cloturer_ticket_refuse_un_auteur_vide():
    with pytest.raises(ValueError, match="auteur"):
        cloturer_ticket({"id": "TCK-1", "statut": "ouvert"}, auteur=" ")


def test_cloturer_ticket_refuse_un_code_resolution_inconnu():
    with pytest.raises(ValueError, match="résolution"):
        cloturer_ticket(
            {"id": "TCK-1", "statut": "ouvert"},
            code_resolution="RES-UNKNOWN",
        )


@pytest.mark.parametrize(
    "priorite,normal,vip",
    [
        ("P1", 2, 1),
        ("P2", 8, 4),
        ("P3", 24, 12),
        ("P4", 72, 36),
    ],
)
def test_delai_sla_standard_et_vip(priorite, normal, vip):
    assert calculer_delai_sla_heures(priorite) == normal
    assert calculer_delai_sla_heures(priorite, client_vip=True) == vip


def test_delai_sla_refuse_une_priorite_inconnue():
    with pytest.raises(ValueError):
        calculer_delai_sla_heures("P0")


def test_evaluer_sla_met_en_pause_lorsque_client_attendu():
    debut = datetime(2026, 12, 1, 9)
    assert evaluer_etat_sla(debut, debut + timedelta(hours=20), "P1", "en_attente_client") == "GELE"


@pytest.mark.parametrize(
    "heures,attendu",
    [(0, "OK"), (1.6, "ALERTE_80PCT"), (2, "DEPASSE")],
)
def test_evaluer_sla_applique_alerte_et_depassement(heures, attendu):
    debut = datetime(2026, 12, 1, 9)
    maintenant = debut + timedelta(hours=heures)
    assert evaluer_etat_sla(debut, maintenant, "P1", "en_cours") == attendu


@pytest.mark.parametrize(
    "montant,circuit",
    [
        (0, "N1"),
        (999.99, "N1"),
        (1000, "N2"),
        (4999.99, "N2"),
        (5000, "DIRECTION"),
        (12500, "DIRECTION"),
    ],
)
def test_circuit_approbation_selon_seuil(montant, circuit):
    assert determiner_circuit_approbation(montant) == circuit


def test_circuit_approbation_refuse_un_montant_negatif():
    with pytest.raises(ValueError):
        determiner_circuit_approbation(-0.01)


@pytest.mark.parametrize(
    "jour,attendu",
    [
        (date(2026, 12, 21), True),
        (date(2026, 12, 22), True),
        (date(2026, 12, 26), False),
        (date(2026, 12, 27), False),
        (date(2026, 1, 1), False),
    ],
)
def test_calendrier_ouvre_exclut_weekends_et_feries(jour, attendu):
    assert est_jour_ouvre(jour) is attendu


@pytest.mark.parametrize(
    "debut,fin,heures",
    [
        (datetime(2026, 12, 21, 9), datetime(2026, 12, 21, 18), 9),
        (datetime(2026, 12, 21, 10), datetime(2026, 12, 21, 12), 2),
        (datetime(2026, 12, 21, 8), datetime(2026, 12, 21, 10), 1),
        (datetime(2026, 12, 26, 10), datetime(2026, 12, 26, 12), 0),
    ],
)
def test_calcul_heures_ouvrees(debut, fin, heures):
    assert calculer_heures_ouvrees(debut, fin) == heures


def test_calcul_heures_ouvrees_refuse_un_intervalle_inverse():
    with pytest.raises(ValueError):
        calculer_heures_ouvrees(datetime(2026, 12, 2), datetime(2026, 12, 1))


def test_score_adequation_combine_competence_langue_et_charge():
    agent = AgentSupport(
        identifiant="AGT-00001",
        competences=frozenset({"facturation"}),
        langues=frozenset({"FR", "EN"}),
        tickets_ouverts=5,
    )
    ticket = {"categorie": "facturation", "langue": "FR"}
    assert calculer_score_adequation(agent, ticket) == 95


def test_assignation_choisit_l_agent_disponible_le_mieux_note():
    ticket = {"categorie": "api", "langue": "EN"}
    agents = [
        AgentSupport("AGT-00001", frozenset({"api"}), frozenset({"EN"}), True, 2, 2),
        AgentSupport("AGT-00002", frozenset({"api"}), frozenset({"FR"}), True, 1, 1),
        AgentSupport("AGT-00003", frozenset({"api"}), frozenset({"EN"}), False, 0, 3),
    ]
    assert assigner_ticket_automatique(ticket, agents).identifiant == "AGT-00001"


def test_assignation_retourne_none_sans_agent_disponible():
    agents = [AgentSupport("AGT-00001", frozenset({"api"}), disponible=False)]
    assert assigner_ticket_automatique({"categorie": "api"}, agents) is None


def test_audit_chaine_valide_puis_detecte_une_modification():
    premier = ajouter_evenement_audit_chaine([], "agent-1", "creation", "TCK-1")
    second = ajouter_evenement_audit_chaine([premier], "agent-2", "cloture", "TCK-1")
    assert verifier_integrite_audit([premier, second])
    second["acteur"] = "autre-agent"
    assert not verifier_integrite_audit([premier, second])


def _clos(jours):
    return {"id": "T", "statut": "cloture",
            "date_cloture": (datetime(2026, 12, 1) - timedelta(days=jours)).isoformat()}


def test_reouverture_avant_quatorze_jours():
    assert rouvrir_ticket(_clos(13), datetime(2026, 12, 1))["statut"] == "ouvert"


def test_reouverture_refusee_a_quatorze_jours():
    with pytest.raises(ValueError, match="délai"):
        rouvrir_ticket(_clos(14), datetime(2026, 12, 1))


def test_archivage_a_partir_de_quatre_vingt_dix_jours():
    assert len(archiver_tickets_clotures([_clos(89), _clos(90)], datetime(2026, 12, 1))) == 1


def test_lot_isole_les_erreurs():
    resultat = cloturer_lot_tickets([{"id": "A", "statut": "ouvert"}, _clos(1)])
    assert len(resultat["clotures"]) == 1 and len(resultat["erreurs"]) == 1


def test_auto_approbation_interdite():
    assert verifier_separation_pouvoirs("a", "a", 100) == (False, "AUTO_APPROBATION_INTERDITE")


def test_escalade_plafonnee_au_niveau_trois():
    assert escalader_ticket({}, 3) == {"niveau_escalade": 3, "escalade_requise": False}


def test_agent_a_capacite_maximale_exclu():
    plein = AgentSupport("AGT-00009", frozenset({"api"}), tickets_ouverts=30)
    assert assigner_ticket_automatique({"categorie": "api"}, [plein]) is None


def test_notification_sans_identifiant_refusee():
    with pytest.raises(ValueError):
        rendre_template_notification("cloture", "FR", {})


def test_quota_de_notifications():
    assert verifier_quota_notifications(99) and not verifier_quota_notifications(100)
