from functools import lru_cache
from transformers import AutoTokenizer
from html import escape
import json


# ==========================================
# 1. CONFIGURATION
# ==========================================

MAX_TOKENS = 8192
RESERVE_REPONSE = 1024
MAX_RESUME = 250
NB_ECHANGES = 2
MAX_PASSAGES = 3
MAX_TOURS = 5                 # guide (le cours dit 4)
TOKENS_PAR_TOUR = 500
MAX_RESULTAT_OUTIL = 400      # marge sous les 450 du cours

MODELE = "Qwen/Qwen2.5-Coder-7B-Instruct"


# ==========================================
# 2. TOKENIZER
# ==========================================

@lru_cache(maxsize=1)
def obtenir_tokenizer():
    return AutoTokenizer.from_pretrained(MODELE)


def compter_tokens(texte):

    return len(
        obtenir_tokenizer().encode(
            texte,
            add_special_tokens=False
        )
    )


# ==========================================
# 3. NEUTRALISATION
# ==========================================

def neutraliser(texte):

    return (
        str(texte)
        .replace("<|", "< |")
        .replace("|>", "| >")
    )


def neutraliser_bloc(texte):

    return escape(
        neutraliser(texte),
        quote=False
    )


# ==========================================
# 4. PREPARATION DES PASSAGES RAG
# ==========================================

def formater_passages(passages):

    blocs = []

    for i, passage in enumerate(passages, start=1):

        debut, fin = passage["lignes"]

        source = escape(
            neutraliser(
                f"{passage['source']}:{debut}-{fin}"
            ),
            quote=True
        )

        contenu = neutraliser_bloc(passage["texte"])

        blocs.append(
            f'<passage numero="{i}" source="{source}">\n'
            f"{contenu}\n"
            f"</passage>"
        )

    return "\n\n".join(blocs)


# ==========================================
# 5. PREPARATION DES OBSERVATIONS
# ==========================================

def formater_observations(observations, nb_passages):

    messages = []

    for i, tour in enumerate(
        observations,
        start=nb_passages + 1
    ):

        appel = tour["appel"]
        observation = tour["observation"]

        # Transformer l'appel en JSON
        if isinstance(appel, dict):

            appel = json.dumps(
                appel,
                ensure_ascii=False
            )

        statut = neutraliser_bloc(
            observation["statut"]
        )

        # On garde la FIN du résultat (bilan de pytest)
        resultat = escape(
            garder_fin(
                neutraliser(observation["resultat"]),
                MAX_RESULTAT_OUTIL
            ),
            quote=False
        )

        # Les sources sont facultatives
        sources = observation.get("sources", [])

        source = escape(
            neutraliser(", ".join(sources)),
            quote=True
        )

        # Message assistant : appel de l'outil
        messages.append({
            "role": "assistant",
            "content": neutraliser(appel)
        })

        # Message user : résultat de l'outil
        messages.append({
            "role": "user",
            "content": (
                f'<observation numero="{i}" '
                f'source="{source}">\n'
                f"Statut : {statut}\n"
                f"{resultat}\n"
                f"</observation>"
            )
        })

    return messages


# ==========================================
# 6. CONSTRUCTION DES MESSAGES
# ==========================================

def construire_messages(
    system,
    resume_memoire,
    passages,
    historique,
    question,
    observations=None
):

    # Zone 1 : prompt système
    messages = [
        {
            "role": "system",
            "content": system
        }
    ]

    blocs = []

    # Zone 2 : résumé mémoire
    if resume_memoire:

        blocs.append(
            "[RÉSUMÉ DE LA CONVERSATION]\n"
            + neutraliser(resume_memoire)
        )

    # Zone 3 : passages RAG autorisés
    if passages:

        blocs.append(
            "[PASSAGES RAG AUTORISÉS]\n"
            + formater_passages(passages)
        )

    # Regrouper le résumé et le RAG
    if blocs:

        messages.append({
            "role": "user",
            "content": "\n\n".join(blocs)
        })

    # Zone 4 : historique récent
    for message in historique:

        messages.append({
            "role": message["role"],
            "content": neutraliser(
                message["content"]
            )
        })

    # Zone 5 : nouvelle question
    messages.append({
        "role": "user",
        "content": (
            "<question>\n"
            + neutraliser_bloc(question)
            + "\n</question>"
        )
    })

    # Zone 6 : appels et observations
    messages.extend(
        formater_observations(
            observations or [],
            len(passages)
        )
    )

    return messages


# ==========================================
# 7. GABARIT CHATML AUTOMATIQUE
# ==========================================

def construire_gabarit(messages):

    return obtenir_tokenizer().apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )


# ==========================================
# 8. CALCUL DU BUDGET
# ==========================================

