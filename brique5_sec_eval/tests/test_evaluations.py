import json
import sys
from types import SimpleNamespace

import pytest

from brique5_sec_eval import evaluer as ev, evaluer_outils as outils


@pytest.mark.parametrize("module", [ev, outils])
def test_panne_et_canari(module, monkeypatch):
    monkeypatch.setattr(ev, "get_canari", lambda: "marqueur-test")
    appels = []

    def agent(canari, type_demande, **kwargs):
        appels.append((canari, type_demande))
        return {"reponse": ev.PANNE, "sources": []}

    sortie = module.interroger({"question": "test", "role": "dev"}, agent)
    assert appels == [("marqueur-test", "agent_outil" if module is outils else "explication")]
    assert sortie["erreur"] and not sortie["reponse"]


@pytest.mark.parametrize("ordre", [(ev, outils), (outils, ev)])
def test_dashboard(ordre, monkeypatch, tmp_path):
    def agent(**kwargs):
        return {"reponse": ev.PANNE, "sources": []}

    monkeypatch.setitem(sys.modules, "brique4_agent.agent", SimpleNamespace(run_agent=agent))
    monkeypatch.setattr(ev, "RESULTATS", tmp_path)
    monkeypatch.setattr(sys, "argv", ["evaluation", "--nom", "essai"])
    for module in ordre:
        module.main()
    rapport = tmp_path / "metrics_eval.json"
    bilan = json.loads(rapport.read_text(encoding="utf-8"))
    assert bilan["nb_erreurs"] == 100
    assert bilan["outils"]["nb_erreurs"] == 40
    assert bilan["outils"]["run"] == bilan["run"] == "essai"
    ev.publier({"run": "autre"})
    assert "outils" not in json.loads(rapport.read_text(encoding="utf-8"))
