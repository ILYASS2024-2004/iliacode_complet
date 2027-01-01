import asyncio
import json
from contextlib import aclosing

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..config import mode
from ..operations.resilience import bounded_chat
from ..orchestration.chat_service import prepare_chat
from ..orchestration.orchestrateur import Chat, provider, update_memory
from ..storage.audit import clean
from .routes_memory import owner, resolve_request_role

router = APIRouter(prefix="/api/chat")


def pipeline(req, user, tasks):
    return prepare_chat(req, user, tasks, provider, update_memory)


@router.post("")
async def chat(request: Request, req: Chat, tasks: BackgroundTasks, user=Depends(owner)):
    req.role = resolve_request_role(request, req.role)
    try:
        events = await bounded_chat(request.app.state.capacity, pipeline, req, user, tasks, mode())
        async with aclosing(events):
            async for kind, data in events:
                if kind == "done":
                    return data
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "Provider unavailable") from exc


@router.post("/stream")
async def stream(request: Request, req: Chat, tasks: BackgroundTasks, user=Depends(owner)):
    req.role = resolve_request_role(request, req.role)
    events = await bounded_chat(request.app.state.capacity, pipeline, req, user, tasks, mode())

    async def frames():
        try:
            async for kind, data in events:
                yield f"event: {kind}\ndata: {json.dumps(data)}\n\n"
        except asyncio.CancelledError:
            raise
        except HTTPException as exc:
            detail = clean(str(exc.detail))
            yield f"event: error\ndata: {json.dumps(detail)}\n\n"
        except Exception:
            yield 'event: error\ndata: "Unable to complete generation"\n\n'

        finally:
            await events.aclose()

    return StreamingResponse(
        frames(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )
