from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal


@dataclass
class Incident:
    id: str
    repo: str
    workflow_name: str
    run_id: int
    job_id: int | None
    sha: str
    branch: str
    pr_number: int | None
    status: Literal["pending", "processing", "done", "failed"]
    created_at: str  # ISO 8601


def _make_id(repo: str, workflow_name: str, sha: str) -> str:
    raw = f"{repo}:{workflow_name}:{sha}"
    return hashlib.sha256(raw.encode()).hexdigest()


def make_incident(payload: dict) -> Incident:
    """Map a raw workflow_run webhook payload to an Incident."""
    run: dict = payload["workflow_run"]

    repo: str = payload["repository"]["full_name"]
    workflow_name: str = run["name"]
    run_id: int = run["id"]
    sha: str = run["head_sha"]
    branch: str = run["head_branch"]

    pr_number: int | None = None
    pull_requests = run.get("pull_requests") or []
    if pull_requests:
        pr_number = pull_requests[0]["number"]

    return Incident(
        id=_make_id(repo, workflow_name, sha),
        repo=repo,
        workflow_name=workflow_name,
        run_id=run_id,
        job_id=None,
        sha=sha,
        branch=branch,
        pr_number=pr_number,
        status="pending",
        created_at=datetime.now(timezone.utc).isoformat(),
    )
