from __future__ import annotations

import os

import httpx

from .incident import make_incident
from .store import IncidentStore


async def poll_failures(repo: str, token: str | None = None) -> list[str]:
    """Fetch recent failed workflow runs for *repo* and save them as incidents.

    Gated behind ENABLE_POLLING=true. Returns the list of incident IDs created
    or updated.

    Args:
        repo: "owner/repo" string.
        token: GitHub personal access token. Falls back to GITHUB_TOKEN env var.
    """
    if os.environ.get("ENABLE_POLLING", "").lower() != "true":
        return []

    auth_token = token or os.environ.get("GITHUB_TOKEN", "")
    headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    url = f"https://api.github.com/repos/{repo}/actions/runs"
    params = {"status": "failure", "per_page": "50"}

    store = IncidentStore()
    incident_ids: list[str] = []

    async with httpx.AsyncClient(headers=headers, timeout=30) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

    for run in data.get("workflow_runs", []):
        # Shape the run into a minimal webhook-like payload so we can reuse make_incident.
        fake_payload = {
            "action": "completed",
            "workflow_run": {
                "id": run["id"],
                "name": run["name"],
                "head_sha": run["head_sha"],
                "head_branch": run["head_branch"],
                "conclusion": run["conclusion"],
                "pull_requests": run.get("pull_requests") or [],
            },
            "repository": {
                "full_name": repo,
            },
        }
        incident = make_incident(fake_payload)
        store.save(incident)
        incident_ids.append(incident.id)

    return incident_ids
