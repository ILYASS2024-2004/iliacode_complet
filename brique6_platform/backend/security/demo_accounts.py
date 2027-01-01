import hashlib
import hmac
import os

from fastapi import HTTPException

DEMO_ROLES = ("dev", "testeur", "stagiaire")
PASSWORD_ENV = {
    "dev": "B6_DEMO_PASSWORD_DEV",
    "testeur": "B6_DEMO_PASSWORD_TESTEUR",
    "stagiaire": "B6_DEMO_PASSWORD_STAGIAIRE",
}


def server_account(username: str):
    # Résout le compte demo côté serveur sans utiliser son password ni le claim role du client.
    if username not in DEMO_ROLES:
        return None
    return {"username": username, "role": username}


def _hash_password(password: str, salt: str) -> str:
    # PBKDF2-SHA256 derives an in-memory password hash; secrets stay outside Git.
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200_000,
    ).hex()


def authenticate_demo(username: str, password: str):
    if username not in DEMO_ROLES:
        raise HTTPException(401, "Invalid username or password")

    environment_name = PASSWORD_ENV[username]
    configured_password = os.getenv(environment_name)
    if not configured_password:
        raise HTTPException(503, "Demo account is not configured")

    expected_hash = _hash_password(configured_password, f"iliacode-demo-{username}")
    supplied_hash = _hash_password(password, f"iliacode-demo-{username}")

    if not hmac.compare_digest(supplied_hash, expected_hash):
        raise HTTPException(401, "Invalid username or password")

    return {"username": username, "role": username}
