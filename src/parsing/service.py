from __future__ import annotations

import logging

from src.ingestion.store import IncidentStore
from src.repro.result import ReproResult
from src.retrieval.bundle import FailureBundle

from .diagnosis import DiagnosisInput, make_diagnosis_input
from .store import DiagnosisStore

logger = logging.getLogger(__name__)


def run(bundle: FailureBundle, result: ReproResult) -> DiagnosisInput:
    """Parse failure evidence and persist a DiagnosisInput.

    Sets incident status to 'failed' and re-raises on any error.
    """
    incident_store = IncidentStore()
    diagnosis_store = DiagnosisStore()

    try:
        diagnosis = make_diagnosis_input(bundle, result)
    except Exception as exc:
        logger.error(
            "parsing failed for incident %s: %s", bundle.incident_id, exc, exc_info=True
        )
        incident_store.update_status(bundle.incident_id, "failed")
        raise

    diagnosis_store.save(diagnosis)
    return diagnosis
