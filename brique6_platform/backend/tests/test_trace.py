from uuid import UUID

from fastapi.testclient import TestClient

from ..main import app


def test_server_id_on_validation_and_health():
    with TestClient(app) as client:
        health = client.get("/health", headers={"X-Request-ID": "client-value"})
        invalid = client.post("/api/identity").raise_for_status()
        assert invalid.is_success
        rejected = client.post("/api/chat", json={})
        assert rejected.status_code == 422
        ids = [UUID(r.headers["X-Request-ID"]) for r in (health, rejected)]
        assert ids[0] != ids[1] and all(i.version == 4 for i in ids)
