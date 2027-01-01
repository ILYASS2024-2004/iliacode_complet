import asyncio
import os
from contextlib import asynccontextmanager, suppress

import httpx

from ..config import mode, models_url
from .resilience import Capacity
from .technical_metrics import Metrics
from .vllm_monitor import watch


class BorrowedTransport(httpx.AsyncBaseTransport):
    """Les clients ont chacun leurs cookies ; le pool TCP appartient au lifespan."""

    def __init__(self, pool):
        self.pool = pool

    async def handle_async_request(self, request):
        return await self.pool.handle_async_request(request)


@asynccontextmanager
async def lifespan(app):
    metrics = Metrics()
    capacity = Capacity(metrics=metrics)
    async with httpx.AsyncHTTPTransport() as pool:
        app.state.transport = BorrowedTransport(pool)
        app.state.capacity = capacity
        app.state.metrics = metrics
        endpoint = os.getenv("URL_COLAB_VLLM")
        key = os.getenv("CLE_ILIACODE")
        if mode() != "sovereign" or not endpoint or not key:
            yield
            return
        async with httpx.AsyncClient(transport=app.state.transport, timeout=5.0) as client:
            monitor = asyncio.create_task(watch(client, models_url(endpoint), key, capacity.catalog))
            try:
                yield
            finally:
                monitor.cancel()
                with suppress(asyncio.CancelledError):
                    await monitor
