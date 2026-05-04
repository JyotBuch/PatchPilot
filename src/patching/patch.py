from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class Patch:
    incident_id: str
    diff: str              # unified diff, or "insufficient_information"
    explanation: str
    affected_files: list[str]
    generated_at: str      # ISO 8601 UTC


def make_patch(
    incident_id: str,
    diff: str,
    explanation: str,
    affected_files: list[str],
) -> Patch:
    return Patch(
        incident_id=incident_id,
        diff=diff,
        explanation=explanation,
        affected_files=affected_files,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