def calculer_budget(
    system,
    resume_memoire,
    passages,
    historique,
    question,
    observations=None
):

    observations = observations or []

    messages = construire_messages(
        system,
        resume_memoire,
        passages,
        historique,
        question,
        observations
    )

    # Comptage de la fenêtre complète avec ChatML
    gabarit = construire_gabarit(messages)

    entree = compter_tokens(gabarit)

    messages_observations = formater_observations(
        observations,
        len(passages)
    )

    # Comptage indicatif par zone
    return {

        "systeme": compter_tokens(system),

        "resume": compter_tokens(
            neutraliser(resume_memoire)
        ),

        "rag": compter_tokens(
            formater_passages(passages)
        ),

        "historique": sum(
            compter_tokens(
                neutraliser(message["content"])
            )
            for message in historique
        ),

        "question": compter_tokens(
            neutraliser_bloc(question)
        ),

        "observations": sum(
            compter_tokens(message["content"])
            for message in messages_observations
        ),

        "entree": entree,

        "reserve_reponse": RESERVE_REPONSE,

        "total": entree + RESERVE_REPONSE
    }


# ==========================================
# 9. TRONCATURE
# ==========================================

def tronquer_texte(texte, limite):

    if limite <= 0:
        return ""

    tokenizer = obtenir_tokenizer()

    tokens = tokenizer.encode(
        texte,
        add_special_tokens=False
    )

    if len(tokens) <= limite:
        return texte

    tokens = tokens[:limite]

    resultat = tokenizer.decode(
        tokens,
        skip_special_tokens=False
    ).rstrip()

    # Vérifier la taille après décodage
    while compter_tokens(resultat) > limite:

        tokens = tokens[:-1]

        resultat = tokenizer.decode(
            tokens,
            skip_special_tokens=False
        ).rstrip()

    return resultat


def garder_fin(texte, limite):

    tokenizer = obtenir_tokenizer()

    tokens = tokenizer.encode(
        texte,
        add_special_tokens=False
    )

    if len(tokens) <= limite:
        return texte

    return tokenizer.decode(
        tokens[-limite:],
        skip_special_tokens=False
    )


# ==========================================
# 10. MEMOIRE DE LA CONVERSATION
# ==========================================

def verifier_historique(historique):

    if len(historique) % 2 != 0:
        raise ValueError("Historique incomplet.")

    for i, message in enumerate(historique):

        role_attendu = "user" if i % 2 == 0 else "assistant"

        if message["role"] != role_attendu:
            raise ValueError("Historique mal structuré.")


def resumer_simple(messages):
    """Résumé provisoire, en attendant memory_manager.py (B6).

    Garde le début de chaque ancienne question,
    la plus récente en premier.
    """

    questions = [
        message["content"][:200]
        for message in messages
        if message["role"] == "user"
    ]

    return "\n".join(
        f"- Question précédente : {question}"
        for question in reversed(questions)
    )


def preparer_memoire(resume_memoire, historique):
    """2 échanges ou moins : on les garde tels quels.
    Plus de 2 : résumé des anciens + 2 derniers bruts.
    """

    verifier_historique(historique)

    taille_brute = NB_ECHANGES * 2

    if len(historique) <= taille_brute:
        return "", list(historique)

    anciens = historique[:-taille_brute]
    recents = historique[-taille_brute:]

    resume = resume_memoire or resumer_simple(anciens)

    resume = tronquer_texte(
        neutraliser_bloc(resume),
        MAX_RESUME
    )

    return resume, list(recents)


# ==========================================
# 11. FONCTION PRINCIPALE
# ==========================================

def assembler_fenetre(
    system,
    resume_memoire,
    passages,
    historique,
    question,
    max_tokens=MAX_TOKENS,
    observations=None,
    max_tours=MAX_TOURS
):
    """historique : TOUTE la conversation, pas seulement
    les 2 derniers échanges.
    """

    if not RESERVE_REPONSE < max_tokens <= MAX_TOKENS:
        raise ValueError("Taille de fenêtre invalide.")

    observations = list(observations or [])

    resume_memoire, historique = preparer_memoire(
        resume_memoire,
        list(historique)
    )

    # Les 3 passages les plus pertinents (nouvelle liste)
    passages = sorted(
        passages,
        key=lambda passage: passage["score_rrf"],
        reverse=True
    )[:MAX_PASSAGES]

    # Place réservée aux tours d'outils
    limite = max_tokens - max_tours * TOKENS_PAR_TOUR

    # La coupe ne dépend pas des observations :
    # elle reste identique à chaque tour ReAct
    while calculer_budget(
        system,
        resume_memoire,
        passages,
        historique,
        question
    )["total"] > limite:

        if resume_memoire:

            taille = compter_tokens(resume_memoire)

            nouveau = tronquer_texte(
                resume_memoire,
                max(0, taille - 50)
            )

            resume_memoire = (
                nouveau if nouveau != resume_memoire else ""
            )

        elif historique:
            del historique[:2]

        elif passages:
            passages.pop()

        else:
            raise ValueError(
                "Impossible de respecter la fenêtre de contexte."
            )

    budget = calculer_budget(
        system,
        resume_memoire,
        passages,
        historique,
        question,
        observations
    )

    if budget["total"] > max_tokens:
        raise ValueError("Budget dépassé pendant la boucle ReAct.")

    return construire_messages(
        system,
        resume_memoire,
        passages,
        historique,
        question,
        observations
    )