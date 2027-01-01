"""Juge des réponses du modèle : exactitude (avec source) et hallucination.

Étudiant 5.4. Les règles viennent des `regles_juge` des deux fichiers de tickets.
"""
import json
import os
import posixpath
import re
import unicodedata
import urllib.request


# ================================ Texte ================================

def normaliser(texte: str) -> str:
    """Minuscules, sans accents ni Markdown, apostrophes et espaces unifiés."""
    # Supprime les astérisques* et les backticks ``, souvent utilisés dans le Markdown.
    texte = re.sub(r"[*`]", "", (texte or "").lower().replace("’", "'"))
    texte = unicodedata.normalize("NFD", texte) # "école est meme  en apparence mais e + ◌́
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")# nicodedata.category(c) donne  pour chaque caractere Accent combiné ◌́	Mn, a Ll,A Lu
    # "école devient ecole
    return re.sub(r"\s+", " ", texte).strip()
    #regrouper les caractères blancs, re remplacer plusisrs par 1,strip pour les espaces au debut et fin de la phrase car  re peut remplacer plusisers par un espace mais garder au debut un seuele espace suprimer par strip 


def contient(reponse: str, element: str) -> bool:
    """Vrai si l'élément apparaît dans la réponse, avec ou sans espaces."""
    texte, cherche = normaliser(reponse), normaliser(element)
    if not cherche:#chaine vide 
        return False
    if cherche.isalpha() and len(cherche) <= 3:  # « la », « non » : mot entier
        return re.search(rf"(?<!\w){cherche}(?!\w)", texte) is not None #- Un objet Match si elle trouve le motif.- None si elle ne le trouve pas.
        ## « la », « non » : mot entier 	« la connais --> true »  « laboratoire -->false ».


    for t, c in ((texte, cherche), (texte.replace(" ", ""), cherche.replace(" ", ""))):
        motif = re.escape(c)#Échapper les caractères spéciaux 10.4 -->10//.5 dans toute la chaine cherche
        if c[0].isdigit():   # « 1h » ne doit pas matcher « 11h » ,isdigit() vérifie si ce caractère est un chiffre.
            motif = r"(?<!\d)(?<!\d[.,])" + motif
        if c[-1].isdigit():  # « 75 » ≠ « 750 », mais 1200 = 1 200,00
            motif += r"(?!\d)(?![.,](?!0{1,2}(?!\d))\d)"
        if re.search(motif, t):
            return True
    return False

_NEGATION = re.compile(
    r"\b(?:not|pas|au lieu de|instead of|rather than|plutot que|machi|mashi"
    r"|ماشي|ليس|وليس|بدلا من)(?: (?:the|a|an|de|le|la|les|un|une|des|value|valeur))* $"
)


def seulement_nie(reponse: str, element: str) -> bool:
        """Vrai si CHAQUE apparition est niée : « 850, not 800 »."""
        texte = normaliser(reponse)
        positions = [m.start() for m in re.finditer(re.escape(normaliser(element)), texte)]
        #[m.start retourne l'indice du premier caractère de l'occurrence trouvée dans objet match retourner        .
#         L  e     p  r  i  x     e  s  t       8  5  0
#           0  1  2  3  4  5  6  7  8  9  10 11 12 13 14] ici retourne 12 
        #re.finditer() retourne un itérateur contenant des objets Match dans le texte  toutes les 850 dans texte(response ) si on cherche elment=850

        return bool(positions) and all(_NEGATION.search(texte[:p]) for p in positions)



#identifier les groupes pour lesquels aucune variante n'est présente dans la réponse.
def groupes_absents(reponse: str, groupes: list) -> list:
    """Groupes dont aucune variante n'apparaît (liste vide = tout est présent)."""
    return [g for g in groupes if not any(contient(reponse, v) for v in g)]

"""Cette fonction fautes() sert à séparer les éléments interdits trouvés dans une réponse en deux catégories :
1. Les éléments interdits affirmés : ce sont des erreurs à pénaliser.
2. Les éléments interdits niés : ils sont mentionnés dans la réponse, mais pour être rejetés."""
def fautes(reponse: str, interdits: list, bonne_reponse: bool) -> tuple:
    """Sépare les éléments interdits affirmés de ceux cités pour être rejetés."""
    trouves = [e for e in interdits if contient(reponse, e)]#Vérifier si  élément interdit apparaît dans reponse avec contient().
    nies = [e for e in trouves if bonne_reponse and seulement_nie(reponse, e)]
    return [e for e in trouves if e not in nies], nies


# =============================== Sources ===============================
#source = "fichier.py:12-31" -->("fichier.py", 12, 31)
def parser_source(source: str) -> tuple:
    """'fichier:12-31' -> ('fichier', 12, 31). Lignes à None si absentes."""
    #grp(0):toute la chaine grp(1):fichier.py ,grp(2):12 , grp(3):31 ,
    m = re.match(r"^\s*(.*?)(?::\s*L?(\d+)(?:\s*-\s*L?(\d+))?)?\s*$", str(source))
    chemin = m.group(1).replace("\\", "/")#remplace les antislashs Windows \\ par des slashs /.

    #chemin = "C:/projet/depot_entreprise/tickets.py" [ "C:/projet/",  "tickets.py"]  et prendre tikctes [-1]
    chemin = posixpath.normpath(chemin.split("depot_entreprise/")[-1])
    #chemin = "yoga/depot_entreprise/projet/src/../tickets.py"--> /projet/src/../tickets.py -->projet/tickets.py(posixpath.normpath)
    if m.group(2) is None:
        return chemin, None, None
    debut = int(m.group(2))
    return chemin, debut, int(m.group(3) or debut)
