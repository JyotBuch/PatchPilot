from __future__ import annotations

import logging

from src.analysis.report import DiagnosisReport
from src.ingestion.store import IncidentStore
from src.orchestration.costs import check_cost_limit, record_usage
from src.retrieval.store import BundleStore

from .llm import call_llm
from .patch import Patch
from .store import PatchStore

logger = logging.getLogger(__name__)


async def run(report: DiagnosisReport) -> Patch:
    """Generate a patch from the diagnosis report and persist it.

    Fetches the FailureBundle for source code context.
    Enforces the per-incident LLM spend limit before calling the model.
    Sets incident status to 'failed' and re-raises on any error.
    """
    incident_store = IncidentStore()
    bundle_store = BundleStore()
    patch_store = PatchStore()

    bundle = bundle_store.get(report.incident_id)
    code_context: dict[str, str] = {}
    if bundle is not None:
        code_context = {
            f: bundle.source_snippets[f]
            for f in report.affected_files
            if f in bundle.source_snippets
        }

    try:
        check_cost_limit(report.incident_id)
        patch, prompt_tokens, completion_tokens = await call_llm(report, code_context)
        record_usage(report.incident_id, "patching", prompt_tokens, completion_tokens)
    except Exception as exc:
        logger.error(
            "patching failed for incident %s: %s", report.incident_id, exc, exc_info=True
        )
        incident_store.update_status(report.incident_id, "failed")
        raise

    patch_store.save(patch)
    return patch
