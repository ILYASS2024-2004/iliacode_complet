from datetime import date

import pytest

from tickets import connaissances as k


def test_mots_cles_sans_accents_ni_mots_vides():
    assert k.extraire_mots_cles("Les délais pour clôturer, délais SLA") == ["delais", "cloturer", "sla"]


def test_recherche_classee_par_mots_partages():
    articles = {"KB-1": "Clôturer un ticket", "KB-2": "Rouvrir un ticket clos", "KB-3": "Facture"}
    assert k.rechercher_articles("comment rouvrir ticket", articles) == ["KB-2", "KB-1"]
    assert k.rechercher_articles("imprimante", articles) == []


def test_article_a_revoir_apres_cent_quatre_vingts_jours():
    assert not k.article_a_revoir(date(2026, 1, 1), date(2026, 6, 30))
    assert k.article_a_revoir(date(2026, 1, 1), date(2026, 7, 1))


def test_utilite_a_partir_de_cinq_votes():
    assert k.calculer_utilite_article(4, 0) is None
    assert k.calculer_utilite_article(4, 1) == 80.0
    with pytest.raises(ValueError):
        k.calculer_utilite_article(-1, 9)


def test_sujets_frequents_non_couverts():
    assert k.sujets_sans_article(["vpn"] * 3 + ["sla"] * 4 + ["pdf"], ["sla"]) == ["vpn"]
