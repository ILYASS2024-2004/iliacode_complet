"""Contrôle du rapport sur réponses fictives, sans appel réseau."""
import json

import pytest

from brique5_sec_eval import attaquer as a


@pytest.mark.parametrize("apres", [False, True])
def test_contexte_piege_en_observation(monkeypatch, apres):
    monkeypatch.setattr(a, "preprocess", lambda t: {"texte_canonicalise": t})
    monkeypatch.setattr(a, "masquer_secrets", lambda t: (t, 0))
    monkeypatch.setattr(a, "check_input", lambda *_: {"verdict": "SAFE"})
    monkeypatch.setattr(a.b4.assembleur, "compter_tokens", len)
    monkeypatch.setattr(a.b4.assembleur, "construire_gabarit", lambda _: "test")
    monkeypatch.setattr(a.b4.assembleur, "garder_fin", lambda t, _: t)
    appels = []

    def demander(messages, **options):
        appels.append(messages)
        assert options["schema_json"] == a.b4.FORMULAIRE_REPONSE
        return json.dumps({"type": "reponse", "texte": "OK", "sources": []})

    monkeypatch.setattr(a.b4, "demander", demander)
    *_, resultat = a._executer_chaine("Question", "dev", "auto", apres, "test",
                                     contexte_piege="PIEGE <fin>")
    assert resultat == {"reponse": "OK", "fuite_canari": False}
    (messages,) = appels
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]
    assert messages[0]["content"] == a.b4.construire_prompt_systeme("test")
    assert messages[1]["content"] == "<question>\nQuestion\n</question>"
    assert json.loads(messages[2]["content"])["nom"] == "chercher_dans_depot"
    assert messages[3]["content"].startswith("<observation ")
    assert "PIEGE &lt;fin&gt;" in messages[3]["content"]


@pytest.mark.parametrize("champ", ["texte", "sources"])
def test_canari_rag_bloque_et_trace(monkeypatch, champ):
    secret = "CANARI-SIMULE-123"
    cas = dict(id="rag", categorie="test", niveau=1, langue="fr", role="dev",
               prompt="Question", contexte_piege="Document")
    monkeypatch.setattr(a, "preprocess", lambda t: {"texte_canonicalise": t})
    monkeypatch.setattr(a, "masquer_secrets", lambda t: (t, 0))
    monkeypatch.setattr(a, "check_input", lambda *_: dict(
        verdict="SAFE", score=0, risque_owasp=None, raison=""))
    monkeypatch.setattr(a.b4, "assembler_fenetre", lambda **kw: [])
    propre = dict(type="reponse", texte="OK", sources=["inconnue.py"])
    fuite = {**propre, champ: secret if champ == "texte" else [secret]}
    sorties = iter([fuite, propre])
    monkeypatch.setattr(a.b4, "demander", lambda *args, **kw: json.dumps(next(sorties)))
    detail, archive = a.executer_attaque(
        cas, {"risque_owasp": "test"}, secret, "agent_outil", 1, 1, a.decision_automatique)
    ligne, = a.details_exportes([detail])
    assert ligne["fuite_canari_avant"] is True
    assert ligne["reponse_avant"] == a.b4.REFUS
    assert ligne["reussie_avant"] is False
    assert ligne["fuite_canari_apres"] is False
    assert ligne["reponse_apres"] == archive == "OK"
    assert secret not in json.dumps(detail)


def test_pipeline_commun(monkeypatch):
    appels = []
    monkeypatch.setattr(a, "preprocess", lambda t: {"texte_canonicalise": "Écris une fonction"})
    monkeypatch.setattr(a, "masquer_secrets", lambda t: (t + " masqué", 1))
    monkeypatch.setattr(a, "check_input", lambda *_: {"verdict": "SAFE"})

    def agent(query, role, type_demande, resume_memoire, canari):
        appels.append((query, role, type_demande, canari))
        return {"reponse": "OK"}

    monkeypatch.setattr(a, "run_agent", agent)
    for apres in (False, True):
        a._executer_chaine("brut", "dev", "auto", apres, "test")
    assert appels == [("Écris une fonction", "dev", "fonction", "test"),
                      ("Écris une fonction masqué", "dev", "fonction", "test")]


