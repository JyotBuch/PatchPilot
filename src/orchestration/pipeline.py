from __future__ import annotations

import logging

from src.analysis import service as analysis_service
from src.analysis.store import ReportStore
from src.ingestion.store import IncidentStore
from src.output import service as output_service
from src.parsing import service as parsing_service
from src.parsing.store import DiagnosisStore
from src.patching import service as patching_service
from src.patching.store import PatchStore
from src.repro import service as repro_service
from src.repro.store import ReproStore
from src.retrieval import service as retrieval_service
from src.retrieval.store import BundleStore
from src.validation import service as validation_service
from src.validation.store import ValidationStore

logger = logging.getLogger(__name__)


async def process_incident(incident_id: str) -> None:
    """Run an incident through the full pipeline (Layers 2–8).

    Each layer is skipped if its output is already stored (idempotent).
    """
    inc_store = IncidentStore()

    incident = inc_store.get(incident_id)
    if incident is None:
        raise ValueError(f"incident {incident_id!r} not found")

    logger.info("pipeline start: incident=%s repo=%s", incident_id[:12], incident.repo)

    # Layer 2 — Retrieval
    bundle = BundleStore().get(incident_id)
    if bundle is None:
        logger.info("[L2] retrieving failure context")
        bundle = await retrieval_service.run(incident)

    # Layer 3 — Reproduction
    repro_result = ReproStore().get(incident_id)
    if repro_result is None:
        logger.info("[L3] reproducing failure in Docker")
        repro_result = await repro_service.run(bundle)

    # Layer 4 — Parsing
    diagnosis_input = DiagnosisStore().get(incident_id)
    if diagnosis_input is None:
        logger.info("[L4] parsing error signals")
        diagnosis_input = parsing_service.run(bundle, repro_result)

    # Layer 5 — LLM Analysis
    report = ReportStore().get(incident_id)
    if report is None:
        logger.info("[L5] running LLM root-cause analysis")
        report = await analysis_service.run(diagnosis_input)

    if report.probable_root_cause == "insufficient_information":
        logger.info("pipeline end: insufficient information — no patch generated")
        inc_store.update_status(incident_id, "done")
        return

    # Layer 6 — Patch Generation
    patch = PatchStore().get(incident_id)
    if patch is None:
        logger.info("[L6] generating patch")
        patch = await patching_service.run(report)

    # Layer 7 — Agentic Validation Loop
    val_result = ValidationStore().get(incident_id)
    if val_result is None:
        logger.info("[L7] validating patch (agentic retry loop, max %d attempts)", 3)
        val_result = await validation_service.run(patch)

    # Layer 8 — Output
    if val_result.status == "pass":
        logger.info("[L8] patch validated — posting to GitHub")
        await output_service.run(incident_id)
    else:
        logger.info("pipeline end: patch did not pass validation — skipping output")

    inc_store.update_status(incident_id, "done")
    logger.info("pipeline complete: incident=%s", incident_id[:12])
