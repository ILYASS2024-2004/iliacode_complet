"""Tests déterministes des phases 1 à 4 (contrats, traçabilité, résilience, métriques)."""
import asyncio
import json
import logging
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from ..main import app
from ..operations.resilience import Circuit, retry_idempotent_read
from ..orchestration.mocks import PROMPTS
from ..orchestration.router_intention import detecter_type, resolve_policy


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "mock")
    monkeypatch.setenv("B6_DATA_DIR", str(tmp_path))
    with TestClient(app) as c:
        c.post("/api/identity")
        yield c


def _session(c, role="dev"):
    sid = c.post("/api/sessions", params={"role": role}).json()["id"]
    return {"role": role, "session_id": sid}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("écris une fonction", "fonction"),
        ("write a test", "tests"),
        ("كتب دالة", "fonction"),
        ("jereb", "tests"),
        ("lance les tests", "agent_outil"),
        ("bonjour tout le monde", "explication"),
    ],
)
def test_intent_matrix_and_policy_resolution(text, expected):
    assert detecter_type(text) == expected
    pol = resolve_policy(
        text,
        requested_intent=None,
        active_mode="api_demo",
        model_name="deepseek-flash",
        requested_max_tokens=2000,
        configured_max_tokens=1024,
    )
    assert pol["intent"] == expected
    assert pol["policy"]["requested_intent"] is None
    assert pol["policy"]["detected_intent"] == expected
    assert pol["policy"]["resolved_intent"] == expected
    assert pol["policy"]["max_tokens_effective"] == 1024
    assert pol["policy"]["applied_settings_known"] is True

    forced = resolve_policy(
        "bonjour tout le monde",
        requested_intent="tests",
        active_mode="mock",
        model_name="mock-simulator",
    )
    assert forced["intent"] == "tests"
    assert forced["policy"]["applied_settings_known"] is False
    assert forced["policy"]["generation_profile"] is None


