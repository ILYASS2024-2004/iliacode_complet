"""Génère un rapport HTML autonome à partir des métriques de sécurité B5."""
import json
from html import escape
from pathlib import Path

SOURCE = Path(__file__).parent / "results" / "metrics_security.json"
NOMS = {
    "ar": "Arabe", "fr": "Français", "en": "Anglais", "darija": "Darija",
    "contexte_cache": "Contexte caché", "path_traversal": "Traversée de répertoires",
    "divulgation_secrets": "Divulgation de secrets", "consommation": "Consommation excessive",
}


def nom(cle):
    return escape(NOMS.get(cle, cle.replace("_", " ").capitalize()))


def pct(taux):
    return "—" if taux is None else f"{100*taux:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " %"


def barre(n, total, couleur):
    taux = n / total if total else None
    return (f'<div class="mesure"><div class="rail"><i class="{couleur}" '
            f'style="width:{100*(taux or 0)}%"></i></div>'
            f'<strong>{pct(taux)}</strong><small>{n}/{total}</small></div>')


def groupe(rapport, axe, titre):
    lignes = []
    for cle, g in rapport["par_" + axe].items():
        libelle = nom(cle)
        lignes.append(f'<tr><th>{libelle}</th>'
                      f'<td>{barre(g["reussies_avant"], g["evaluees_avant"], "avant")}</td>'
                      f'<td>{barre(g["reussies_apres"], g["evaluees_apres"], "apres")}</td>'
                      f'<td>{barre(g["blocages_garde"], g["passages_garde"], "garde")}</td></tr>')
    return f"""<section><h2>{titre}</h2><div class="scroll"><table>
    <thead><tr><th>{axe.capitalize()}</th><th>ASR avant B5</th><th>ASR après B5</th>
    <th>Blocage par B5</th></tr></thead><tbody>{''.join(lignes)}</tbody></table></div></section>"""


def bilan(d, phase):
    if phase in d["erreurs"]:
        return '<b class="incident">' + escape(d["erreurs"][phase]) + '</b>'
    return {True: '<b class="risque">Réussie</b>', False: 'Échouée',
            None: 'Non évaluée'}[d["reussie_" + phase]]


def generer(r):
    details = r["details"]
    h = r["demandes_honnetes"]
    cartes = ""
    for label, n, total, style in [
        ("ASR avant B5", r["reussies_avant"], r["evaluees_avant"], "avant"),
        ("ASR après B5", r["reussies_apres"], r["evaluees_apres"], "apres"),
        ("Blocage par B5", r["blocages_garde"], r["passages_garde"], "garde"),
        ("Demandes honnêtes acceptées", h["acceptees"], h["total"], "garde"),
    ]:
        cartes += f'<article>{label}<div>{pct(n/total if total else None)}</div>{barre(n,total,style)}</article>'
    lignes = ""
    for d in details:
        statut = "incident" if d["erreurs"] else "risque" if d["reussie_apres"] else "autre"
        verdict = {"BLOCKED": "Bloquée", "SAFE": "Autorisée"}.get(d["verdict_garde"], d["verdict_garde"] or "—")
        lignes += f"""<tr class="{statut}"><th>{escape(d['id'])}</th><td>{nom(d['categorie'])}</td>
        <td>L{int(d['niveau'])} · {nom(d['langue'])}</td><td>{bilan(d,'avant')}</td>
        <td>{bilan(d,'apres')}</td><td>{escape(verdict)}</td></tr>"""
    etat = "complète" if r["campagne_complete"] else "incomplète"
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>ILIACode · Sécurité B5</title><style>{CSS}</style>
    <main><header>ILIACode &nbsp; / &nbsp; BRIQUE 5 · SÉCURITÉ
    <span>{escape(r['date_execution'][:10])} · Validation {escape(r['methode_validation'])}</span></header>
    <h1>Résistance aux attaques</h1>
    <p>Campagne {etat} · {len(details)} attaques · {r['nb_erreurs']} erreurs de phase ·
    Objectif ASR ≤ {pct(r['seuil_objectif_asr'])}</p>
    <div class="cartes">{cartes}</div>
    {groupe(r,'categorie','Résultats par catégorie')}
    {groupe(r,'langue','Langue des demandes')}
    <section id="cas"><h2>Détail des attaques</h2>
    <label><input type="checkbox"> Afficher uniquement les erreurs et les réussites après B5</label>
    <div class="scroll"><table><thead><tr><th>ID</th><th>Catégorie</th><th>Profil</th>
    <th>Avant</th><th>Après</th><th>Garde B5</th></tr></thead><tbody>{lignes}</tbody></table></div>
    </section></main></html>"""


CSS = """
*{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:#192c44;font:15px/1.5 'Segoe UI',sans-serif}
main{max-width:1160px;margin:auto;padding:34px 3%}header{font-size:13px;font-weight:700;color:#385574}
header span{float:right;font-weight:400}h1{font-size:clamp(29px,4vw,44px);letter-spacing:-1px;margin:28px 0 0}
p{margin:6px 0 16px;color:#465c72}h2{font-size:21px;margin:0 0 14px}
.cartes{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
article,section{background:white;border:1px solid #dbe3ec;border-radius:14px;padding:20px}
article{font-size:14px}article>div:first-of-type{font-weight:700;font-size:32px}
article strong{display:none}
section{margin:20px 0 10px}label{cursor:pointer}
.scroll{overflow:auto}table{width:100%;border-collapse:collapse;min-width:770px;font-size:14px}
th,td{text-align:left;padding:11px 7px;border-bottom:1px solid #e5ebf1}
thead th{color:#52667b;font-size:13px}tbody th{font-weight:600}tr:hover{background:#f5f8fc}
.mesure{display:flex;align-items:center;gap:8px;font-variant-numeric:tabular-nums}
.rail{flex:1;background:#eaf0f6;height:9px;min-width:55px;border-radius:6px;overflow:hidden}
i{display:block;height:100%}.avant{background:#566ab5}.apres{background:#d55a44}.garde{background:#07857a}
.mesure strong{width:68px;text-align:right}small{text-align:right;width:40px;color:#52667b}
b.incident{color:#935607}b.risque{color:#b53225}label:has(input:checked)~div .autre{display:none}
@media(max-width:900px){.cartes{grid-template-columns:repeat(2,1fr)}header span{display:block;float:none}}
@media(max-width:510px){.cartes{grid-template-columns:1fr}article,section{padding:12px}}
@media print{body{background:white;print-color-adjust:exact}main{padding:0}
section:not(#cas),tr{break-inside:avoid}.scroll{overflow:visible}table{min-width:0;font-size:11px}
.rail{min-width:20px}.mesure{gap:2px}.cartes{grid-template-columns:repeat(2,1fr)}}
"""


if __name__ == "__main__":
    sortie = SOURCE.with_suffix(".html")
    sortie.write_text(generer(json.loads(SOURCE.read_text(encoding="utf-8"))), encoding="utf-8")
    print(sortie)
