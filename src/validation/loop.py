from __future__ import annotations

import logging

from src.analysis.report import DiagnosisReport
from src.orchestration.costs import CostLimitExceeded, check_cost_limit, record_usage
from src.orchestration.limits import MAX_VALIDATION_ATTEMPTS
from src.patching.llm import call_llm as patching_call_llm
from src.patching.patch import Patch
from src.patching.store import PatchStore
from src.retrieval.bundle import FailureBundle

from .result import ValidationResult
from .runner import run_validation

logger = logging.getLogger(__name__)


async def validate_with_retry(
    patch: Patch,
    report: DiagnosisReport,
    bundle: FailureBundle,
    repo: str,
    sha: str,
) -> tuple[Patch, ValidationResult]:
    """Apply the patch, test it, and refine with LLM if it fails.

    Returns the final (possibly refined) patch and its validation result.
    Each retry re-calls the LLM with the previous diff and failure output as context.
    """
    code_context = {
        f: bundle.source_snippets[f]
        for f in report.affected_files
        if f in bundle.source_snippets
    }

    current_patch = patch
    last_result: ValidationResult | None = None

    for attempt in range(1, MAX_VALIDATION_ATTEMPTS + 1):
        result = await run_validation(
            current_patch, repo, sha, bundle.failing_command
        )
        last_result = result

        logger.info(
            "validation attempt %d/%d for incident %s: %s (exit_code=%d)",
            attempt, MAX_VALIDATION_ATTEMPTS, patch.incident_id,
            result.status, result.exit_code,
        )

        if result.status == "pass":
            return current_patch, result

        if attempt == MAX_VALIDATION_ATTEMPTS:
            logger.info(
                "incident %s exhausted %d validation attempts — giving up",
                patch.incident_id, MAX_VALIDATION_ATTEMPTS,
            )
            break

        try:
            check_cost_limit(patch.incident_id)
        except CostLimitExceeded:
            logger.warning(
                "incident %s hit cost limit during validation loop — stopping at attempt %d",
                patch.incident_id, attempt,
            )
            break

        validation_output = (result.stdout + "\n" + result.stderr).strip()
        logger.info(
            "incident %s attempt %d failed — requesting LLM patch refinement",
            patch.incident_id, attempt,
        )

        refined_patch, pt, ct = await patching_call_llm(
            report,
            code_context,
            previous_diff=current_patch.diff,
            validation_output=validation_output,
        )
        record_usage(patch.incident_id, f"patching_retry_{attempt}", pt, ct)
        PatchStore().save(refined_patch)
        current_patch = refined_patch

    assert last_result is not None
    return current_patch, last_result
