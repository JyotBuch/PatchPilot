from __future__ import annotations

import asyncio
import logging

from src.ingestion.incident import Incident
from src.ingestion.store import IncidentStore

from . import pipeline

logger = logging.getLogger(__name__)


async def _process_one(incident: Incident) -> None:
    logger.info("worker: picked up incident %s (%s)", incident.id[:12], incident.workflow_name)
    try:
        await pipeline.process_incident(incident.id)
    except Exception as exc:
        logger.error(
            "worker: incident %s failed: %s", incident.id[:12], exc, exc_info=True
        )


async def run_worker(poll_interval: float = 5.0) -> None:
    """Poll for pending incidents and process them one at a time."""
    store = IncidentStore()
    logger.info("worker started (poll_interval=%.1fs)", poll_interval)
    while True:
        pending = store.list_pending()
        for incident in pending:
            await _process_one(incident)
        await asyncio.sleep(poll_interval)
