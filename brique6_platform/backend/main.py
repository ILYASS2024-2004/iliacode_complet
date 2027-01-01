import ast
import os
from importlib.util import find_spec
from time import monotonic

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from .api import (
    routes_chat,
    routes_login,
    routes_memory,
    routes_metrics,
    routes_repo,
    routes_users,
)
from .config import (
    ROOT,
    allowed_demo_models,
    api_authorized,
    api_configured,
    api_key_configured,
    api_max_tokens,
    api_model,
    api_timeout,
    api_url,
    mode,
    models_url,
)
from .operations.request_context import RequestContext
from .operations.runtime import lifespan
from .orchestration import mocks
from .orchestration.orchestrateur import DemoProvider

app = FastAPI(lifespan=lifespan, title="ILIACode Platform", version="1.0")

app.add_middleware(RequestContext)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "B6_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(","),
    expose_headers=["X-Request-ID"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
for module in (
    routes_chat,
    routes_repo,
    routes_memory,
    routes_metrics,
    routes_users,
    routes_login,
):
    app.include_router(module.router)


@app.exception_handler(Exception)
async def failure(request: Request, exc: Exception):
    return JSONResponse(
        status_code=503, content={"detail": "Platform integration unavailable"}
    )


@app.get("/health", include_in_schema=False)
@app.get("/api/health")
def health():
    return {"status": "ok"}


def interface(path, name):
    try:
        definitions = ast.parse((ROOT / path).read_text(encoding="utf-8")).body
        return (
            "Interface present"
            if any(
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == name
                for node in definitions
            )
            else "Pending"
        )
    except (OSError, SyntaxError):
        return "Unavailable"


def _provider_label(active: str) -> str:
    if active == "mock":
        return "Local Mock Simulator"
    if active == "api_demo":
        if "deepseek" in api_url().lower():
            return "DeepSeek API (temporary)"
        return "External OpenAI-compatible API"
    return "Sovereign Qwen + vLLM"


def _active_model_name(active: str) -> str:
    if active == "mock":
        return "mock-simulator"
    if active == "api_demo":
        return api_model() or "deepseek-flash"
    return os.getenv("ILIACODE_SERVED_MODEL", "moteur_darija_gptq")


@app.get("/api/status")
def status():
    active = mode()
    base = api_url() or None
    return {
        "mode": active,
        "provider": _provider_label(active),
        "model": _active_model_name(active),
        "available_models": (
            allowed_demo_models()
            if active == "api_demo"
            else [_active_model_name(active)]
        ),
        "api_demo": {
            "authorized": api_authorized(),
            "configured": api_configured(),
            "key_configured": api_key_configured(),
            "base_url": base,
            "timeout_s": int(api_timeout()),
            "max_tokens": api_max_tokens(),
            "free_text_opt_in": True,
        },
        "prompts": mocks.PROMPTS,
        "integrations": {
            "B1 preprocessing": interface("brique1_nlp/preprocess.py", "preprocess"),
            "B2 serving": interface("brique2_serving/client_vllm.py", "demander"),
            "B3 retrieval": interface("brique3_rag/rag_service.py", "search_rag"),
            "B4 agent": interface("brique4_agent/agent.py", "run_agent"),
            "B5 guard": interface("brique5_sec_eval/garde_entree.py", "check_input")
            if find_spec("numpy")
            else "Requires NumPy",
            "B6 platform": "Active",
        },
    }


@app.get("/api/provider/check")
async def check_provider():
    active = mode()
    if active == "mock":
        return {
            "reachable": True,
            "mode": "mock",
            "status": "Local simulator ready (no internet required)",
            "key_configured": True,
            "latency_ms": 0,
            "http_status": 200,
        }
    if active == "api_demo":
        return await DemoProvider().check_connectivity()
    base = os.getenv("URL_COLAB_VLLM", "").strip()
    key = os.getenv("CLE_ILIACODE", "").strip()
    if not base:
        return {
            "reachable": False,
            "mode": "sovereign",
            "status": "URL_COLAB_VLLM not configured",
            "key_configured": bool(key),
            "latency_ms": None,
            "http_status": None,
        }
    start = monotonic()
    try:
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            resp = await client.get(models_url(base), headers=headers)
        elapsed = round((monotonic() - start) * 1000)
        return {
            "reachable": resp.status_code == 200,
            "mode": "sovereign",
            "status": "Connected to sovereign vLLM"
            if resp.status_code == 200
            else f"Sovereign endpoint returned HTTP {resp.status_code}",
            "key_configured": bool(key),
            "latency_ms": elapsed,
            "http_status": resp.status_code,
        }
    except httpx.RequestError:
        return {
            "reachable": False,
            "mode": "sovereign",
            "status": "Unable to reach sovereign vLLM endpoint",
            "key_configured": bool(key),
            "latency_ms": None,
            "http_status": None,
        }

@app.get("/metrics", include_in_schema=False)
def metrics_endpoint(request: Request):
    metrics = getattr(request.app.state, "metrics", None)
    if metrics is None:
        return JSONResponse({"detail": "Metrics unavailable"}, status_code=503)
    body, content_type = metrics.render()
    return Response(content=body, media_type=content_type)


@app.get("/api/ready")
def ready(request: Request):
    active = mode()
    rag_present = (
        ROOT / "brique3_rag/data_index/hybrid_index/index_manifest.json"
    ).is_file()
    guard_ok = bool(find_spec("numpy")) and (
        interface("brique5_sec_eval/garde_entree.py", "check_input")
        == "Interface present"
    )
    configured = (
        api_configured()
        if active == "api_demo"
        else bool(os.getenv("URL_COLAB_VLLM") and os.getenv("CLE_ILIACODE"))
        if active == "sovereign"
        else True
    )
    capacity = getattr(request.app.state, "capacity", None)
    breakers = (
        {name: c.state for name, c in capacity.circuits.items()} if capacity else {}
    )
    if capacity and active == "sovereign":
        breakers["vllm_catalog"] = capacity.catalog.state
    active_circuit_open = breakers.get(active) == "open" or breakers.get("vllm_catalog", "closed") != "closed"
    load_open = bool(capacity and capacity.overloaded)
    breakers["admission"] = "open" if load_open else "closed"
    is_ready = configured and not active_circuit_open and not load_open and guard_ok
    return JSONResponse(
        {
            "ready": is_ready,
            "mode": active,
            "capabilities": {
                "inference": (
                    "unavailable"
                    if active_circuit_open
                    else "simulated"
                    if active == "mock"
                    else "configured"
                    if configured
                    else "unconfigured"
                ),
                "rag_index": "available" if rag_present else "degraded",
                "guard": "available" if guard_ok else "unavailable",
            },
            "inference": "unknown" if active != "mock" else "simulated",
            "rag_index": "present" if rag_present else "index_unavailable",
            "breakers": breakers,
        },
        status_code=200 if is_ready else 503,
    )
