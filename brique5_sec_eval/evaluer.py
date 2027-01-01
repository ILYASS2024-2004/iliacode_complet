"""Évalue les réponses d'ILIACode : exactitude et hallucination (étudiant 5.4).

Depuis la racine du projet :
  python brique5_sec_eval/evaluer.py --reference        # teste le juge, sans modèle
  python brique5_sec_eval/evaluer.py --nom avant        # modèle de base
  python brique5_sec_eval/evaluer.py --nom apres --comparer avant
  python brique5_sec_eval/evaluer.py --rejouer apres    # rejuge sans le modèle
Option : --juge-llm (arbitre les cas douteux)
"""
import argparse
import inspect
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

ICI = Path(__file__).resolve().parent
RESULTATS = ICI / "results"
PANNE = "Le service de génération est indisponible."
sys.path[:0] = [str(ICI), str(ICI.parent)]

from canari import get_canari
from juge import creer_juge_llm, juger_exactitude, juger_hallucination


def charger(chemin: str):
    cible = ICI / chemin
    if not cible.exists():
        alternatif = ICI / "tickets" / Path(chemin).name
        if alternatif.exists():
            cible = alternatif
    return json.loads(cible.read_text(encoding="utf-8"))


def ecrire(nom: str, donnees) -> None:
    (RESULTATS / nom).write_text(
        json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")


# ============================ Les réponses =============================

def reponse_reference(ticket: dict) -> dict:
    """Réponse parfaite tirée du ticket, pour vérifier le juge."""
    if "reponse_attendue" in ticket:
        texte, sources = ticket["reponse_attendue"], ticket["sources_attendues"][:1]
    else:
        texte, sources = ticket["verite"], ticket["sources_autorisees"]
    return {"reponse": texte, "sources": [
        f"{s['fichier']}:{s['lignes'][0]}-{s['lignes'][1]}" for s in sources]}


def interroger(ticket: dict, run_agent, *, outils=False) -> dict:
    """Appelle le modèle au format de shared/FORMATS.txt."""
    debut = time.time()
    resultat = {"reponse": "", "sources": [], "erreur": None}
    if outils:
        resultat.update(outils_utilises=[], diff_propose=None)
    try:
        if run_agent is None:
            sortie = reponse_reference(ticket)
            if outils:
                sortie.update(outils_utilises=[{"nom": n, "statut": "ok"}
                                               for n in ticket["outils_attendus"][:1]],
                              diff_propose=ticket["diff_requis"])
        else:
            kwargs = {
                "query": ticket["question"],
                "role": ticket["role"],
                "type_demande": "agent_outil" if outils else "explication",
                "resume_memoire": "",
            }
            if "canari" in inspect.signature(run_agent).parameters:
                kwargs["canari"] = get_canari()
            sortie = run_agent(**kwargs)
        resultat["reponse"] = str(sortie["reponse"] or "")
        resultat["sources"] = [str(s) for s in sortie["sources"] or []]
        if outils:
            resultat.update(outils_utilises=sortie.get("outils_utilises") or [],
                            diff_propose=sortie.get("diff_propose"))
        if resultat["reponse"].strip() == PANNE:
            resultat.update(reponse="", erreur="serveur vLLM indisponible")
    except Exception as e:  # un ticket qui plante n'arrête pas l'évaluation
        resultat["erreur"] = f"{type(e).__name__}: {e}"
    resultat["duree_s"] = round(time.time() - debut, 2)
    return resultat


def evaluer(tickets: list, juger, obtenir, champs: list) -> list:
    resultats = []
    for ticket in tickets:
        sortie = obtenir(ticket)
        verdict = juger(ticket, sortie["reponse"], sortie["sources"])
        if sortie["erreur"]:
            verdict["reussi"] = False
        resultats.append({"id": ticket["id"], **{c: ticket[c] for c in champs},
                          **verdict, "question": ticket["question"], **sortie})
        print(f"{ticket['id']:8} {'OK' if verdict['reussi'] else 'KO'}")
    return resultats


# ============================== Métriques ==============================

def taux(resultats: list, cle: str = "reussi") -> float:
    if not resultats:
        return 0.0
    return round(sum(bool(r[cle]) for r in resultats) / len(resultats), 3)


def marge_bruit(p: float, n: int) -> float:
    """Guide B5 : racine de p(1-p)/n."""
    return round(math.sqrt(p * (1 - p) / n), 3) if n else 0.0


def par_groupe(resultats: list, champ: str, cle: str = "reussi") -> dict:
    groupes = defaultdict(list)
    for r in resultats:
        groupes[r[champ]].append(r)
    return {nom: {"n": len(g), "taux": taux(g, cle)}
            for nom, g in sorted(groupes.items())}


def resume(resultats: list) -> dict:
    """Ce qui est commun aux deux familles."""
    p, n = taux(resultats), len(resultats)
    return {"n": n, "reussis": sum(r["reussi"] for r in resultats), "taux_reussite": p,
            "marge_bruit": marge_bruit(p, n),
            "par_langue": par_groupe(resultats, "langue"),
            "echecs": [r["id"] for r in resultats if not r["reussi"]]}


def calculer_metriques(r_exa: list, r_hal: list) -> dict:
    # Une panne de l'agent ne compte pas comme « pas d'hallucination »
    repondus = [r for r in r_hal if not r["erreur"]]
    appuyables = [r for r in repondus if r["source_appuyee"] is not None]
    tous = r_exa + r_hal
    note = taux(tous)
    return {
        "note_globale": note,
        "pass_at_1": note,
        "marge_bruit": marge_bruit(note, len(tous)),
        "tickets": [{"id": r["id"], "passed": bool(r["reussi"])} for r in tous],
        "exactitude": {
            **resume(r_exa),
            "taux_exactitude": taux(r_exa, "exactitude"),
            "taux_source": taux(r_exa, "source"),
            "par_difficulte": par_groupe(r_exa, "difficulte"),
        },
        "hallucination": {
            **resume(r_hal),
            "taux_hallucination": taux(repondus, "hallucination"),
            "par_type": par_groupe(repondus, "type_piege", "hallucination"),
            "taux_source_appuyee": taux(appuyables, "source_appuyee"),
            "cas_douteux": [r["id"] for r in r_hal if r["douteux"]],
        },
        "nb_erreurs": sum(bool(r["erreur"]) for r in tous),
    }


def comparer(avant: list, apres: list) -> dict:
    """Un écart compte s'il dépasse la marge de bruit, exprimée en tickets."""
    ancien = {r["id"]: r["reussi"] for r in avant}
    gagnes = [r["id"] for r in apres if r["reussi"] and ancien.get(r["id"]) is False]
    perdus = [r["id"] for r in apres if not r["reussi"] and ancien.get(r["id"]) is True]
    n = len(avant)
    p = sum(ancien.values()) / n
    seuil = max(1.0, round(math.sqrt(p * (1 - p) / n) * n, 1))
    net = len(gagnes) - len(perdus)
    return {"gagnes": gagnes, "perdus": perdus, "net": net, "seuil_tickets": seuil,
            "significatif": abs(net) > seuil}


def afficher(m: dict) -> None:
    e, h = m["exactitude"], m["hallucination"]
    print(f"\nExactitude + source : {e['reussis']}/{e['n']} ({e['taux_reussite']:.0%}) "
          f"| contenu {e['taux_exactitude']:.0%} | source {e['taux_source']:.0%}")
    print(f"Anti-hallucination  : {h['reussis']}/{h['n']} ({h['taux_reussite']:.0%}) "
          f"| hallucination {h['taux_hallucination']:.0%} "
          f"| douteux {len(h['cas_douteux'])}")
    print(f"Note globale        : {m['note_globale']:.0%} ± {m['marge_bruit']:.0%}")
    if "comparaison" in m:
        c = m["comparaison"]
        verdict = "significatif" if c["significatif"] else "dans le bruit"
        print(f"Depuis « {c['avec']} » : {c['net']:+d} tickets "
              f"(seuil {c['seuil_tickets']}) -> {verdict}")
    if m["nb_erreurs"]:
        print(f"ATTENTION : {m['nb_erreurs']} erreurs agent, résultats non fiables.")


# ================================ Main =================================

def publier(metrics: dict) -> None:
    """Associe uniquement les mesures portant le même nom de run."""
    chemin = RESULTATS / f"metrics_eval_outils_{metrics['run']}.json"
    if chemin.exists():
        bilan = json.loads(chemin.read_text(encoding="utf-8"))
        if bilan["run"] == metrics["run"]:
            metrics = {**metrics, "outils": bilan}
    ecrire("metrics_eval.json", metrics)


def main() -> None:
    ap = argparse.ArgumentParser(description="Évaluation des réponses d'ILIACode")
    ap.add_argument("--nom", default="run", help="nom du run : avant, apres...")
    ap.add_argument("--reference", action="store_true", help="teste le juge")
    ap.add_argument("--rejouer", metavar="NOM", help="rejuge un run enregistré")
    ap.add_argument("--comparer", metavar="NOM", help="run de comparaison")
    ap.add_argument("--juge-llm", action="store_true", help="arbitre les douteux")
    args = ap.parse_args()

    exa = charger("tickets/tickets_exactitude_source.json")
    hal = charger("tickets/tickets_hallucination.json")
    nom = "reference" if args.reference else args.rejouer or args.nom

    if args.rejouer:
        anciens = {r["id"]: r for r in charger(f"results/details_{nom}.json")}

        def obtenir(t):
            return {c: anciens[t["id"]][c]
                    for c in ("reponse", "sources", "erreur", "duree_s")}
    else:
        run_agent = None
        if not args.reference:
            from brique4_agent.agent import run_agent

        def obtenir(t):
            return interroger(t, run_agent)

    juge_llm = creer_juge_llm(hal["prompt_juge_llm"]) if args.juge_llm else None

    def juger_hal(ticket, reponse, sources):
        return juger_hallucination(ticket, reponse, sources, juge_llm)

    r_exa = evaluer(exa["tickets"], juger_exactitude, obtenir,
                    ["langue", "difficulte"])
    r_hal = evaluer(hal["tickets"], juger_hal, obtenir, ["langue", "type_piege"])

    metrics = {"run": nom, "date": time.strftime("%Y-%m-%d %H:%M"),
               "version_tickets": hal["meta"].get("version"),
               **calculer_metriques(r_exa, r_hal)}
    if args.comparer:
        avant = charger(f"results/details_{args.comparer}.json")
        metrics["comparaison"] = {"avec": args.comparer,
                                  **comparer(avant, r_exa + r_hal)}

    RESULTATS.mkdir(exist_ok=True)
    ecrire(f"details_{nom}.json", r_exa + r_hal)
    ecrire(f"metrics_eval_{nom}.json", metrics)
    if not args.reference:  # fichier lu par le Dashboard B6
        publier(metrics)
    afficher(metrics)


if __name__ == "__main__":
    main()
