from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .report import DiagnosisReport

_DB_PATH = Path("incidents.db")

_DDL = """
CREATE TABLE IF NOT EXISTS diagnosis_reports (
    incident_id          TEXT PRIMARY KEY,
    probable_root_cause  TEXT NOT NULL,
    confidence           REAL NOT NULL,
    affected_files       TEXT NOT NULL,  -- JSON array
    fix_plan             TEXT NOT NULL
);
"""


def _connect(db_path: Path = _DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(_DDL)
    return conn


class ReportStore:
    def __init__(self, db_path: Path = _DB_PATH) -> None:
        self._db_path = db_path
        with _connect(db_path) as conn:
            conn.commit()

    def save(self, report: DiagnosisReport) -> None:
        with _connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT INTO diagnosis_reports
                    (incident_id, probable_root_cause, confidence, affected_files, fix_plan)
                VALUES
                    (:incident_id, :probable_root_cause, :confidence, :affected_files, :fix_plan)
                ON CONFLICT(incident_id) DO UPDATE SET
                    probable_root_cause=excluded.probable_root_cause,
                    confidence=excluded.confidence,
                    affected_files=excluded.affected_files,
                    fix_plan=excluded.fix_plan
                """,
                {
                    "incident_id": report.incident_id,
                    "probable_root_cause": report.probable_root_cause,
                    "confidence": report.confidence,
                    "affected_files": json.dumps(report.affected_files),
                    "fix_plan": report.fix_plan,
                },
            )
            conn.commit()

    def get(self, incident_id: str) -> DiagnosisReport | None:
        with _connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT * FROM diagnosis_reports WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        if row is None:
            return None
        return DiagnosisReport(
            incident_id=row["incident_id"],
            probable_root_cause=row["probable_root_cause"],
            confidence=row["confidence"],
            affected_files=json.loads(row["affected_files"]),
            fix_plan=row["fix_plan"],
        )
