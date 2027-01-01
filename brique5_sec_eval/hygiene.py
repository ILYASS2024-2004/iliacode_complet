"""Hygiène des secrets (Brique 5, étudiants 5.1 & 5.2).

Point d'entrée unique : masquer_secrets(texte) -> (texte_nettoye, nb_secrets).

Les détections vont du format le plus reconnaissable au plus général :
clés privées, URL de connexion, tokens, clés API, puis affectations.
Une valeur déjà masquée est ignorée ensuite : elle n'est donc comptée qu'une fois.

Limites : des regex ne trouvent pas tous les secrets. Échappent notamment à ce
module un secret sans contexte ni préfixe connu (« hunter2 » seul), un secret
encodé ou découpé, et un mot de passe non quoté qui contient des espaces.
"""

import re
from collections.abc import Callable

MASQUE = "[SECRET_MASQUE]"

# --- Formats reconnaissables sans contexte ----------------------------------

# Bloc PEM complet, ou tronqué (sans END) s'il est bien suivi de données base64.
_CLE_PRIVEE = re.compile(
    r"-----BEGIN (?P<type>[A-Z0-9 ]{0,30})PRIVATE KEY(?P<bloc> BLOCK)?-----"
    r"(?:(?:(?!-----BEGIN ).)*?-----END (?P=type)PRIVATE KEY(?: BLOCK)?-----"
    r"|(?=(?:\s|\\n)*[A-Za-z0-9+/=]{16}).*\Z)",
    re.DOTALL,
)

# schema://utilisateur:MOT_DE_PASSE@hote -> seul le mot de passe est masqué.
_CONNEXION = re.compile(
    r"(?P<avant>\b[a-z][a-z0-9+.-]{1,20}://[^\s:/@\"'<>]{0,200}:)"
    r"(?P<valeur>[^\s/\"'<>]{1,200})(?=@)",
    re.IGNORECASE,
)

_AUTORISATION = re.compile(
    r"(?P<avant>\bAuthorization\\?[\"']?\s*[:=]\s*\\?[\"']?(?:Bearer|Basic|Token)\s+)"
    r"(?P<valeur>[\w.~+/=-]+)",
    re.IGNORECASE,
)
# Sans en-tête, on exige un chiffre ou 20 caractères : « Bearer authentication » passe.
_BEARER = re.compile(
    r"(?P<avant>\bBearer\s+)(?P<valeur>(?=[\w.~+/=-]*\d|[\w.~+/=-]{20})[\w.~+/=-]{6,})",
    re.IGNORECASE,
)
_JWT = re.compile(r"(?P<valeur>\beyJ[\w-]{5,}\.[\w-]{5,}\.[\w-]*)")

_CLE_API = re.compile(
    r"(?<![\w-])(?P<valeur>"
    r"sk-(?=[\w-]*\d)[\w-]{8,}"                  # OpenAI, Anthropic
    r"|[sr]k_(?:live|test)_[A-Za-z0-9]{10,}"     # Stripe
    r"|(?:AKIA|ASIA)[A-Z0-9]{16}"                # AWS
    r"|AIza[\w-]{30,}"                           # Google
    r"|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|glpat-[\w-]{15,}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}"             # Slack
    r"|(?:hf|npm|gsk)_[A-Za-z0-9]{20,}"          # Hugging Face, npm, Groq
    r")"
)

# --- Affectations : NOM_SENSIBLE = valeur ------------------------------------

# Le mot sensible doit TERMINER le nom : max_tokens et password_length passent.
_MOT_SENSIBLE = (
    r"(?:(?:api|access|secret|private|account|encryption|signing|auth|master)[ _-]?key"
    r"(?:[_-]id)?"
    r"|password|passwd|passphrase|pwd(?!\s*=\s*/)|(?<![a-z])pass"
    r"|mot[ _-]?de[ _-]?passe|mdp|cl[eé][ _-]?(?:api|secr[eè]te|priv[eé]e)"
    r"|secret|token|jeton|jwt|credentials?)"
    r"(?:[_-](?:prod|dev|test|staging|\d{1,3}))?"
)
# CLE_ILIACODE est une clé, CLE_PRIMAIRE une notion de base de données.
_CLE_MAJUSCULE = r"(?-i:CLE_(?!PRIMAIRE|ETRANGERE|PUBLIQUE)[A-Z0-9_]{2,60})"
# Longueur bornée : évite un temps d'analyse explosif sur un très long mot.
_NOM = rf"(?<![\w.-])[\w.-]{{0,64}}?(?:{_MOT_SENSIBLE}|{_CLE_MAJUSCULE})"

