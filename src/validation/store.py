from __future__ import annotations

import sqlite3
from pathlib import Path

from .result import ValidationResult

_DB_PATH = Path("incidents.db")

_DDL = """
CREATE TABLE IF NOT EXISTS validation_results (
    incident_id  TEXT PRIMARY KEY,
    status       TEXT NOT NULL,
    exit_code    INTEGER NOT NULL,
    stdout       TEXT NOT NULL,
    stderr       TEXT NOT NULL,
    validated_at TEXT NOT NULL
);
"""


def _connect(db_path: Path = _DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(_DDL)
    return conn


class ValidationStore:
    def __init__(self, db_path: Path = _DB_PATH) -> None:
        self._db_path = db_path
        with _connect(db_path) as conn:
            conn.commit()

    def save(self, result: ValidationResult) -> None:
        with _connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT INTO validation_results
                    (incident_id, status, exit_code, stdout, stderr, validated_at)
                VALUES
                    (:incident_id, :status, :exit_code, :stdout, :stderr, :validated_at)
                ON CONFLICT(incident_id) DO UPDATE SET
                    status=excluded.status,
                    exit_code=excluded.exit_code,
                    stdout=excluded.stdout,
                    stderr=excluded.stderr,
                    validated_at=excluded.validated_at
                """,
                {
                    "incident_id": result.incident_id,
                    "status": result.status,
                    "exit_code": result.exit_code,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "validated_at": result.validated_at,
                },
            )
            conn.commit()

    def get(self, incident_id: str) -> ValidationResult | None:
        with _connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT * FROM validation_results WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        if row is None:
            return None
        return ValidationResult(
            incident_id=row["incident_id"],
            status=row["status"],
            exit_code=row["exit_code"],
            stdout=row["stdout"],
            stderr=row["stderr"],
            validated_at=row["validated_at"],
        )
