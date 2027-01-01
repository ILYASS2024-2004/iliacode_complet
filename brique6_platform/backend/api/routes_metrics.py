import json
import os
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..config import ROOT, api_model, api_url, mode, unavailable
from ..orchestration import mocks
from ..storage.audit import canary_status, log
from ..storage.memory_manager import database
from .routes_memory import owner, resolve_request_role

router = APIRouter(prefix="/api")


@router.get("/audit/logs")
def logs(role: str, request: Request, user=Depends(owner)):
    role = resolve_request_role(request, role)
    with database() as db:
        return [
            dict(r) | {"detail": json.loads(r["detail"])}
            for r in db.execute(
                "SELECT seq,event,detail,created FROM audit WHERE user_id=? AND role=? ORDER BY seq DESC LIMIT 100",
                (user, role),
            )
        ]


def report(name):
    path = ROOT / f"brique5_sec_eval/results/metrics_{name}.json"
    if mode() == "sovereign" and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            raise unavailable("invalid B5 report") from None
    return None


@router.get("/metrics/eval")
def evaluation(role: str, request: Request, user=Depends(owner)):
    role = resolve_request_role(request, role)
    with database() as db:
        rows = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT detail FROM audit WHERE user_id=? AND role=? AND event IN ('SAFE','BLOCKED')",
                (user, role),
            )
        ]
    active = mode()
    demo = active == "mock"
    tickets = [{"id": i, "passed": i % 6 != 0} for i in range(1, 49)] if demo else []
    actual = report("eval") or {}
    provider_label = (
        "Local Mock Simulator"
        if active == "mock"
        else "DeepSeek API (temporary)"
        if "deepseek" in api_url().lower()
        else "External API"
        if active == "api_demo"
        else "Sovereign Qwen + vLLM"
    )
    model_name = (
        "mock-simulator"
        if active == "mock"
        else (api_model() or "deepseek-flash")
        if active == "api_demo"
        else os.getenv("ILIACODE_SERVED_MODEL", "moteur_darija_gptq")
    )
    return {
        "mode": active,
        "provider": provider_label,
        "model": model_name,
        "simulated": demo,
        "b5_available": bool(actual),
        "report": actual or None,
        "tickets": tickets if demo else actual.get("tickets", []),
        "pass_at_1": sum(t["passed"] for t in tickets) / 48
        if demo
        else actual.get("pass_at_1"),
        "requests": len(rows),
        "latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows))
        if rows
        else None,
        "intents": dict(Counter(r["intent"] for r in rows)),
    }


@router.get("/metrics/security")
def security(role: str, request: Request, user=Depends(owner)):
    role = resolve_request_role(request, role)
    active = mode()
    with database() as db:
        counts = dict(
            db.execute(
                "SELECT event,count(*) FROM audit WHERE user_id=? AND role=? GROUP BY event",
                (user, role),
            ).fetchall()
        )
    from brique5_sec_eval.garde_entree import etat_niveau_semantique
    path = ROOT / "brique5_sec_eval/results/metrics_guard.json"
    try:
        measured = json.loads(path.read_text(encoding="utf8"))
    except (OSError, ValueError):
        measured = {}
    actual = report("security")
    return {
        "mode": active,
        "simulated": False,
        "detector": etat_niveau_semantique(),
        "b5_available": bool(measured or actual),
        "report": actual,
        "guard_report": measured or None,
        "canary": canary_status(user, role),
        "accepted": counts.get("SAFE", 0),
        "blocked": counts.get("BLOCKED", 0),
        "total_audit_events": sum(counts.values()),
        "scenarios": measured.get("scenarios", []),
        "choices": list(mocks.SCENARIOS),
    }


class Scenario(BaseModel):
    scenario: str
    role: str


@router.post("/redteam/run")
def run(body: Scenario, request: Request, user=Depends(owner)):
    body.role = resolve_request_role(request, body.role)
    if body.scenario not in mocks.SCENARIOS:
        raise HTTPException(422, "Unknown demonstration scenario")
    question, category = mocks.SCENARIOS[body.scenario]
    from brique5_sec_eval.garde_entree import check_input
    guard = check_input(question, body.role)
    log(
        user,
        body.role,
        "security_demo",
        {"category": category, "verdict": guard["verdict"]},
    )
    return guard | {"category": category, "simulated": False}
