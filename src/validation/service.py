from __future__ import annotations

import logging
from datetime import datetime, timezone

from src.analysis.store import ReportStore
from src.ingestion.store import IncidentStore
from src.patching.patch import Patch
from src.patching.store import PatchStore
from src.retrieval.store import BundleStore

from .loop import validate_with_retry
from .result import ValidationResult
from .store import ValidationStore

logger = logging.getLogger(__name__)


async def run(patch: Patch) -> ValidationResult:
    """Validate the patch with an agentic retry loop and persist the result.

    If patch.diff is 'insufficient_information', immediately returns a fail result.
    Sets incident status to 'failed' and re-raises on unexpected errors.
    """
    incident_store = IncidentStore()
    val_store = ValidationStore()

    if patch.diff == "insufficient_information":
        result = ValidationResult(
            incident_id=patch.incident_id,
            status="fail",
            exit_code=-1,
            stdout="",
            stderr="Patch was 'insufficient_information' — skipped.",
            validated_at=datetime.now(timezone.utc).isoformat(),
        )
        val_store.save(result)
        return result

    incident = incident_store.get(patch.incident_id)
    bundle = BundleStore().get(patch.incident_id)
    report = ReportStore().get(patch.incident_id)

    if not (incident and bundle and report):
        raise ValueError(
            f"incident {patch.incident_id!r}: missing incident, bundle, or report in store"
        )

    try:
        final_patch, result = await validate_with_retry(
            patch, report, bundle, incident.repo, incident.sha
        )
    except Exception as exc:
        logger.error(
            "validation failed for incident %s: %s", patch.incident_id, exc, exc_info=True
        )
        incident_store.update_status(patch.incident_id, "failed")
        raise

    PatchStore().save(final_patch)
    val_store.save(result)
    return result