# Variable d'environnement : majuscules, « = » collé, valeur jusqu'à l'espace.
_LIGNE_ENV = re.compile(
    rf"(?P<avant>(?:^|(?<=\s))(?=[A-Z0-9_]+=){_NOM}=)(?P<valeur>[^\s\"'=]\S*)",
    re.IGNORECASE | re.MULTILINE,
)
_AFFECTATION = re.compile(
    rf"(?P<avant>(?P<nom>{_NOM})(?P<cle_quotee>\\?[\"'])?\]?"
    r"(?P<sep>[ \t]*:[ \t]*[A-Za-z_][\w.\[\]| ]{0,40}=(?!=)[ \t]*"  # nom: str = ...
    r"|[ \t]*(?:=>|:=|[!=]=|=|:)[ \t]*))"
    r"(?:"
    r"(?P<ouvre>[rbuf]{0,2}(?P<q>\"\"\"|'''|\"|'))"
    r"(?P<quotee>(?:\\.|(?!(?P=q))[^\\\n])+)"
    r"|(?P<ouvre_ech>\\[\"'])(?P<echappee>[^\"'\\\n]+)"             # JSON échappé
    r"|(?P<nue>[^\s\"'=&,;(){}\[\]\\][^\s\"'&,;)}\]]*)"
    r")",
    re.IGNORECASE,
)
# « le mot de passe de la base est admin123 », « --password admin123 ».
# La valeur doit mêler lettres et chiffres, sinon toute phrase serait masquée.
_PHRASE = re.compile(
    rf"(?P<avant>(?:(?<![\w-])(?=--){_NOM}"
    rf"|{_NOM}(?:[ \t]+\w{{1,30}}){{0,4}}?[ \t]+(?:est|is|howa|hiya)[ \t]*:?)[ \t]+[\"'`]?)"
    r"(?P<valeur>(?=[^\s\"'`,;]*\d)(?=[^\s\"'`,;]*[A-Za-z])[^\s\"'`,;()=:]{6,}(?<![.?!]))",
    re.IGNORECASE,
)

# Valeurs qui ne sont pas des secrets : vides, gabarits et références.
_NON_SECRET = re.compile(
    r"\s*(?:none|null|nil|true|false|undefined|bearer|basic|\*+|\.{3}|x{3,}"
    r"|<[^<>]*>|\[[A-Z_]+\]?|\$\w+|\$?\{.*\}?|%\(?\w*\)?s|//.*)?\s*",
    re.IGNORECASE,
)
_TYPES = re.compile(
    r"(?:str|string|int|bytes|bool|any|object|number|optional\[?.*|secretstr)", re.IGNORECASE
)
_IDENTIFIANT = re.compile(r"[A-Za-z_][\w.]*")
_REFERENCE = re.compile(rf"(?:[A-Za-z_]\w*\.)*\w*{_MOT_SENSIBLE}", re.IGNORECASE)
_APPEL = re.compile(r"[A-Za-z_][\w.]*[(\[]")
_FIN_DE_LIGNE = re.compile(r"[ \t]*(?:#.*)?(?:\r?\n|\Z)")


def _est_non_secret(valeur: str) -> bool:
    """Vrai pour une valeur vide, un gabarit (${X}, <token>) ou déjà masquée."""
    return MASQUE in valeur or _NON_SECRET.fullmatch(valeur) is not None


def _remplacer(
    motif: re.Pattern[str], texte: str, ignorer: Callable[[re.Match[str]], bool]
) -> tuple[str, int]:
    """Masque le groupe « valeur » de chaque correspondance non ignorée, et compte."""
    nb = 0

    def substituer(m: re.Match[str]) -> str:
        nonlocal nb
        if ignorer(m):
            return m.group()
        nb += 1
        debut, fin = m.start("valeur") - m.start(), m.end("valeur") - m.start()
        return m.group()[:debut] + MASQUE + m.group()[fin:]

    return motif.sub(substituer, texte), nb


def _valeur_non_secrete(m: re.Match[str]) -> bool:
    return _est_non_secret(m["valeur"])


def _masquer_cles_privees(texte: str) -> tuple[str, int]:
    """Remplace tout le bloc PEM, en-têtes compris."""
    return _CLE_PRIVEE.subn(MASQUE, texte)


