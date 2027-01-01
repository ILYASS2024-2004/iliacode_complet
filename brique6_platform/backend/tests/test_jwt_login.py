from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from ..main import app


def test_demo_login_success_wrong_password_and_missing_secret(monkeypatch):
    monkeypatch.setenv("B6_AUTH_MODE", "jwt")
    monkeypatch.setenv("B6_JWT_SECRET", "test-only-jwt-secret-32bytes-plus")
    monkeypatch.setenv("B6_DEMO_PASSWORD_DEV", "test-only-dev-password")

    with TestClient(app) as client:
        valid = client.post(
            "/api/login",
            json={"username": "dev", "password": "test-only-dev-password"},
        )
        assert valid.status_code == 200
        body = valid.json()
        assert body["token_type"] == "bearer"
        assert body["username"] == "dev"
        assert body["role"] == "dev"

        payload = jwt.decode(
            body["access_token"],
            "test-only-jwt-secret-32bytes-plus",
            algorithms=["HS256"],
        )
        assert payload["sub"] == "dev"
        assert payload["role"] == "dev"
        assert payload["exp"] > payload["iat"]

        wrong = client.post(
            "/api/login",
            json={"username": "dev", "password": "wrong-password"},
        )
        assert wrong.status_code == 401

        monkeypatch.delenv("B6_JWT_SECRET", raising=False)
        missing_secret = client.post(
            "/api/login",
            json={"username": "dev", "password": "test-only-dev-password"},
        )
        assert missing_secret.status_code == 503


def test_jwt_missing_expired_modified_and_role_mismatch(monkeypatch, tmp_path):
    # Ces cas vérifient les gardes JWT sans dépendre du cookie local.
    monkeypatch.setenv("B6_AUTH_MODE", "jwt")
    monkeypatch.setenv("B6_JWT_SECRET", "test-only-jwt-secret-32bytes-plus")
    monkeypatch.setenv("B6_DATA_DIR", str(tmp_path))

    now = datetime.now(timezone.utc)
    valid = jwt.encode(
        {"sub": "dev", "role": "dev", "iat": now, "exp": now + timedelta(minutes=30)},
        "test-only-jwt-secret-32bytes-plus",
        algorithm="HS256",
    )
    expired = jwt.encode(
        {"sub": "dev", "role": "dev", "iat": now - timedelta(minutes=31), "exp": now - timedelta(minutes=1)},
        "test-only-jwt-secret-32bytes-plus",
        algorithm="HS256",
    )
    mismatched_claim = jwt.encode(
        {"sub": "dev", "role": "admin", "iat": now, "exp": now + timedelta(minutes=30)},
        "test-only-jwt-secret-32bytes-plus",
        algorithm="HS256",
    )

    with TestClient(app) as client:
        missing = client.get("/api/sessions", params={"role": "dev"})
        assert missing.status_code == 401

        client.cookies.set("ilia_user", "a" * 64)
        cookie_only = client.get("/api/sessions", params={"role": "dev"})
        assert cookie_only.status_code == 401

        expired_result = client.get(
            "/api/sessions",
            params={"role": "dev"},
            headers={"Authorization": f"Bearer {expired}"},
        )
        assert expired_result.status_code == 401

        modified_result = client.get(
            "/api/sessions",
            params={"role": "dev"},
            headers={"Authorization": f"Bearer {valid}tampered"},
        )
        assert modified_result.status_code == 401

        forged_role = client.get(
            "/api/sessions",
            params={"role": "admin"},
            headers={"Authorization": f"Bearer {valid}"},
        )
        assert forged_role.status_code == 403

        mismatched_claim_result = client.get(
            "/api/sessions",
            params={"role": "dev"},
            headers={"Authorization": f"Bearer {mismatched_claim}"},
        )
        assert mismatched_claim_result.status_code == 403

        valid_result = client.get(
            "/api/sessions",
            params={"role": "dev"},
            headers={"Authorization": f"Bearer {valid}"},
        )
        assert valid_result.status_code == 200
