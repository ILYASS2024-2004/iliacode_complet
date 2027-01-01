"""Sonde de disponibilité du catalogue ; aucune génération ni rejeu de chat."""
import asyncio

import httpx
from fastapi import HTTPException


async def probe(client, endpoint, key, circuit):
    try:
        epoch = circuit.enter()
    except HTTPException:
        return
    try:
        response = await client.get(endpoint, headers={"Authorization": f"Bearer {key}"})
        catalog = response.json() if response.status_code == 200 else None
        available = isinstance(catalog, dict) and bool(catalog.get("data"))
    except (httpx.RequestError, ValueError):
        available = False
    circuit.finish(epoch, not available)


async def watch(client, endpoint, key, circuit):
    while True:
        await probe(client, endpoint, key, circuit)
        await asyncio.sleep(10)