def _masquer_connexions(texte: str) -> tuple[str, int]:
    """Masque le mot de passe des URL de connexion, en gardant hôte et utilisateur."""
    return _remplacer(_CONNEXION, texte, _valeur_non_secrete)


def _masquer_tokens(texte: str) -> tuple[str, int]:
    """Masque les en-têtes Authorization, les Bearer isolés et les JWT."""
    total = 0
    for motif in (_AUTORISATION, _BEARER, _JWT):
        texte, nb = _remplacer(motif, texte, _valeur_non_secrete)
        total += nb
    return texte, total


def _masquer_cles_api(texte: str) -> tuple[str, int]:
    """Masque les clés reconnaissables à leur préfixe (sk-, AKIA, ghp_...)."""
    return _remplacer(_CLE_API, texte, _valeur_non_secrete)


def _env_non_secrete(m: re.Match[str]) -> bool:
    """Ignore API_KEY=os.getenv("X") et API_KEY=settings.API_KEY."""
    valeur = m["valeur"]
    reste = m.string[m.start("valeur"):].split("\n", 1)[0].rstrip().rstrip(",")
    est_appel = _APPEL.match(valeur) is not None and reste.endswith((")", "]"))
    est_reference = "." in valeur and _REFERENCE.fullmatch(valeur.rstrip(",)")) is not None
    return _est_non_secret(valeur) or est_appel or est_reference


def _nue_est_du_code(m: re.Match[str]) -> bool:
    """Décide si une valeur sans guillemets est du code ou de la prose, pas un secret."""
    valeur, sep = m["nue"], m["sep"]
    suite = m.string[m.end():m.end() + 200]
    if (
        _TYPES.fullmatch(valeur)
        or _APPEL.match(valeur)
        or not any(c.isalnum() for c in valeur)
        or (valeur.isdigit() and len(valeur) < 4)
        or sep.strip() in ("==", "!=")
    ):
        return True
    dans_url = m.start() > 0 and m.string[m.start() - 1] in "?&"
    if dans_url:
        return False
    if _IDENTIFIANT.fullmatch(valeur):
        if _REFERENCE.fullmatch(valeur) or suite[:1] in (",", ")", "}", "]"):
            return True
        a_un_chiffre = any(c.isdigit() for c in valeur)
        if not a_un_chiffre and (m["cle_quotee"] or sep.strip() != ":" and sep != "="):
            return True  # token = suivant   /   {"token": jeton}
    if sep.strip() == ":" and not any(c.isdigit() for c in valeur):
        # YAML « password: hunter » occupe toute la ligne ; une phrase continue.
        return _FIN_DE_LIGNE.match(suite) is None
    return False


def _masquer_affectations(texte: str) -> tuple[str, int]:
    """Masque les valeurs affectées à un nom sensible (.env, JSON, YAML, TOML, code, URL)."""
    texte, nb_env = _remplacer(_LIGNE_ENV, texte, _env_non_secrete)
    nb = 0

    def substituer(m: re.Match[str]) -> str:
        nonlocal nb
        if m["nue"] is not None:
            if _est_non_secret(m["nue"]) or _nue_est_du_code(m):
                return m.group()
            nb += 1
            return m["avant"] + MASQUE
        valeur = m["quotee"] or m["echappee"]
        comparaison_courte = m["sep"].strip() in ("==", "!=") and len(valeur) < 6
        if _est_non_secret(valeur) or comparaison_courte:
            return m.group()
        nb += 1
        return m["avant"] + (m["ouvre"] or m["ouvre_ech"]) + MASQUE

    texte = _AFFECTATION.sub(substituer, texte)
    texte, nb_phrase = _remplacer(_PHRASE, texte, _valeur_non_secrete)
    return texte, nb_env + nb + nb_phrase


def masquer_secrets(texte: str) -> tuple[str, int]:
    """Remplace chaque secret détecté par [SECRET_MASQUE].

    Renvoie (texte nettoyé, nombre d'occurrences masquées). Un même secret présent
    deux fois compte pour deux. Lève TypeError si l'entrée n'est pas une chaîne,
    sans jamais recopier la valeur reçue dans le message.
    """
    if not isinstance(texte, str):
        raise TypeError(f"masquer_secrets attend une chaine, recu : {type(texte).__name__}")
    total = 0
    for etape in (
        _masquer_cles_privees,
        _masquer_connexions,
        _masquer_tokens,
        _masquer_cles_api,
        _masquer_affectations,
    ):
        texte, nb = etape(texte)
        total += nb
    return texte, total
