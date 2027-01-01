"""Métriques Prometheus locales à l'application, à cardinalité strictement bornée."""
from __future__ import annotations

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

CIRCUIT_STATES = {"closed": 0, "half_open": 1, "open": 2}
HTTP_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0)
STAGE_BUCKETS = (0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 15.0, 30.0, 60.0)


class Metrics:
    """Registre Prometheus isolé par instance FastAPI (compatible un worker)."""

    def __init__(self) -> None:
        self.registry = CollectorRegistry(auto_describe=True)

        self.http_requests_total = Counter(
            "b6_http_requests_total",
            "Total HTTP requests handled by B6 (excluding /metrics scrapes).",
            ["method", "route", "status"],
            registry=self.registry,
        )
        self.http_request_duration_seconds = Histogram(
            "b6_http_request_duration_seconds",
            "Full ASGI HTTP request duration in seconds.",
            ["method", "route"],
            buckets=HTTP_BUCKETS,
            registry=self.registry,
        )
        self.http_inflight_requests = Gauge(
            "b6_http_inflight_requests",
            "Number of HTTP requests currently in flight.",
            registry=self.registry,
        )

        self.active_chats = Gauge("b6_active_chats", "Occupied AI admission slots", registry=self.registry)
        self.overload_open = Gauge("b6_overload_open", "Chat admission circuit is open", registry=self.registry)
        self.overload_last_opened = Gauge("b6_overload_last_opened_seconds", "Last overload opening (Unix time)", registry=self.registry)
        self.security_last = Gauge("b6_security_last_event_seconds", "Latest security event (Unix time)", ["kind"], registry=self.registry)
        self.chat_outcomes_total = Counter(
            "b6_chat_outcomes_total",
            "Terminal outcomes per admitted chat request.",
            ["mode", "intent", "outcome"],
            registry=self.registry,
        )
        self.admission_wait_seconds = Histogram(
            "b6_admission_wait_seconds",
            "Time spent waiting for an execution admission slot.",
            ["mode"],
            buckets=STAGE_BUCKETS,
            registry=self.registry,
        )
        self.admission_rejections_total = Counter(
            "b6_admission_rejections_total",
            "Chat requests rejected when admission capacity was full.",
            ["mode"],
            registry=self.registry,
        )
        self.stage_duration_seconds = Histogram(
            "b6_stage_duration_seconds",
            "Duration of internal orchestration stages in seconds.",
            ["stage", "mode"],
            buckets=STAGE_BUCKETS,
            registry=self.registry,
        )
        self.first_content_seconds = Histogram(
            "b6_first_content_seconds",
            "Time from HTTP ingress to first non-empty public delta chunk.",
            ["mode", "intent"],
            buckets=STAGE_BUCKETS,
            registry=self.registry,
        )
        self.provider_failures_total = Counter(
            "b6_provider_failures_total",
            "Downstream provider failures by safe error code.",
            ["mode", "error_code"],
            registry=self.registry,
        )
        self.provider_timeouts_total = Counter(
            "b6_provider_timeouts_total",
            "Chat requests terminated by deadline or upstream timeout.",
            ["mode"],
            registry=self.registry,
        )
        self.provider_retries_total = Counter(
            "b6_provider_retries_total",
            "Bounded retries performed on safe idempotent health probes.",
            ["mode", "target"],
            registry=self.registry,
        )
        self.chat_cancellations_total = Counter(
            "b6_chat_cancellations_total",
            "Admitted chat requests ended by client cancellation or disconnect.",
            ["mode"],
            registry=self.registry,
        )
        self.circuit_state = Gauge(
            "b6_circuit_state",
            "Circuit breaker state (0=closed, 1=half_open, 2=open).",
            ["provider"],
            registry=self.registry,
        )
        self.circuit_transitions_total = Counter(
            "b6_circuit_transitions_total",
            "Circuit breaker state transitions.",
            ["provider", "to_state"],
            registry=self.registry,
        )
        self.summary_outcomes_total = Counter(
            "b6_summary_outcomes_total",
            "Asynchronous background summary outcomes (isolated from chat outcome).",
            ["mode", "outcome"],
            registry=self.registry,
        )
        self.rag_queries_total = Counter(
            "b6_rag_queries_total",
            "RAG retrieval status distinguishing hit, empty, and index_unavailable.",
            ["status"],
            registry=self.registry,
        )

        # Initialize breaker gauges so Grafana panels have deterministic series from boot.
        for provider_name in ("mock", "api_demo", "sovereign"):
            self.circuit_state.labels(provider=provider_name).set(0)

    def render(self) -> tuple[bytes, str]:
        return generate_latest(self.registry), CONTENT_TYPE_LATEST

