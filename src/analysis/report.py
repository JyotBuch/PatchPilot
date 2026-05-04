from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DiagnosisReport:
    incident_id: str
    probable_root_cause: str  # or the literal string "insufficient_information"
    confidence: float          # 0.0–1.0
    affected_files: list[str]
    fix_plan: str              # or the literal string "insufficient_information"
