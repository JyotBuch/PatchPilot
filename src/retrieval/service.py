from __future__ import annotations

import logging

from src.ingestion.incident import Incident
from src.ingestion.store import IncidentStore

from .bundle import FailureBundle, make_bundle
from .client import make_github_client
from .context import fetch_pr_files, fetch_source_snippets, fetch_workflow_yaml
from .jobs import fetch_failed_job
from .logs import fetch_job_logs, get_log_window
from .store import BundleStore

logger = logging.getLogger(__name__)


async def run(incident: Incident) -> FailureBundle:
    """Retrieve all failure context for *incident* and persist a FailureBundle.

    Side-effects:
    - Updates incident.job_id in the store.
    - Sets incident status to 'processing' at start.
    - Sets incident status to 'failed' and re-raises on any fetch error.

    Returns the assembled FailureBundle.
    """
    incident_store = IncidentStore()
    bundle_store = BundleStore()

    incident_store.update_status(incident.id, "processing")
    owner, repo_name = incident.repo.split("/", 1)

    try:
        async with make_github_client() as client:
            # 1. Find the failed job and step
            job_info = await fetch_failed_job(client, incident.repo, incident.run_id)
            incident_store.update_job_id(incident.id, job_info.job_id)

            # 2. Fetch and slice logs
            raw_log = await fetch_job_logs(client, incident.repo, job_info.job_id)
            log_window, command = get_log_window(raw_log, job_info.step_name)

            # 3. Fetch surrounding context (all concurrent-friendly, done sequentially
            #    here to keep error attribution clear)
            workflow_yaml = await fetch_workflow_yaml(
                client, incident.repo, incident.run_id, incident.sha
            )

            changed_files = []
            if incident.pr_number is not None:
                changed_files = await fetch_pr_files(
                    client, incident.repo, incident.pr_number
                )

            source_snippets = await fetch_source_snippets(
                client, incident.repo, incident.sha, log_window
            )

    except Exception as exc:
        logger.error(
            "retrieval failed for incident %s: %s", incident.id, exc, exc_info=True
        )
        incident_store.update_status(incident.id, "failed")
        raise

    bundle = make_bundle(
        incident_id=incident.id,
        failing_job=job_info.job_name,
        failing_step=job_info.step_name,
        failing_command=command,
        log_window=log_window,
        workflow_yaml=workflow_yaml,
        changed_files=changed_files,
        source_snippets=source_snippets,
    )
    bundle_store.save(bundle)
    return bundle
