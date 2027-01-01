import os
import re
import sqlite3
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints

from ..config import Role
from ..storage.memory_manager import database, hash_user_password
from .routes_memory import owner, resolve_request_role

router = APIRouter(prefix="/api")

EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def admin(role: str, request: Request, user=Depends(owner)):
    # Le role admin doit venir du compte authentifié, pas du paramètre du client.
    if resolve_request_role(request, role) != "admin":
        raise HTTPException(403, "Only an admin can manage users")
    return user


class NewUser(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    email: Annotated[
        str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254)
    ]
    role: Role = "dev"
    password: str | None = Field(default=None, min_length=6, max_length=128)


@router.get("/users", dependencies=[Depends(admin)])
def users():
    with database() as db:
        return [
            dict(r)
            for r in db.execute(
                "SELECT id,name,email,role,created FROM users ORDER BY rowid DESC"
            )
        ]


@router.post("/users", status_code=201, dependencies=[Depends(admin)])
def add(body: NewUser):
    if not EMAIL.fullmatch(body.email):
        raise HTTPException(422, "Enter a valid email address")
    if os.getenv("B6_AUTH_MODE", "local") == "users" and not body.password:
        raise HTTPException(422, "Password is required (at least 6 characters)")
    pwd_hash, pwd_salt = (
        hash_user_password(body.password) if body.password else ("", "")
    )
    uid = uuid4().hex
    try:
        with database() as db:
            db.execute(
                "INSERT INTO users(id,name,email,role,password_hash,password_salt) VALUES(?,?,?,?,?,?)",
                (uid, body.name, body.email, body.role, pwd_hash, pwd_salt),
            )
            return dict(
                db.execute(
                    "SELECT id,name,email,role,created FROM users WHERE id=?", (uid,)
                ).fetchone()
            )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "A user with this email already exists") from None


@router.delete("/users/{uid}")
def delete_user(uid: str, current_admin=Depends(admin)):
    if uid == current_admin:
        raise HTTPException(400, "Cannot delete your own admin account")
    with database() as db:
        cur = db.execute("DELETE FROM users WHERE id=?", (uid,))
        if cur.rowcount == 0:
            raise HTTPException(404, "User not found")
        db.execute("DELETE FROM auth_sessions WHERE user_id=?", (uid,))
    return {"deleted": True}
