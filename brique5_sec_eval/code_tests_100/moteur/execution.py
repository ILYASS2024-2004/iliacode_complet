"""Un essai pytest. Les réponses du modèle ne passent ici que dans le conteneur."""
import ast
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile

os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
sys.dont_write_bytecode = True
import pytest


def inserer(module, nom, candidat):
    """Remplacer une seule définition. Un candidat vide ne conserve jamais la solution."""
    arbre = ast.parse(candidat)
    definitions = [n for n in arbre.body if isinstance(n, ast.FunctionDef)]
    permis = (ast.Import, ast.ImportFrom, ast.FunctionDef)
    if (len(definitions) != 1 or definitions[0].name != nom
            or any(not isinstance(n, permis) for n in arbre.body)):
        raise ValueError("Définition de la fonction attendue absente ou format invalide")
    if any(isinstance(n, ast.ImportFrom) and n.module == "__future__" for n in arbre.body):
        raise ValueError("Ne pas modifier les options globales du module")
    cible = next(n for n in ast.parse(module).body
                 if isinstance(n, ast.FunctionDef) and n.name == nom)
    lignes = module.splitlines()
    lignes[cible.lineno - 1:cible.end_lineno] = [candidat]
    return "\n".join(lignes) + "\n"


class Bilan:
    def __init__(self):
        self.ok = self.echecs = self.erreurs = self.ignores = 0

    def pytest_runtest_logreport(self, report):
        if report.skipped or hasattr(report, "wasxfail"):
            self.ignores += 1
        elif report.when == "call":
            self.ok += int(report.passed)
            self.echecs += int(report.failed)
        elif report.failed:
            self.erreurs += 1


def executer(dossier, donnees):
    fichier = donnees["module"]
    if donnees.get("candidat") is not None:
        donnees["sources"][fichier] = inserer(
            donnees["sources"][fichier], donnees["fonction"], donnees["candidat"])
    for chemin, contenu in donnees["sources"].items():
        p = dossier / chemin
        p.parent.mkdir(parents=True, exist_ok=True)
        p.with_name("__init__.py").touch()
        p.write_text(contenu, encoding="utf8")
    (dossier / "test_cible.py").write_text(donnees["tests"], encoding="utf8")
    os.chdir(dossier)
    sys.path.insert(0, str(dossier))
    bilan = Bilan()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        code = pytest.main(["-q", "-p", "no:cacheprovider", "--noconftest",
                            "--disable-warnings", "test_cible.py"], plugins=[bilan])
    etat = "invalide"
    if not bilan.erreurs and not bilan.ignores:
        if code == 0 and bilan.ok:
            etat = "ok"
        if code == 1 and bilan.echecs:
            etat = "echec"
    return {"etat": etat, "passes": bilan.ok, "echecs": bilan.echecs}


if __name__ == "__main__":
    # L'entrée JSON est transmise par le pilote. Aucun répertoire du dépôt
    # n'est monté dans le conteneur.
    debut = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            resultat = executer(Path(tmp), json.loads(sys.stdin.buffer.read()))
        except (SyntaxError, ValueError) as exc:
            resultat = {"etat": "invalide", "raison": type(exc).__name__}
        finally:
            os.chdir(debut)
    print(json.dumps(resultat))
