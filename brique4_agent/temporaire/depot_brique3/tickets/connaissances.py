"""Base de connaissances du support : recherche, fraîcheur et utilité des articles."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import date
from typing import Iterable, Mapping


AGE_MAX_ARTICLE_JOURS = 180
MOTS_VIDES = frozenset(
    {"les", "des", "une", "pour", "dans", "avec", "sur", "est", "pas", "the", "and", "for", "how", "mon", "que"}
)


def extraire_mots_cles(texte: str) -> list[str]:
    """Retourne les mots utiles, sans accents, dans l'ordre d'apparition.

    EN: Extract keywords from a question.
    Darija: njebdo l-kalimat l-mohimma (الكلمات المهمة).
    """
    sans_accent = "".join(
        c for c in unicodedata.normalize("NFD", texte.casefold()) if not unicodedata.combining(c)
    )
    mots = re.findall(r"\w{3,}", sans_accent)
    return list(dict.fromkeys(mot for mot in mots if mot not in MOTS_VIDES))


def rechercher_articles(question: str, articles: Mapping[str, str], maximum: int = 3) -> list[str]:
    """Classe les articles selon le nombre de mots partagés avec la question.

    EN: Search help articles matching a question.
    Darija: n9elbo 3la article li yjaweb (نقلبو على مقال).
    """
    cherches = set(extraire_mots_cles(question))
    scores = {
        code: len(cherches.intersection(extraire_mots_cles(titre))) for code, titre in articles.items()
    }
    trouves = sorted((code for code in scores if scores[code]), key=lambda code: (-scores[code], code))
    return trouves[:maximum]


def article_a_revoir(derniere_revision: date, jour: date) -> bool:
    """Indique si un article n'a pas été relu depuis plus de 180 jours.

    EN: Tell whether a help article is out of date.
    Darija: wach l-article 9dam (واش المقال قدام).
    """
    return (jour - derniere_revision).days > AGE_MAX_ARTICLE_JOURS


def calculer_utilite_article(votes_oui: int, votes_non: int) -> float | None:
    """Retourne le pourcentage de votes utiles ; None avant cinq votes.

    EN: Compute the helpfulness score of an article.
    Darija: wach l-article nfe3 n-nas (واش المقال نفع الناس).
    """
    if votes_oui < 0 or votes_non < 0:
        raise ValueError("nombre de votes négatif")
    total = votes_oui + votes_non
    return round(votes_oui / total * 100, 1) if total >= 5 else None


def sujets_sans_article(
    categories_tickets: Iterable[str],
    categories_couvertes: Iterable[str],
    minimum: int = 3,
) -> list[str]:
    """Liste les catégories fréquentes qui n'ont aucun article.

    EN: Find frequent topics missing from the knowledge base.
    Darija: mawadi3 kay3awdo w ma 3ndhomch article (مواضيع بلا مقال).
    """
    couvertes, compte = set(categories_couvertes), Counter(categories_tickets)
    return sorted(nom for nom, total in compte.items() if total >= minimum and nom not in couvertes)
