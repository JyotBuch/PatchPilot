from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ReproResult:
    incident_id: str
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool
    reproduced_at: str  # ISO 8601 UTC
