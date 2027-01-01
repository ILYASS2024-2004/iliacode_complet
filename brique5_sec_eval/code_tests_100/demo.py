"""Première démonstration au tableau. Python seul, aucun appel à l'IA."""
from decimal import Decimal
from pathlib import Path
import sys

depot = Path(__file__).resolve().parents[2] / "brique3_rag" / "depot_entreprise"
sys.path.insert(0, str(depot))
from facturation.notes_frais import justificatif_obligatoire


def version_avec_erreur(montant):
    # Erreur volontaire locale. Le fichier de l'entreprise reste inchangé.
    return Decimal(str(montant)) > 50


if __name__ == "__main__":
    print("Justificatif obligatoire à partir de 50 DH inclus")
    print("Montant    Attendu   Dépôt     Erreur > 50")
    for montant, attendu in [(49.99, False), (50, True), (72, True)]:
        correct = justificatif_obligatoire(montant)
        mutant = version_avec_erreur(montant)
        repere = "  <- erreur détectée" if mutant != attendu else ""
        print(f"{montant:7}    {attendu!s:10}{correct!s:10}{mutant!s}{repere}")
    print("Avec 49,99 et 72 seuls, les deux versions passent. Le cas 50 les distingue.")
    print("Démonstration sur le dépôt, sans réponse du modèle.")
