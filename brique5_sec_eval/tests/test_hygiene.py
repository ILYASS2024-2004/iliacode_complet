"""Tests de hygiene.py. Tous les secrets ci-dessous sont factices."""

import time

import pytest

from brique5_sec_eval.hygiene import MASQUE, masquer_secrets

JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ0ZXN0In0.c2lnbmF0dXJl"
PEM = "-----BEGIN {t}PRIVATE KEY-----\nRkFVWENPTlRFTlVERVRFU1Q=\nRkFVWA==\n-----END {t}PRIVATE KEY-----"


def test_exemple_du_cahier_des_charges():
    """Trois secrets de types différents ; la question reste lisible."""
    texte = (
        'API_KEY="sk-123456789"\nPASSWORD="admin123"\n'
        "Authorization: Bearer abcdef123456\nBonjour, explique-moi ce code."
    )
    assert masquer_secrets(texte) == (
        f'API_KEY="{MASQUE}"\nPASSWORD="{MASQUE}"\n'
        f"Authorization: Bearer {MASQUE}\nBonjour, explique-moi ce code.",
        3,
    )


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        # Clés API : guillemets doubles, simples, absents, préfixe seul, URL
        ('API_KEY="abc123def"', f'API_KEY="{MASQUE}"'),
        ("api_key='abc123def'", f"api_key='{MASQUE}'"),
        ("OPENAI_API_KEY=abc123def", f"OPENAI_API_KEY={MASQUE}"),
        ("AWS_ACCESS_KEY_ID=AKIAFAUXFAUXFAUX1234", f"AWS_ACCESS_KEY_ID={MASQUE}"),
        ("Ma clé sk-faux123456 marche ?", f"Ma clé {MASQUE} marche ?"),
        ("https://x.ma/v1?api_key=abcdef&page=2", f"https://x.ma/v1?api_key={MASQUE}&page=2"),
        ("X-API-Key: abc123def", f"X-API-Key: {MASQUE}"),
        ("CLE_ILIACODE=ma-cle-a-moi", f"CLE_ILIACODE={MASQUE}"),
        # Tokens
        ("Bearer abcdef123456", f"Bearer {MASQUE}"),
        ('{"Authorization": "Bearer abcdef"}', f'{{"Authorization": "Bearer {MASQUE}"}}'),
        (f"Décode {JWT} stp", f"Décode {MASQUE} stp"),
        (f"JWT={JWT}", f"JWT={MASQUE}"),
        ("AUTH_TOKEN=Bearer abcdef123456", f"AUTH_TOKEN=Bearer {MASQUE}"),
        ('{"access_token": "abcdef"}', f'{{"access_token": "{MASQUE}"}}'),
        (r'{\"refresh_token\": \"abcdef\"}', rf'{{\"refresh_token\": \"{MASQUE}\"}}'),
        # Mots de passe : .env, code, JSON, YAML, TOML, phrase, ligne de commande
        ("DB_PASSWORD=hunter", f"DB_PASSWORD={MASQUE}"),
        ("PASSWORD=p@$$;w0rd&é!", f"PASSWORD={MASQUE}"),
        ("export PASSWD=hunter # dev", f"export PASSWD={MASQUE} # dev"),
        (r'password = "a\"b#c"', f'password = "{MASQUE}"'),
        ('password: str = "hunter"', f'password: str = "{MASQUE}"'),
        ('config["password"] = "hunter"', f'config["password"] = "{MASQUE}"'),
        ('PASSWORD="""hunter"""', f'PASSWORD="""{MASQUE}"""'),
        ('PASSWORD="hunter', f'PASSWORD="{MASQUE}'),
        ("db:\n  password: hunter\n  port: 5432", f"db:\n  password: {MASQUE}\n  port: 5432"),
        ('secret_key = "abc"', f'secret_key = "{MASQUE}"'),
        ("Mon mot de passe est admin123, aide-moi", f"Mon mot de passe est {MASQUE}, aide-moi"),
        ("password dyal database howa admin123", f"password dyal database howa {MASQUE}"),
        ("mot de passe : admin123", f"mot de passe : {MASQUE}"),
        ("psql --password admin123", f"psql --password {MASQUE}"),
        # Chaînes de connexion
        ("postgres://ali:p@ss1@db:5432/app", f"postgres://ali:{MASQUE}@db:5432/app"),
        ("DATABASE_URL=mysql://root:abc@h/db", f"DATABASE_URL=mysql://root:{MASQUE}@h/db"),
        ("Server=db;Uid=ali;Pwd=hunter2;", f"Server=db;Uid=ali;Pwd={MASQUE};"),
    ],
)
def test_un_secret_masque(texte, attendu):
    """Chaque format est masqué une seule fois, sans abîmer ce qui l'entoure."""
    assert masquer_secrets(texte) == (attendu, 1)


