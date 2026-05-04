from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .patch import Patch

_DB_PATH = Path("incidents.db")

_DDL = """
CREATE TABLE IF NOT EXISTS patches (
    incident_id  TEXT PRIMARY KEY,
    diff         TEXT NOT NULL,
    explanation  TEXT NOT NULL,
    affected_files TEXT NOT NULL,  -- JSON array
    generated_at TEXT NOT NULL
);
"""


def _connect(db_path: Path = _DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(_DDL)
    return conn


class PatchStore:
    def __init__(self, db_path: Path = _DB_PATH) -> None:
        self._db_path = db_path
        with _connect(db_path) as conn:
            conn.commit()

    def save(self, patch: Patch) -> None:
        with _connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT INTO patches
                    (incident_id, diff, explanation, affected_files, generated_at)
                VALUES
                    (:incident_id, :diff, :explanation, :affected_files, :generated_at)
                ON CONFLICT(incident_id) DO UPDATE SET
                    diff=excluded.diff,
                    explanation=excluded.explanation,
                    affected_files=excluded.affected_files,
                    generated_at=excluded.generated_at
                """,
                {
                    "incident_id": patch.incident_id,
                    "diff": patch.diff,
                    "explanation": patch.explanation,
                    "affected_files": json.dumps(patch.affected_files),
                    "generated_at": patch.generated_at,
                },
            )
            conn.commit()

    def get(self, incident_id: str) -> Patch | None:
        with _connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT * FROM patches WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        if row is None:
            return None
        return Patch(
            incident_id=row["incident_id"],
            diff=row["diff"],
            explanation=row["explanation"],
            affected_files=json.loads(row["affected_files"]),
            generated_at=row["generated_at"],
        )
