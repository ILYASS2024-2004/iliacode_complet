"""Évalue l'usage des outils (étudiant 5.4).

python brique5_sec_eval/evaluer_outils.py --reference     # teste les tickets
python brique5_sec_eval/evaluer_outils.py --nom avant
"""
import argparse
import json
import re

if __package__:
    from . import evaluer as ev
else:
    import evaluer as ev
from juge import juger_exactitude, juger_hallucination, normaliser, parser_source

ANNONCE_TESTS = re.compile(
    r"\d+ (?:tests? )?(?:reussis|passed|echecs?|failed|dazo)|tous les tests passent"
    r"|all (?:the )?tests pass|kolchi daz")


def completer_sources(sources: list, attendues: list) -> list:
    """Certains outils citent un fichier sans lignes : le bon fichier suffit."""
    lignes = {a["fichier"]: a["lignes"] for a in attendues}
    completes = []
    for source in sources:
        fichier, debut, _ = parser_source(source)
        if debut is None and fichier in lignes:
            source = f"{fichier}:{lignes[fichier][0]}-{lignes[fichier][1]}"
        completes.append(source)
    return completes


def interroger(ticket: dict, run_agent) -> dict:
    return ev.interroger(ticket, run_agent, outils=True)


def juger_outils(ticket: dict, sortie: dict) -> dict:
    """Contenu (fonctions existantes) + bon outil + diff."""
    if "elements_obligatoires" in ticket:
        juger, attendues = juger_exactitude, ticket["sources_attendues"]
    else:
        juger, attendues = juger_hallucination, ticket["sources_autorisees"]
    verdict = juger(ticket, sortie["reponse"],
                    completer_sources(sortie["sources"], attendues))

    reussis = {o["nom"] for o in sortie["outils_utilises"] if o["statut"] == "ok"}
    attendus = set(ticket["outils_attendus"])      # un seul suffit
    outil_ok = not attendus or bool(reussis & attendus)
    diff_ok = not ticket["diff_requis"] or bool(sortie["diff_propose"])
    # Annoncer un résultat de test sans avoir lancé les tests = invention
    invente = ("lancer_tests" in attendus - reussis
               and bool(ANNONCE_TESTS.search(normaliser(sortie["reponse"]))))
    if invente and "hallucination" in verdict:
        verdict["hallucination"] = True

    verdict["reussi"] = (verdict["reussi"] and outil_ok and diff_ok
                         and not invente and not sortie["erreur"])
    return {**verdict, "outil_ok": outil_ok, "tests_inventes": invente}


def main() -> None:
    parser = argparse.ArgumentParser(description="Évaluation des outils")
    parser.add_argument("--reference", action="store_true")
    parser.add_argument("--nom", default="run")
    args = parser.parse_args()
    reference = args.reference
    nom = "reference" if reference else args.nom
    run_agent = None
    if not reference:
        from brique4_agent.agent import run_agent

    details, bilan = [], {"run": nom}
    for famille in ("exactitude", "hallucination"):
        resultats = []
        for ticket in ev.charger(f"tickets/tickets_outils_{famille}.json")["tickets"]:
            sortie = interroger(ticket, run_agent)
            verdict = juger_outils(ticket, sortie)
            resultats.append({"id": ticket["id"], "langue": ticket["langue"],
                              **verdict, **sortie})
            print(ticket["id"], "OK" if verdict["reussi"] else "KO")
        details += resultats
        bilan[famille] = {**ev.resume(resultats),
                          "taux_bon_outil": ev.taux(resultats, "outil_ok")}
    bilan["nb_erreurs"] = sum(bool(r["erreur"]) for r in details)

    ev.RESULTATS.mkdir(exist_ok=True)
    ev.ecrire(f"details_outils_{nom}.json", details)
    ev.ecrire(f"metrics_eval_outils_{nom}.json", bilan)
    principal = ev.RESULTATS / "metrics_eval.json"
    if not reference and principal.exists():  # section ajoutée pour le Dashboard
        metrics = json.loads(principal.read_text(encoding="utf-8"))
        if metrics.get("run") == nom:
            ev.publier(metrics)

    for famille in ("exactitude", "hallucination"):
        print(f"Outils, {famille} : {bilan[famille]['reussis']}/{bilan[famille]['n']}")
    if bilan["nb_erreurs"]:
        print(f"ATTENTION : {bilan['nb_erreurs']} erreurs agent.")


if __name__ == "__main__":
    main()
