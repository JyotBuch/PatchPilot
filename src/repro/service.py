from __future__ import annotations

import logging

from src.ingestion.store import IncidentStore
from src.retrieval.bundle import FailureBundle

from .runner import reproduce
from .store import ReproStore

logger = logging.getLogger(__name__)


async def run(bundle: FailureBundle) -> None:
    """Reproduce the failure in Docker and persist a ReproResult.

    Reads the Incident from the store to get repo and sha.
    Sets incident status to 'failed' and re-raises on any error.
    """
    incident_store = IncidentStore()
    repro_store = ReproStore()

    incident = incident_store.get(bundle.incident_id)
    if incident is None:
        raise ValueError(f"incident {bundle.incident_id!r} not found in store")

    try:
        result = await reproduce(bundle, incident.repo, incident.sha)
    except Exception as exc:
        logger.error(
            "repro failed for incident %s: %s", bundle.incident_id, exc, exc_info=True
        )
        incident_store.update_status(bundle.incident_id, "failed")
        raise

    repro_store.save(result)
    return result
