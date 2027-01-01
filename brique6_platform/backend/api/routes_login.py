import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..security.demo_accounts import authenticate_demo
from ..security.jwt_auth import create_access_token

router = APIRouter(prefix="/api")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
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