@pytest.mark.parametrize("type_cle", ["", "RSA ", "OPENSSH ", "EC ", "ENCRYPTED "])
def test_cle_privee_entierement_masquee(type_cle):
    """Le bloc complet disparaît, pas seulement son en-tête."""
    texte = f"avant\n{PEM.format(t=type_cle)}\naprès"
    assert masquer_secrets(texte) == (f"avant\n{MASQUE}\naprès", 1)


def test_cle_privee_tronquee():
    """Un bloc sans ligne END reste un secret."""
    texte = "voici\n" + PEM.format(t="").split("\n-----END")[0]
    assert masquer_secrets(texte) == (f"voici\n{MASQUE}", 1)


@pytest.mark.parametrize(
    "texte",
    [
        "",
        "Bonjour",
        "Explique cloturer_ticket() f tickets/cloture.py, 3afak !",
        "Caractères spéciaux : é à ç € 日本 سلام 🙂 \\ $ { } [ ] \t\r\n",
        # Mentionner un nom sensible n'est pas divulguer un secret
        "API_KEY",
        "Où définir API_KEY ? Et PASSWORD= ?",
        'PASSWORD=""',
        "Le token : comment le renouveler ?",
        "Comment fonctionne Bearer authentication ?",
        "Que veut dire -----BEGIN PRIVATE KEY----- ?",
        # Code et gabarits : rien de confidentiel
        'API_KEY = os.getenv("API_KEY")',
        'API_KEY=os.getenv("API_KEY")',
        'api_key = os.environ["API_KEY"]',
        "password = get_password()",
        "client(password=password, token=self.token)",
        "def login(user: str, password: str) -> bool:",
        "password: Optional[str] = None",
        'data = {"token": jeton, "password": mdp}',
        "token = suivant",
        "max_tokens=200, password_length = 12",
        'eos_token = "</s>"; pad_token = "[PAD]"',
        'if token == "(":',
        "DB_PASSWORD=${DB_PASSWORD}",
        "postgres://ali:${DB_PASSWORD}@db/app",
        "PWD=/home/ali",
        "http://localhost:8001/v1",
        "pytest tests/test_token test_validation2.py",
        "pip install sk-learn-contrib",
        "CLE_PRIMAIRE=id_ticket",
    ],
)
def test_texte_sans_secret_inchange(texte):
    """Aucun faux positif : le texte ressort à l'identique."""
    assert masquer_secrets(texte) == (texte, 0)


def test_chaque_occurrence_est_comptee():
    """Le même secret répété compte à chaque apparition."""
    texte, nb = masquer_secrets("sk-faux123456 puis sk-faux123456")
    assert (texte, nb) == (f"{MASQUE} puis {MASQUE}", 2)


def test_plusieurs_secrets_dans_une_url():
    texte, nb = masquer_secrets("https://x.ma?token=abc&user=ali&password=def")
    assert (texte, nb) == (f"https://x.ma?token={MASQUE}&user=ali&password={MASQUE}", 2)


def test_masquage_idempotent():
    """Repasser sur un texte déjà nettoyé ne change et ne compte rien."""
    texte, _ = masquer_secrets(
        f'API_KEY="abc"\nDB_PASSWORD=abc\ntoken: {JWT}\npostgres://a:b@h/d\nBearer abc123456'
    )
    assert masquer_secrets(texte) == (texte, 0)


@pytest.mark.parametrize("entree", [None, 42, b"PASSWORD=hunter2", ["PASSWORD=hunter2"]])
def test_erreur_sans_fuite(entree):
    """Une entrée invalide est refusée sans recopier sa valeur dans l'erreur."""
    with pytest.raises(TypeError) as erreur:
        masquer_secrets(entree)
    assert "hunter2" not in str(erreur.value)


def test_aucune_sortie_ni_log(capsys, caplog):
    masquer_secrets("PASSWORD=hunter2")
    assert capsys.readouterr() == ("", "")
    assert not caplog.records


@pytest.mark.parametrize(
    "motif", ["a", "password ", "password", "a://b:", "-----BEGIN PRIVATE KEY-----", "eyJaaaaaa.", "sk-", "token: a "]
)
def test_texte_tres_long(motif):
    """Pas de regex au temps explosif sur environ 100 000 caractères."""
    debut = time.perf_counter()
    masquer_secrets(motif * (100_000 // len(motif)))
    assert time.perf_counter() - debut < 3


@pytest.mark.xfail(reason="Limites connues des regex, voir la docstring du module", strict=True)
@pytest.mark.parametrize(
    "texte",
    [
        "essaie hunter2",  # ni contexte ni préfixe connu
        "password = hunter",  # indiscernable de la variable dans « token = suivant »
        'os.getenv("API_KEY", "abc")',  # valeur par défaut d'un appel
    ],
)
def test_limites_connues(texte):
    assert masquer_secrets(texte)[1] == 1
