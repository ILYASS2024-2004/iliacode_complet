from .test_api import client  # noqa: F401

ADMIN = {"role": "admin"}


def test_admin_adds_and_lists_developers(client):  # noqa: F811
    assert client.get("/api/users", params=ADMIN).json() == []
    created = client.post(
        "/api/users",
        params=ADMIN,
        json={"name": " Test Dev ", "email": "Test.Dev@Example.com "},
    )
    assert created.status_code == 201
    row = created.json()
    assert (row["name"], row["email"], row["role"]) == (
        "Test Dev",
        "test.dev@example.com",
        "dev",
    )
    assert client.get("/api/users", params=ADMIN).json() == [row]


def test_other_roles_cannot_manage_users(client):  # noqa: F811
    body = {"name": "Test Dev", "email": "dev@example.com"}
    for role in ("dev", "testeur", "stagiaire"):
        params = {"role": role}
        assert client.get("/api/users", params=params).status_code == 403
        assert client.post("/api/users", params=params, json=body).status_code == 403
    assert client.get("/api/users", params=ADMIN).json() == []


def test_duplicate_and_invalid_users_are_rejected(client):  # noqa: F811
    def add(name, email):
        return client.post(
            "/api/users", params=ADMIN, json={"name": name, "email": email}
        ).status_code

    assert add("Test Dev", "dev@example.com") == 201
    assert add("Someone Else", "DEV@example.com") == 409
    assert add("Test Dev", "not-an-email") == 422
    assert add("   ", "other@example.com") == 422
    assert len(client.get("/api/users", params=ADMIN).json()) == 1
