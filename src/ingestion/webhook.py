from __future__ import annotations

import json
import os

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request, Response

from .incident import make_incident
from .store import IncidentStore
from .verify import verify_signature

router = APIRouter()
_store = IncidentStore()


def _process_event(payload: dict) -> None:
    incident = make_incident(payload)
    _store.save(incident)


@router.post("/webhook")
async def webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: str = Header(default=""),
    x_github_event: str = Header(default=""),
) -> Response:
    body = await request.body()

    secret = os.environ.get("GITHUB_WEBHOOK_SECRET", "")
    if not verify_signature(body, secret, x_hub_signature_256):
        raise HTTPException(status_code=400, detail="Invalid signature")

    if x_github_event != "workflow_run":
        return Response(status_code=204)

    payload: dict = json.loads(body)

    if payload.get("action") != "completed" or payload.get("workflow_run", {}).get("conclusion") != "failure":
        return Response(status_code=204)

    background_tasks.add_task(_process_event, payload)
    return Response(status_code=200)
