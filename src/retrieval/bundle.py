from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal


@dataclass
class ChangedFile:
    filename: str
    status: str  # "added" | "modified" | "removed" | "renamed"
    patch: str | None


@dataclass
class FailureBundle:
    incident_id: str
    failing_job: str
    failing_step: str
    failing_command: str | None
    log_window: list[str]
    workflow_yaml: str | None
    changed_files: list[ChangedFile] = field(default_factory=list)
    source_snippets: dict[str, str] = field(default_factory=dict)
    fetched_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def make_bundle(
    *,
    incident_id: str,
    failing_job: str,
    failing_step: str,
    failing_command: str | None,
    log_window: list[str],
    workflow_yaml: str | None,
    changed_files: list[ChangedFile],
    source_snippets: dict[str, str],
) -> FailureBundle:
    """Pure factory function — assembles a FailureBundle from retrieved data."""
    return FailureBundle(
        incident_id=incident_id,
        failing_job=failing_job,
        failing_step=failing_step,
        failing_command=failing_command,
        log_window=log_window,
        workflow_yaml=workflow_yaml,
        changed_files=changed_files,
        source_snippets=source_snippets,
        fetched_at=datetime.now(timezone.utc).isoformat(),
    )
