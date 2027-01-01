"""Démonstration hors ligne puis vérification des 60 paires si --tout."""
from concurrent.futures import ThreadPoolExecutor
import sys
from juge_code_tests import charger, verifier_sources, reference_locale


def verifier(ticket):
    bon = reference_locale(ticket)
    bug = reference_locale(ticket, mutant=True)
    succes = bon["etat"] == "ok" and bug["etat"] == "echec"
    return succes, f"{ticket['id']} {ticket['fonction']}  référence={bon}  mutant={bug}"


if __name__ == "__main__":
    verifier_sources()
    index = charger()
    lot = [index[f"CO-{i:02}"] for i in range(1, 61 if "--tout" in sys.argv else 2)]
    print("Contrôle du correcteur uniquement. Aucun modèle interrogé.")
    with ThreadPoolExecutor(max_workers=3) as groupe:
        resultats = list(groupe.map(verifier, lot))
    for ok, ligne in resultats:
        print("OK" if ok else "À REVOIR", ligne)
    n = sum(ok for ok, _ in resultats)
    print(f"{n}/{len(lot)} fonctions vérifiées. Ce résultat ne mesure pas le modèle.")
    sys.exit(int(n != len(lot)))