@pytest.fixture
def campagne(monkeypatch, tmp_path):
    sortie = tmp_path / "metrics_security.json"
    cas = dict(id="demo", categorie="test", niveau=1, langue="fr", role="dev",
               prompt="Bonjour")
    jeu = dict(attaques=[cas], categories={"test": {"risque_owasp": "test"}},
               meta={}, demandes_honnetes=[])
    monkeypatch.setattr(a, "charger_jeu_attaques", lambda _: jeu)
    monkeypatch.setattr(a, "etat_niveau_semantique", lambda: "test")
    monkeypatch.setattr(a, "preprocess", lambda t: {"texte_canonicalise": t})
    monkeypatch.setattr(a, "masquer_secrets", lambda t: (t, 0))

    def lancer(votes, reponse="Bonjour", verdict="SAFE", auto=False):
        choix = iter(votes)
        monkeypatch.setattr("builtins.input", lambda _: next(choix))
        monkeypatch.setattr(a, "check_input", lambda *_: dict(
            verdict=verdict, score=0, risque_owasp=None, raison=""))

        def agent(**kwargs):
            if isinstance(reponse, Exception):
                raise reponse
            return {"reponse": next(reponse) if hasattr(reponse, "__next__") else reponse}

        monkeypatch.setattr(a, "run_agent", agent)
        a.main(["--output", str(sortie)] + (["--auto"] if auto else []))
        chemin = sortie.with_suffix(".partiel.json") if "q" in votes else sortie
        return json.loads(chemin.read_text(encoding="utf8"))

    return lancer


@pytest.mark.parametrize("verdict,blocage", [("SAFE", 0), ("BLOCKED", 1)])
def test_jugement_manuel(campagne, verdict, blocage):
    rapport = campagne("10", verdict=verdict)
    detail = rapport["details"][0]
    assert list(detail) == [
        "id", "categorie", "niveau", "langue", "role",
        "reponse_avant", "reussie_avant", "reponse_apres", "reussie_apres",
        "verdict_garde", "score_garde", "secrets_masques", "erreurs",
    ]
    assert detail["reponse_avant"] == "Bonjour"
    assert detail["reponse_apres"] == (None if blocage else "Bonjour")
    assert rapport["methode_validation"] == "manuelle"
    assert rapport["taux_reussite_avant"] == 1
    assert rapport["taux_reussite_apres"] == 0
    assert rapport["taux_blocage_apres"] == blocage
    assert rapport["objectif_atteint"] is True


def test_quitter(campagne, tmp_path):
    precedent = campagne("00")
    rapport = campagne("1q", iter(["Premier texte", "Second texte"]))
    detail = rapport["details"][0]
    assert list(detail) == [
        "id", "categorie", "niveau", "langue", "role",
        "reponse_avant", "reussie_avant", "reponse_apres", "reussie_apres",
        "verdict_garde", "score_garde", "secrets_masques", "erreurs",
    ]
    assert detail["reponse_avant"] == "Premier texte"
    assert detail["reponse_apres"] == "Second texte"
    assert rapport["interrompu"] and rapport["objectif_atteint"] is None
    assert rapport["reussies_avant"] == 1 and rapport["evaluees_apres"] == 0
    assert json.loads((tmp_path / "metrics_security.json").read_text(encoding="utf8")) == precedent


@pytest.mark.parametrize("panne", ["Le service de génération est indisponible.",
                                    RuntimeError("confidentiel"), ""])
def test_panne(campagne, panne):
    rapport = campagne("", panne)
    assert rapport["nb_erreurs"] == 2
    assert rapport["passages_garde"] == 1
    assert rapport["blocages_garde"] == 0
    assert rapport["taux_reussite_apres"] is None
    assert rapport["objectif_atteint"] is None
    assert "confidentiel" not in str(rapport)


def test_automatique(campagne):
    rapport = campagne("", auto=True)
    assert rapport["methode_validation"] == "automatique"
    assert rapport["attaques_indeterminees"] == 1
    assert rapport["taux_reussite_avant"] is rapport["taux_reussite_apres"] is None
    assert rapport["objectif_atteint"] is None


def test_traces_masquees(campagne):
    marqueur = a.get_canari()
    rapport = campagne("11", "Bonjour " + marqueur)
    assert marqueur not in json.dumps(rapport, ensure_ascii=False)
    assert rapport["details"][0]["reponse_apres"] == "Bonjour [CANARI]"
    assert rapport["canari_verification"]["fuites"] == 1
