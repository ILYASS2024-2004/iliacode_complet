import asyncio

import httpx
import pytest
from fastapi import HTTPException

from ..operations.resilience import Capacity, bounded_chat
from ..operations.vllm_monitor import probe


def test_disconnect_rejects_chat_and_reconnection_restores_catalog():
    async def scenario():
        now = [0]
        capacity = Capacity(clock=lambda: now[0])
        responses = iter([503, 503, 503, 200])
        def upstream(request):
            assert request.method == "GET" and request.url.path == "/v1/models"
            return httpx.Response(next(responses), json={"data": [{"id": "test"}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
            for _ in range(3):
                await probe(client, "http://fixture/v1/models", "fake", capacity.catalog)
            assert capacity.catalog.state == "open"
            with pytest.raises(HTTPException) as error:
                await bounded_chat(capacity, None, None, None, None, "sovereign")
            assert error.value.status_code == 429
            now[0] += capacity.catalog.cooldown
            await probe(client, "http://fixture/v1/models", "fake", capacity.catalog)
            assert capacity.catalog.state == "closed"
    asyncio.run(scenario())
