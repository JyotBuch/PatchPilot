from __future__ import annotations

import sqlite3
from pathlib import Path

from .result import ReproResult

_DB_PATH = Path("incidents.db")

_DDL = """
CREATE TABLE IF NOT EXISTS repro_results (
    incident_id   TEXT PRIMARY KEY,
    exit_code     INTEGER NOT NULL,
    stdout        TEXT NOT NULL,
    stderr        TEXT NOT NULL,
    timed_out     INTEGER NOT NULL,
    reproduced_at TEXT NOT NULL
);
"""


def _connect(db_path: Path = _DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(_DDL)
    return conn


class ReproStore:
    def __init__(self, db_path: Path = _DB_PATH) -> None:
        self._db_path = db_path
        with _connect(db_path) as conn:
            conn.commit()

    def save(self, result: ReproResult) -> None:
        with _connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT INTO repro_results
                    (incident_id, exit_code, stdout, stderr, timed_out, reproduced_at)
                VALUES
                    (:incident_id, :exit_code, :stdout, :stderr, :timed_out, :reproduced_at)
                ON CONFLICT(incident_id) DO UPDATE SET
                    exit_code=excluded.exit_code,
                    stdout=excluded.stdout,
                    stderr=excluded.stderr,
                    timed_out=excluded.timed_out,
                    reproduced_at=excluded.reproduced_at
                """,
                {
                    "incident_id": result.incident_id,
                    "exit_code": result.exit_code,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "timed_out": int(result.timed_out),
                    "reproduced_at": result.reproduced_at,
                },
            )
            conn.commit()

    def get(self, incident_id: str) -> ReproResult | None:
        with _connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT * FROM repro_results WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        if row is None:
            return None
        return ReproResult(
            incident_id=row["incident_id"],
            exit_code=row["exit_code"],
            stdout=row["stdout"],
            stderr=row["stderr"],
            timed_out=bool(row["timed_out"]),
            reproduced_at=row["reproduced_at"],
        )
