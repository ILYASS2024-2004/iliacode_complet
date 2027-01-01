"""Admission, circuit breaker et retry borné locaux au processus (1 worker)."""
from __future__ import annotations

import asyncio
import os
import random
from contextvars import ContextVar
from time import monotonic

from fastapi import HTTPException

from .technical_logging import record
from .technical_metrics import CIRCUIT_STATES


class Circuit:
    """Machine à états atomique : CLOSED -> OPEN -> HALF_OPEN -> CLOSED | OPEN."""

    def __init__(
        self,
        threshold: int = 3,
        cooldown: float = 30.0,
        clock=monotonic,
        name: str = "default",
        metrics=None,
    ):
        self.threshold = threshold
        self.cooldown = cooldown
        self.clock = clock
        self.name = name
        self.metrics = metrics
        self.failures = 0
        self.opened: float | None = None
        self.probing = False
        self.epoch = 0
        self._publish(self.state, transitioned=False)

    @property
    def state(self) -> str:
        if self.probing:
            return "half_open"
        return "open" if self.opened is not None else "closed"

    def _publish(self, new_state: str, *, transitioned: bool = True) -> None:
        if self.metrics is not None:
            self.metrics.circuit_state.labels(provider=self.name).set(
                CIRCUIT_STATES[new_state]
            )
            if transitioned:
                self.metrics.circuit_transitions_total.labels(
                    provider=self.name, to_state=new_state
                ).inc()
        if transitioned:
            record(
                "circuit",
                new_state,
                self.clock(),
                event="resilience",
                mode=self.name if self.name in {"mock", "api_demo", "sovereign"} else "",
            )

    def enter(self) -> int:
        if self.opened is not None:
            if self.probing or self.clock() - self.opened < self.cooldown:
                raise HTTPException(503, "Provider circuit open")
            self.probing = True
            self._publish("half_open")
        return self.epoch

    def finish(self, epoch: int, failed: bool | None) -> None:
        if epoch != self.epoch:
            return
        if failed is None:
            if self.probing:
                self.probing = False
                self._publish("open")
            return
        was_open = self.opened is not None
        was_probing = self.probing
        self.failures = self.failures + 1 if failed else 0
        if was_probing:
            if failed:
                self.opened = self.clock()
                self.probing = False
                self.epoch += 1
                self._publish("open")
            else:
                self.opened = None
                self.probing = False
                self.epoch += 1
                self._publish("closed")
        elif failed and self.failures >= self.threshold:
            self.opened = self.clock()
            self.epoch += 1
            if not was_open:
                self._publish("open")
        elif not failed and was_open:
            self.opened = None
            self.epoch += 1
            self._publish("closed")


async def retry_idempotent_read(
    fn,
    *,
    retries: int = 2,
    base_delay: float = 0.05,
    max_delay: float = 0.3,
    is_transient=lambda result: False,
    on_retry=None,
    sleep=asyncio.sleep,
):
    """Retry borné avec backoff exponentiel + jitter pour lectures sûres uniquement."""
    attempt = 0
    while True:
        result = await fn()
        if attempt >= retries or not is_transient(result):
            return result, attempt
        attempt += 1
        if on_retry is not None:
            on_retry(attempt)
        delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
        jitter = random.uniform(0, delay * 0.25)
        await sleep(delay + jitter)


workers = ContextVar("b6_running_workers", default=None)


async def blocking(function, *args, **kwargs):
    task = asyncio.create_task(asyncio.to_thread(function, *args, **kwargs))
    pending = workers.get()
    if pending is not None:
        pending.add(task)
    try:
        return await asyncio.shield(task)
    finally:
        if pending is not None and task.done():
            pending.discard(task)


class Capacity:
    def __init__(self, metrics=None, clock=monotonic):
        self.metrics = metrics
        # 24 = 75% of B2 vLLM --max-num-seqs 32 (leaves headroom for summaries/probes).
        self.slots = asyncio.Semaphore(int(os.getenv("B6_MAX_ACTIVE", "24")))
        self.active = 0
        self.overloaded = False
        self.wait = float(os.getenv("B6_ADMISSION_SECONDS", "1"))
        self.deadline = float(os.getenv("B6_DEADLINE_SECONDS", "120"))
        threshold = int(os.getenv("B6_CIRCUIT_THRESHOLD", "3"))
        cooldown = float(os.getenv("B6_CIRCUIT_COOLDOWN", "30"))
        self.catalog = Circuit(threshold, cooldown, clock, "vllm_catalog", metrics)
        self.circuits = {
            name: Circuit(
                threshold=threshold,
                cooldown=cooldown,
                clock=clock,
                name=name,
                metrics=metrics,
            )
            for name in ("api_demo", "sovereign", "mock")
        }

    async def acquire(self, active_mode: str = "mock") -> None:
        started = monotonic()
        if self.overloaded:
            self._reject_overload(active_mode)
        try:
            await asyncio.wait_for(self.slots.acquire(), self.wait)
        except TimeoutError:
            if self.metrics is not None:
                self.metrics.admission_rejections_total.labels(mode=active_mode).inc()
            record(
                "admission",
                "rejected",
                started,
                event="resilience",
                mode=active_mode,
                error_code="admission_full",
            )
            raise HTTPException(429, "Generation capacity exceeded") from None
        # Another coroutine may have opened the circuit while this caller waited.
        if self.overloaded:
            self.slots.release()
            self._reject_overload(active_mode)
        self.active += 1
        if self.metrics:
            self.metrics.active_chats.set(self.active)
        if self.active > 20:
            self.overloaded = True
            if self.metrics:
                self.metrics.overload_last_opened.set_to_current_time()
                self.metrics.overload_open.set(1)
        wait_s = max(0.0, monotonic() - started)
        if self.metrics is not None:
            self.metrics.admission_wait_seconds.labels(mode=active_mode).observe(wait_s)

    def _reject_overload(self, mode):
        if self.metrics:
            self.metrics.admission_rejections_total.labels(mode=mode).inc()
        raise HTTPException(429, "Chat admission circuit open")

    def _release_slot(self):
        self.active -= 1
        if self.metrics:
            self.metrics.active_chats.set(self.active)
        if self.overloaded and self.active <= 16:
            self.overloaded = False
            if self.metrics:
                self.metrics.overload_open.set(0)
        self.slots.release()

    def release(self, pending) -> None:
        if pending:
            drained = asyncio.gather(*pending, return_exceptions=True)
            drained.add_done_callback(lambda _: self._release_slot())
        else:
            self._release_slot()


