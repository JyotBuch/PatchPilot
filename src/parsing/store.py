from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .diagnosis import DiagnosisInput

_DB_PATH = Path("incidents.db")

_DDL = """
CREATE TABLE IF NOT EXISTS diagnosis_inputs (
    incident_id     TEXT PRIMARY KEY,
    error_type      TEXT NOT NULL,
    top_lines       TEXT NOT NULL,  -- JSON array of strings
    suspected_files TEXT NOT NULL,  -- JSON array of strings
    code_context    TEXT NOT NULL   -- JSON object
);
"""


def _connect(db_path: Path = _DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(_DDL)
    return conn


class DiagnosisStore:
    def __init__(self, db_path: Path = _DB_PATH) -> None:
        self._db_path = db_path
        with _connect(db_path) as conn:
            conn.commit()

    def save(self, diagnosis: DiagnosisInput) -> None:
        with _connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT INTO diagnosis_inputs
                    (incident_id, error_type, top_lines, suspected_files, code_context)
                VALUES
                    (:incident_id, :error_type, :top_lines, :suspected_files, :code_context)
                ON CONFLICT(incident_id) DO UPDATE SET
                    error_type=excluded.error_type,
                    top_lines=excluded.top_lines,
                    suspected_files=excluded.suspected_files,
                    code_context=excluded.code_context
                """,
                {
                    "incident_id": diagnosis.incident_id,
                    "error_type": diagnosis.error_type,
                    "top_lines": json.dumps(diagnosis.top_lines),
                    "suspected_files": json.dumps(diagnosis.suspected_files),
                    "code_context": json.dumps(diagnosis.code_context),
                },
            )
            conn.commit()

    def get(self, incident_id: str) -> DiagnosisInput | None:
        with _connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT * FROM diagnosis_inputs WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        if row is None:
            return None
        return DiagnosisInput(
            incident_id=row["incident_id"],
            error_type=row["error_type"],
            top_lines=json.loads(row["top_lines"]),
            suspected_files=json.loads(row["suspected_files"]),
            code_context=json.loads(row["code_context"]),
        )
