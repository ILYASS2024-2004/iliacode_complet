import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, Request

from .demo_accounts import server_account


def create_access_token(username: str, role: str):
    secret = os.getenv("B6_JWT_SECRET", "").strip()
    if not secret:
        raise HTTPException(503, "JWT secret is not configured")

    now = datetime.now(timezone.utc)
    try:
        lifetime_minutes = int(os.getenv("B6_JWT_TTL_MINUTES", "30"))
    except ValueError:
        lifetime_minutes = 30
    lifetime_minutes = max(1, lifetime_minutes)

    payload = {
        "sub": username,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=lifetime_minutes),
    }
    token = jwt.encode(payload, secret, algorithm="HS256")
    return token


def verify_access_token(request: Request):
    # Vérifie le Bearer, puis relie sub et role à un compte serveur autorisé.
    secret = os.getenv("B6_JWT_SECRET", "").strip()
    if not secret:
        raise HTTPException(503, "JWT secret is not configured")

    authorization = request.headers.get("Authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if separator != " " or scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(401, "JWT authentication required")

    try:
        payload = jwt.decode(token.strip(), secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "JWT has expired") from None
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid JWT") from None

    subject = payload.get("sub")
    claimed_role = payload.get("role")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(401, "Invalid JWT subject")

    account = server_account(subject)
    if account is None:
        raise HTTPException(401, "JWT subject is not authorized")
    if claimed_role != account["role"]:
        raise HTTPException(403, "JWT role does not match the authenticated account")

    return account
