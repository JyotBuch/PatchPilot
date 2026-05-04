from __future__ import annotations

import logging

from src.ingestion.store import IncidentStore
from src.orchestration.costs import check_cost_limit, record_usage
from src.parsing.diagnosis import DiagnosisInput

from .llm import call_llm
from .report import DiagnosisReport
from .store import ReportStore

logger = logging.getLogger(__name__)


async def run(diagnosis: DiagnosisInput) -> DiagnosisReport:
    """Run LLM root-cause analysis and persist a DiagnosisReport.

    Enforces the per-incident LLM spend limit before calling the model.
    Sets incident status to 'failed' and re-raises on any error.
    """
    incident_store = IncidentStore()
    report_store = ReportStore()

    try:
        check_cost_limit(diagnosis.incident_id)
        report, prompt_tokens, completion_tokens = await call_llm(diagnosis)
        record_usage(diagnosis.incident_id, "analysis", prompt_tokens, completion_tokens)
    except Exception as exc:
        logger.error(
            "analysis failed for incident %s: %s", diagnosis.incident_id, exc, exc_info=True
        )
        incident_store.update_status(diagnosis.incident_id, "failed")
        raise

    report_store.save(report)
    return report