def _is_dependency_http_error(status_code: int) -> bool:
    """Ne compte que les vraies pannes dépendance (jamais RBAC, 400/422, 409, 404)."""
    return status_code in {502, 503, 504}


def _record_terminal(
    metrics,
    active_mode: str,
    intent: str,
    outcome: str,
    start: float,
    error_code: str = "",
) -> None:
    if metrics is not None:
        metrics.chat_outcomes_total.labels(
            mode=active_mode, intent=intent or "unknown", outcome=outcome
        ).inc()
        if outcome == "timeout":
            metrics.provider_timeouts_total.labels(mode=active_mode).inc()
        elif outcome == "cancelled":
            metrics.chat_cancellations_total.labels(mode=active_mode).inc()
        elif outcome == "error" and error_code:
            metrics.provider_failures_total.labels(
                mode=active_mode, error_code=error_code
            ).inc()
    record(
        "termination",
        outcome,
        start,
        mode=active_mode,
        intent=intent,
        error_code=error_code,
    )


async def bounded_chat(capacity: Capacity, factory, req, user, tasks, active_mode: str):
    start = monotonic()
    metrics = capacity.metrics
    circuit = capacity.circuits.get(active_mode)
    if active_mode == "sovereign" and capacity.catalog.state != "closed":
        raise HTTPException(429, "Too many requests: vLLM unavailable, circuit open. Retry after recovery.",
                            headers={"Retry-After": "30"})
    epoch = None
    if circuit is not None:
        try:
            epoch = circuit.enter()
        except HTTPException:
            _record_terminal(
                metrics, active_mode, "", "rejected", start, error_code="circuit_open"
            )
            raise

    try:
        await capacity.acquire(active_mode)
    except HTTPException:
        if circuit is not None:
            circuit.finish(epoch, None)
        raise

    pending = set()
    token = workers.set(pending)
    cutoff = start + capacity.deadline
    resolved_intent = req.type_demande or ""

    try:
        async with asyncio.timeout_at(cutoff):
            events = await blocking(factory, req, user, tasks)
    except BaseException as exc:
        capacity.release(pending)
        if isinstance(exc, TimeoutError):
            if circuit is not None:
                circuit.finish(epoch, True)
            _record_terminal(
                metrics, active_mode, resolved_intent, "timeout", start, error_code="prep_timeout"
            )
            raise HTTPException(504, "Preparation timed out") from None
        if isinstance(exc, HTTPException):
            dep_fail = _is_dependency_http_error(exc.status_code)
            if circuit is not None:
                circuit.finish(epoch, True if dep_fail else None)
            outcome = {409: "conflict", 504: "timeout"}.get(exc.status_code, "error")
            _record_terminal(
                metrics,
                active_mode,
                resolved_intent,
                outcome,
                start,
                error_code=f"http_{exc.status_code}",
            )
        elif isinstance(exc, asyncio.CancelledError):
            if circuit is not None:
                circuit.finish(epoch, None)
            _record_terminal(metrics, active_mode, resolved_intent, "cancelled", start)
        else:
            if circuit is not None:
                circuit.finish(epoch, True)
            _record_terminal(
                metrics, active_mode, resolved_intent, "error", start, error_code="prep_error"
            )
        raise
    finally:
        workers.reset(token)

    async def guarded():
        nonlocal resolved_intent
        token = workers.set(pending)
        outcome = "cancelled"
        error_code = ""
        dep_failed: bool | None = None
        try:
            while True:
                try:
                    async with asyncio.timeout_at(cutoff):
                        kind, data = await anext(events)
                except StopAsyncIteration:
                    break
                if kind == "meta" and isinstance(data, dict):
                    resolved_intent = str(data.get("intent") or resolved_intent)
                if kind == "done":
                    is_blocked = data.get("verdict_securite") == "BLOCKED"
                    outcome = "blocked" if is_blocked else "success"
                    dep_failed = None if is_blocked else False
                yield kind, data
        except TimeoutError:
            outcome = "timeout"
            error_code = "deadline_timeout"
            dep_failed = True
            raise HTTPException(504, "Generation timed out") from None
        except HTTPException as exc:
            outcome = {409: "conflict", 504: "timeout"}.get(exc.status_code, "error")
            error_code = f"http_{exc.status_code}"
            dep_failed = True if _is_dependency_http_error(exc.status_code) else None
            raise
        except asyncio.CancelledError:
            outcome = "cancelled"
            dep_failed = None
            raise
        except Exception:
            outcome = "error"
            error_code = "stream_error"
            dep_failed = True
            raise
        finally:
            try:
                await events.aclose()
            finally:
                if circuit is not None:
                    circuit.finish(epoch, dep_failed)
                workers.reset(token)
                capacity.release(pending)
                _record_terminal(
                    metrics, active_mode, resolved_intent, outcome, start, error_code=error_code
                )

    return guarded()