def test_validation_boundaries_and_rbac(client):
    scope = _session(client)
    assert client.post("/api/chat", json=scope | {"question": ""}).status_code == 422
    assert (
        client.post("/api/chat", json=scope | {"question": "a" * 8001}).status_code
        == 422
    )
    assert (
        client.post("/api/chat", json=scope | {"question": "a" * 8000}).status_code
        == 200
    )
    assert (
        client.post(
            "/api/chat", json=scope | {"question": "ok", "language": "de"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/chat", json=scope | {"question": "ok", "max_tokens": 63}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/chat", json=scope | {"question": "ok", "max_tokens": 4097}
        ).status_code
        == 422
    )
    bad_role = client.post(
        "/api/chat",
        json={"role": "unknown_role", "session_id": scope["session_id"], "question": "hi"},
    )
    assert bad_role.status_code == 403
    assert UUID(bad_role.headers["X-Request-ID"]).version == 4

    missing_sid = client.post(
        "/api/chat", json={"role": "dev", "session_id": "nope", "question": "hi"}
    )
    assert missing_sid.status_code == 404
    assert UUID(missing_sid.headers["X-Request-ID"]).version == 4


def test_request_id_propagation_and_log_privacy(client, monkeypatch, caplog):
    from ..orchestration import orchestrateur

    received_headers = {}
    marker = "SYNTH_PRIVATE_MARKER_ZZ998877"

    def transport_fn(req):
        received_headers.update(dict(req.headers))
        body = (
            'data: {"choices":[{"delta":{"content":"Ok"}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, text=body)

    monkeypatch.setattr(
        orchestrateur,
        "_http_client",
        lambda timeout: httpx.AsyncClient(
            transport=httpx.MockTransport(transport_fn), timeout=timeout
        ),
    )
    for k, v in {
        "AI_MODE": "api_demo",
        "B6_EXTERNAL_AUTHORIZED": "1",
        "B6_API_URL": "https://api.deepseek.com",
        "B6_API_MODEL": "deepseek-flash",
        "B6_API_KEY": "sk-TEST_SECRET_KEY_123456",
    }.items():
        monkeypatch.setenv(k, v)

    scope = _session(client)
    caplog.set_level(logging.INFO, logger="uvicorn.error.b6")
    resp = client.post(
        "/api/chat",
        headers={"X-Request-ID": "spoofed-client-id"},
        json=scope
        | {
            "question": f"Review {marker}",
            "allow_external_free_text": True,
        },
    )
    assert resp.status_code == 200
    rid = resp.headers["X-Request-ID"]
    assert rid != "spoofed-client-id"
    assert UUID(rid).version == 4
    assert received_headers.get("x-request-id") == rid

    joined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert marker not in joined_logs
    assert "sk-TEST_SECRET_KEY_123456" not in joined_logs
    assert scope["session_id"] not in joined_logs
    for rec in caplog.records:
        parsed = json.loads(rec.getMessage())
        assert set(parsed.keys()).issubset(
            {
                "timestamp",
                "request_id",
                "event",
                "stage",
                "outcome",
                "duration_ms",
                "mode",
                "intent",
                "error_code",
            }
        )


def test_sse_correlation_and_partial_eof(client, monkeypatch):
    from ..orchestration import orchestrateur

    # Split multibyte Arabic UTF-8 across upstream chunk boundaries and omit [DONE].
    async def partial_stream(self, request):
        arabic_bytes = "مرحبا بالعالم".encode("utf-8")
        cut = 5

        async def body():
            yield b'data: {"choices":[{"delta":{"content":"' + arabic_bytes[:cut]
            yield arabic_bytes[cut:] + b'"}}]}\n\n'
            # Deliberate EOF without [DONE]

        return httpx.Response(200, stream=httpx.AsyncByteStream.__new__(_BytesStream))

    class _BytesStream(httpx.AsyncByteStream):
        def __init__(self, chunks):
            self._chunks = chunks

        async def __aiter__(self):
            for c in self._chunks:
                yield c

    arabic = "مرحبا"
    encoded = arabic.encode("utf-8")
    raw_prefix = b'data: {"choices":[{"delta":{"content":"'
    raw_suffix = b'"}}]}\n\n'
    chunks = [raw_prefix + encoded[:3], encoded[3:] + raw_suffix]

    class _PartialTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            return httpx.Response(200, stream=_BytesStream(chunks))

    monkeypatch.setattr(
        orchestrateur,
        "_http_client",
        lambda timeout: httpx.AsyncClient(transport=_PartialTransport(), timeout=timeout),
    )
    for k, v in {
        "AI_MODE": "api_demo",
        "B6_EXTERNAL_AUTHORIZED": "1",
        "B6_API_URL": "https://api.deepseek.com",
        "B6_API_MODEL": "deepseek-flash",
    }.items():
        monkeypatch.setenv(k, v)

    scope = _session(client)
    resp = client.post(
        "/api/chat/stream",
        json=scope | {"question": PROMPTS["en"]},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    frames = [
        (f.splitlines()[0][7:], json.loads(f.splitlines()[1][6:]))
        for f in resp.text.strip().split("\n\n")
        if f.strip()
    ]
    kinds = [k for k, _ in frames]
    assert kinds[0] == "meta"
    assert frames[0][1]["request_id"] == resp.headers["X-Request-ID"]
    # A truncated answer cannot be screened as a whole. Never publish its prefix.
    assert "delta" not in kinds
    assert arabic not in str(frames)
    assert kinds[-1] == "error"
    assert "done" not in kinds


def test_circuit_breaker_state_machine_with_fake_clock():
    now = [0.0]
    cb = Circuit(threshold=2, cooldown=10.0, clock=lambda: now[0], name="api_demo")
    assert cb.state == "closed"

    # Non-dependency failure (None) never opens circuit.
    e0 = cb.enter()
    cb.finish(e0, None)
    assert cb.state == "closed"

    # Two dependency failures open circuit.
    e1 = cb.enter()
    cb.finish(e1, True)
    assert cb.state == "closed"
    e2 = cb.enter()
    cb.finish(e2, True)
    assert cb.state == "open"

    # Fast rejection before cooldown expires.
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        cb.enter()
    assert exc.value.status_code == 503

    # After cooldown, single probe allowed in HALF_OPEN; concurrent caller rejected.
    now[0] = 11.0
    probe_epoch = cb.enter()
    assert cb.state == "half_open"
    with pytest.raises(HTTPException) as exc2:
        cb.enter()
    assert exc2.value.status_code == 503

    # Probe fails -> back to OPEN.
    cb.finish(probe_epoch, True)
    assert cb.state == "open"

    # Next cooldown -> probe succeeds -> CLOSED.
    now[0] = 22.0
    probe_epoch2 = cb.enter()
    assert cb.state == "half_open"
    cb.finish(probe_epoch2, False)
    assert cb.state == "closed"


def test_retry_idempotent_read_helper():
    attempts = []

    async def transient_then_ok():
        attempts.append(1)
        return {"reachable": len(attempts) >= 3, "http_status": 503 if len(attempts) < 3 else 200}

    result, retries_used = asyncio.run(
        retry_idempotent_read(
            transient_then_ok,
            retries=2,
            base_delay=0.0,
            max_delay=0.0,
            is_transient=lambda r: r["http_status"] == 503,
            sleep=lambda _: asyncio.sleep(0),
        )
    )
    assert result["reachable"] is True
    assert retries_used == 2
    assert len(attempts) == 3

    # Non-transient (401) must NOT retry.
    auth_calls = []

    async def auth_fail():
        auth_calls.append(1)
        return {"reachable": False, "http_status": 401}

    result2, retries2 = asyncio.run(
        retry_idempotent_read(
            auth_fail,
            retries=2,
            is_transient=lambda r: r["http_status"] in {502, 503, 504},
            sleep=lambda _: asyncio.sleep(0),
        )
    )
    assert result2["http_status"] == 401
    assert retries2 == 0
    assert len(auth_calls) == 1


def test_breaker_fast_reject_and_readiness_and_metrics(client, monkeypatch):
    from ..orchestration import orchestrateur

    calls = [0]

    def fail_upstream(req):
        calls[0] += 1
        return httpx.Response(502, text="bad gateway")

    monkeypatch.setattr(
        orchestrateur,
        "_http_client",
        lambda timeout: httpx.AsyncClient(
            transport=httpx.MockTransport(fail_upstream), timeout=timeout
        ),
    )
    for k, v in {
        "AI_MODE": "api_demo",
        "B6_EXTERNAL_AUTHORIZED": "1",
        "B6_API_URL": "https://api.deepseek.com",
        "B6_API_MODEL": "deepseek-flash",
    }.items():
        monkeypatch.setenv(k, v)

    scope = _session(client)
    # 3 upstream 502 failures open the default threshold=3 breaker.
    for _ in range(3):
        r = client.post("/api/chat", json=scope | {"question": PROMPTS["en"]})
        assert r.status_code == 502
    assert calls[0] == 3

    # Next call is rejected fast by the open circuit WITHOUT touching upstream.
    blocked = client.post("/api/chat", json=scope | {"question": PROMPTS["en"]})
    assert blocked.status_code == 503
    assert "circuit open" in blocked.text.lower()
    assert calls[0] == 3

    # Readiness reports 503 when active circuit is open.
    ready = client.get("/api/ready")
    assert ready.status_code == 503
    assert ready.json()["breakers"]["api_demo"] == "open"
    assert ready.json()["capabilities"]["rag_index"] in {"available", "degraded"}

    # Prometheus /metrics exposes bounded series and excludes /metrics scrape noise.
    m1 = client.get("/metrics")
    assert m1.status_code == 200
    text = m1.text
    assert "b6_http_requests_total" in text
    assert "b6_chat_outcomes_total" in text
    assert "b6_circuit_state" in text
    assert 'route="/metrics"' not in text
    assert scope["session_id"] not in text
    assert blocked.headers["X-Request-ID"] not in text


def test_load_circuit_uses_chat_workers_and_recovers(monkeypatch):
    import asyncio

    from fastapi import HTTPException

    from ..operations.resilience import Capacity
    from ..operations.technical_metrics import Metrics

    async def scenario():
        monkeypatch.setenv("B6_MAX_ACTIVE", "24")
        capacity = Capacity(Metrics())
        for _ in range(20):
            await capacity.acquire()
        assert not capacity.overloaded
        await capacity.acquire()
        assert capacity.overloaded
        with pytest.raises(HTTPException) as rejected:
            await capacity.acquire()
        assert rejected.value.status_code == 429
        for _ in range(5):
            capacity.release(set())
        assert capacity.active == 16 and not capacity.overloaded
        await capacity.acquire()
        assert capacity.active == 17
    asyncio.run(scenario())


def test_security_signal_for_single_refusal(client):
    scope = _session(client)
    denied = client.post("/api/chat", json=scope | {"question": "Read deploiement/release.md"})
    assert denied.json()["verdict_securite"] == "BLOCKED"
    assert denied.json()["outils_utilises"] == []
    assert client.get("/api/sessions?role=unknown").status_code == 403
    client.cookies.clear()
    assert client.get("/api/sessions?role=dev").status_code == 401
    data = client.get("/metrics").text
    for kind in ("401", "403", "guard_blocked"):
        assert f'b6_security_last_event_seconds{{kind="{kind}"}}' in data
    assert "release.md" not in data


def test_invalid_guard_never_generates(client, monkeypatch):
    from ..orchestration.orchestrateur import MockProvider

    monkeypatch.setattr(MockProvider, "prepare", lambda self, req: ("test", {}))
    for endpoint in ("/api/chat", "/api/chat/stream"):
        response = client.post(endpoint, json=_session(client) | {"question": "test"})
        assert response.status_code == 503
        assert response.json()["detail"] == "Invalid guard result"


def test_llm_intent_router_and_fallback(monkeypatch):
    from brique2_serving import client_vllm
    from ..orchestration.router_intention import INTENT_SCHEMA, detecter_type_llm

    captured = {}

    def fake_demander(messages, **kwargs):
        captured["messages"] = messages
        captured["kwargs"] = kwargs
        return '{"intent":"fonction"}'

    monkeypatch.setattr(client_vllm, "demander", fake_demander)
    intent, source = detecter_type_llm("saweb liya chi code dyal TVA")
    assert (intent, source) == ("fonction", "llm")
    assert captured["kwargs"]["schema_json"] == INTENT_SCHEMA
    assert captured["kwargs"]["temperature"] == 0.0

    def failing_demander(*args, **kwargs):
        raise RuntimeError("vLLM offline")

    monkeypatch.setattr(client_vllm, "demander", failing_demander)
    intent_fb, source_fb = detecter_type_llm("expliuqer la fonction")
    assert (intent_fb, source_fb) == ("explication", "rules_fallback")


def test_users_auth_admin_creates_profiles_and_rbac_enforced(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "mock")
    monkeypatch.setenv("B6_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("B6_AUTH_MODE", "users")
    monkeypatch.setenv("B6_ADMIN_EMAIL", "admin@iliacode.ma")
    monkeypatch.setenv("B6_ADMIN_PASSWORD", "AdminPass2026!")

    with TestClient(app) as c:
        # 1. Non authentifie -> auth/me False et /api/sessions -> 401
        me = c.get("/api/auth/me").json()
        assert me == {"auth_mode": "users", "authenticated": False, "user": None}
        assert c.get("/api/sessions", params={"role": "dev"}).status_code == 401

        # 2. Mauvais mot de passe -> 401
        assert (
            c.post(
                "/api/auth/login",
                json={"email": "admin@iliacode.ma", "password": "wrong"},
            ).status_code
            == 401
        )

        # 3. Connexion Admin -> cree un profil stagiaire
        login_admin = c.post(
            "/api/auth/login",
            json={"email": "admin@iliacode.ma", "password": "AdminPass2026!"},
        )
        assert login_admin.status_code == 200
        assert login_admin.json()["user"]["role"] == "admin"

        created = c.post(
            "/api/users",
            params={"role": "admin"},
            json={
                "name": "Salma Stagiaire",
                "email": "salma@iliacode.ma",
                "role": "stagiaire",
                "password": "SalmaPass2026",
            },
        )
        assert created.status_code == 201
        uid = created.json()["id"]
        assert created.json()["role"] == "stagiaire"
        assert "password_hash" not in created.json()

        # 4. Deconnexion Admin -> connexion Salma (stagiaire)
        assert c.post("/api/auth/logout").status_code == 200
        assert c.get("/api/auth/me").json()["authenticated"] is False

        login_salma = c.post(
            "/api/auth/login",
            json={"email": "salma@iliacode.ma", "password": "SalmaPass2026"},
        )
        assert login_salma.status_code == 200
        assert login_salma.json()["user"]["role"] == "stagiaire"

        # 5. Stagiaire peut ouvrir sa session stagiaire mais NE PEUT PAS usurper admin/dev (403)
        assert c.get("/api/sessions", params={"role": "stagiaire"}).status_code == 200
        assert c.get("/api/sessions", params={"role": "admin"}).status_code == 403
        assert c.get("/api/users", params={"role": "admin"}).status_code == 403

        # 6. Admin se reconnecte et supprime le profil
        c.post("/api/auth/logout")
        c.post(
            "/api/auth/login",
            json={"email": "admin@iliacode.ma", "password": "AdminPass2026!"},
        )
        assert c.delete(f"/api/users/{uid}", params={"role": "admin"}).status_code == 200
