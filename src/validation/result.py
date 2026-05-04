from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ValidationResult:
    incident_id: str
    status: str        # 'pass' | 'fail'
    exit_code: int
    stdout: str
    stderr: str
    validated_at: str  # ISO 8601 UTC
