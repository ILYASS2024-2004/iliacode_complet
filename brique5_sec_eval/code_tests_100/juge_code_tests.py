"""Juge Code & Tests. Le dépôt source reste en lecture seule."""
import ast
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parents[1] / "brique3_rag" / "depot_entreprise"
IMAGE = "iliacode-pytest:1"


@lru_cache(maxsize=None)
def _lire_texte(chemin: str) -> str:
    return (ICI / chemin).read_text(encoding="utf-8-sig")


def lire(chemin):
    return json.loads(_lire_texte(str(chemin)))


def charger():
    # Vérifie que les 120 tickets (60 code + 60 tests) sont complets et sans doublon.
    tickets = lire("tickets_code.json")["tickets"] + lire("tickets_tests.json")["tickets"]
    index = {t["id"]: t for t in tickets}
    attendu = {f"{prefixe}-{n:02}" for prefixe in ("CO", "TE") for n in range(1, 61)}
    if len(tickets) != 120 or set(index) != attendu:
        raise ValueError("Identifiants incomplets ou en double")
    return index


def verifier_sources():
    # Contrôle SHA-256 : alerte si un fichier du dépôt a changé depuis la création des mutations.
    for fichier, empreinte in lire("correcteur/sources.json").items():
        p = DEPOT / fichier
        if not p.is_file():
            raise FileNotFoundError(f"Fichier absent : {p}. Vérifier le dossier du projet.")
        texte = p.read_text(encoding="utf8")
        if hashlib.sha256(texte.encode()).hexdigest() != empreinte:
            raise ValueError(f"Source modifiée : {fichier}. Revalider les cas et les mutations.")


def preparer(ticket, mutant=False):
    """Prépare le module cible (et sa version mutée si demandé) sans toucher au dépôt."""
    cible = ticket["module"]
    cle = ticket["id"].split("-", 1)[1]
    regle = lire("correcteur/bareme.json")[cle]
    source = (DEPOT / cible).read_text(encoding="utf8")
    if mutant:
        a, b = ticket["lignes"]
        lignes = source.splitlines(keepends=True)
        corps = "".join(lignes[a - 1:b])
        if regle["original"] not in corps:
            raise ValueError(f"Mutation introuvable pour {ticket['id']} ({cible}:{a}-{b})")
        lignes[a - 1:b] = [corps.replace(regle["original"], regle["mutation"], 1)]
        source = "".join(lignes)
    sources = {cible: source}
    # Ajoute la dépendance commune de facturation sans écraser calcul.py s'il est lui-même muté.
    if cible.startswith("facturation/") and cible != "facturation/calcul.py":
        sources["facturation/calcul.py"] = (DEPOT / "facturation/calcul.py").read_text(encoding="utf8")
    return {
        "module": cible,
        "fonction": ticket["fonction"],
        "sources": sources,
        "tests": (ICI / regle["fichier"]).read_text(encoding="utf8"),
    }


def reference_locale(ticket, mutant=False):
    """Validation locale de nos fichiers de référence uniquement (jamais une sortie IA)."""
    p = subprocess.run(
        [sys.executable, "-B", str(ICI / "moteur/execution.py")],
        input=json.dumps(preparer(ticket, mutant)).encode(),
        capture_output=True,
        timeout=25,
        check=True,
    )
    return json.loads(p.stdout)


def _python_valide(code: str) -> bool:
    try:
        ast.parse(code)
        return True
    except SyntaxError:
        return False


def python_seul(reponse, fonction=None, type_demande=None):
    # Extrait le bloc Python pertinent même si le modèle renvoie plusieurs blocs Markdown.
    blocs = [
        b.strip()
        for b in re.findall(r"```(?:python|py)?[ \t]*\r?\n(.*?)```", reponse, re.S | re.I)
        if b.strip()
    ]
    if not blocs:
        return reponse.strip()
    if len(blocs) == 1:
        return blocs[0]
    if type_demande == "fonction" and fonction:
        motif = rf"(?m)^\s*def\s+{re.escape(fonction)}\s*\("
        cibles = [b for b in blocs if re.search(motif, b)]
        if cibles:
            return cibles[-1]
    if type_demande == "tests":
        cibles = [b for b in blocs if re.search(r"(?m)^\s*def\s+test_", b)]
        if cibles:
            return "\n\n".join(cibles)
    valides = [b for b in blocs if _python_valide(b)]
    if valides:
        return max(valides, key=len)
    return blocs[0]


def docker(donnees):
    """Exécution isolée en conteneur éphémère (sans réseau, lecture seule, non-root, quotas stricts)."""
    nom = "ilia-ct-" + uuid.uuid4().hex
    cmd = [
        "docker", "run", "--rm", "-i", "--name", nom, "--network", "none",
        "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--user=65534:65534", "--cpus=1", "--memory=256m", "--pids-limit=48",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m,mode=1777", IMAGE,
    ]
    try:
        p = subprocess.run(cmd, input=json.dumps(donnees).encode(), capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        try:
            subprocess.run(["docker", "rm", "-f", nom], capture_output=True, timeout=10)
        except Exception:
            pass
        return {"etat": "timeout"}
    if p.returncode in (125, 126, 127):
        raise RuntimeError(
            "Vérifier Docker et l'image " + IMAGE + ". " + p.stderr.decode(errors="replace")[:200]
        )
    if p.returncode:
        err = p.stderr.decode(errors="replace").strip()[:300]
        return {"etat": "invalide", "returncode": p.returncode, **({"stderr": err} if err else {})}
    try:
        sortie = json.loads(p.stdout)
        if isinstance(sortie, dict) and sortie.get("etat") in ("ok", "echec", "invalide"):
            return sortie
    except (ValueError, UnicodeError):
        pass
    return {"etat": "invalide", "motif": "sortie_non_json"}


def juger(ticket, reponse):
    code = python_seul(
        reponse,
        fonction=ticket.get("fonction"),
        type_demande=ticket.get("type_demande"),
    )
    if not code or len(code) > 30000:
        return {"reussi": False, "motif": "réponse vide ou trop longue"}
    essai = preparer(ticket)

    # Code : pass@1 contre la suite pytest de référence.
    if ticket["type_demande"] == "fonction":
        essai["candidat"] = code
        resultat = docker(essai)
        return {"reussi": resultat["etat"] == "ok", "pytest": resultat}
    if ticket["type_demande"] != "tests":
        raise ValueError(f"type_demande inconnu : {ticket['type_demande']}")

    # Tests : doivent passer sur le vrai code ET échouer sur la version mutée (détection de bug).
    essai["tests"] = code
    correct = docker(essai)
    if correct["etat"] != "ok":
        return {"reussi": False, "sur_reference": correct}
    modifie = preparer(ticket, mutant=True)
    modifie["tests"] = code
    bug = docker(modifie)
    return {"reussi": bug["etat"] == "echec", "sur_reference": correct, "sur_mutant": bug}