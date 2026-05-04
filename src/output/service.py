from __future__ import annotations

import logging

from src.analysis.store import ReportStore
from src.ingestion.store import IncidentStore
from src.patching.store import PatchStore

from .formatter import format_pr_comment
from .github import post_pr_comment

logger = logging.getLogger(__name__)


async def run(incident_id: str) -> None:
    """Post the validated patch to GitHub as a PR comment.

    Skips silently if the incident has no associated PR.
    """
    incident = IncidentStore().get(incident_id)
    report = ReportStore().get(incident_id)
    patch = PatchStore().get(incident_id)

    if not (incident and report and patch):
        raise ValueError(f"missing data for incident {incident_id!r}")

    if incident.pr_number is None:
        logger.info("incident %s has no PR — skipping GitHub output", incident_id)
        return

    body = format_pr_comment(report, patch)
    await post_pr_comment(incident.repo, incident.pr_number, body)
