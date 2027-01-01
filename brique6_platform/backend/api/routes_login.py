import os
from hashlib import sha256
from secrets import token_hex

from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import BaseModel, Field

from ..security.demo_accounts import authenticate_demo
from ..security.jwt_auth import create_access_token
from ..storage.memory_manager import database, verify_user_password

router = APIRouter(prefix="/api")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=512)


class UserLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=512)


@router.post("/login")
def login(body: LoginRequest):
    if os.getenv("B6_AUTH_MODE", "local") != "jwt":
        raise HTTPException(503, "JWT login is disabled")
    if not os.getenv("B6_JWT_SECRET", "").strip():
        raise HTTPException(503, "JWT secret is not configured")

    account = authenticate_demo(body.username.strip(), body.password)
    token = create_access_token(account["username"], account["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": account["username"],
        "role": account["role"],
    }


@router.get("/auth/me")
def auth_me(ilia_session: str | None = Cookie(default=None)):
    auth_mode = os.getenv("B6_AUTH_MODE", "local")
    if auth_mode != "users":
        return {"auth_mode": auth_mode, "authenticated": True, "user": None}

    # Ouvre la base pour garantir la création du compte admin initial dès la 1re visite.
    with database() as db:
        if not ilia_session or len(ilia_session) != 64:
            return {"auth_mode": "users", "authenticated": False, "user": None}
        token_hash = sha256(ilia_session.encode()).hexdigest()
        row = db.execute(
            "SELECT u.id, u.name, u.email, u.role "
            "FROM auth_sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ?",
            (token_hash,),
        ).fetchone()
    if not row:
        return {"auth_mode": "users", "authenticated": False, "user": None}
    return {"auth_mode": "users", "authenticated": True, "user": dict(row)}


@router.post("/auth/login")
def auth_login(body: UserLoginRequest, response: Response):
    if os.getenv("B6_AUTH_MODE", "local") != "users":
        raise HTTPException(503, "User login is disabled")
    email = body.email.strip().lower()
    with database() as db:
        row = db.execute(
            "SELECT id, name, email, role, password_hash, password_salt FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if not row or not verify_user_password(
            body.password, row["password_salt"], row["password_hash"]
        ):
            raise HTTPException(401, "Email ou mot de passe incorrect")
        token = token_hex(32)
        db.execute(
            "INSERT INTO auth_sessions(token_hash, user_id) VALUES(?, ?)",
            (sha256(token.encode()).hexdigest(), row["id"]),
        )
    response.set_cookie(
        "ilia_session",
        token,
        httponly=True,
        samesite="strict",
        max_age=86400 * 7,
    )
    return {
        "user": {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "role": row["role"],
        }
    }


@router.post("/auth/logout")
def auth_logout(response: Response, ilia_session: str | None = Cookie(default=None)):
    if ilia_session and len(ilia_session) == 64:
        with database() as db:
            db.execute(
                "DELETE FROM auth_sessions WHERE token_hash = ?",
                (sha256(ilia_session.encode()).hexdigest(),),
            )
    response.delete_cookie("ilia_session", samesite="strict")
    return {"ok": True}
