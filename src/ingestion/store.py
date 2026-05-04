from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Literal

from .incident import Incident

_DB_PATH = Path("incidents.db")

_DDL = """
CREATE TABLE IF NOT EXISTS incidents (
    id           TEXT PRIMARY KEY,
    repo         TEXT NOT NULL,
    workflow_name TEXT NOT NULL,
    run_id       INTEGER NOT NULL,
    job_id       INTEGER,
    sha          TEXT NOT NULL,
    branch       TEXT NOT NULL,
    pr_number    INTEGER,
    status       TEXT NOT NULL,
    created_at   TEXT NOT NULL
);
"""


def _connect(db_path: Path = _DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(_DDL)
    return conn


def _row_to_incident(row: sqlite3.Row) -> Incident:
    return Incident(
        id=row["id"],
        repo=row["repo"],
        workflow_name=row["workflow_name"],
        run_id=row["run_id"],
        job_id=row["job_id"],
        sha=row["sha"],
        branch=row["branch"],
        pr_number=row["pr_number"],
        status=row["status"],
        created_at=row["created_at"],
    )


class IncidentStore:
    def __init__(self, db_path: Path = _DB_PATH) -> None:
        self._db_path = db_path
        with _connect(db_path) as conn:
            conn.commit()

    def save(self, incident: Incident) -> None:
        with _connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT INTO incidents
                    (id, repo, workflow_name, run_id, job_id, sha, branch, pr_number, status, created_at)
                VALUES
                    (:id, :repo, :workflow_name, :run_id, :job_id, :sha, :branch, :pr_number, :status, :created_at)
                ON CONFLICT(id) DO UPDATE SET
                    repo=excluded.repo,
                    workflow_name=excluded.workflow_name,
                    run_id=excluded.run_id,
                    job_id=excluded.job_id,
                    sha=excluded.sha,
                    branch=excluded.branch,
                    pr_number=excluded.pr_number,
                    status=excluded.status,
                    created_at=excluded.created_at
                """,
                {
                    "id": incident.id,
                    "repo": incident.repo,
                    "workflow_name": incident.workflow_name,
                    "run_id": incident.run_id,
                    "job_id": incident.job_id,
                    "sha": incident.sha,
                    "branch": incident.branch,
                    "pr_number": incident.pr_number,
                    "status": incident.status,
                    "created_at": incident.created_at,
                },
            )
            conn.commit()

    def get(self, incident_id: str) -> Incident | None:
        with _connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT * FROM incidents WHERE id = ?", (incident_id,)
            ).fetchone()
        return _row_to_incident(row) if row else None

    def list_pending(self) -> list[Incident]:
        with _connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM incidents WHERE status = 'pending' ORDER BY created_at"
            ).fetchall()
        return [_row_to_incident(r) for r in rows]

    def update_status(
        self,
        incident_id: str,
        status: Literal["pending", "processing", "done", "failed"],
    ) -> None:
        with _connect(self._db_path) as conn:
            conn.execute(
                "UPDATE incidents SET status = ? WHERE id = ?",
                (status, incident_id),
            )
            conn.commit()

    def update_job_id(self, incident_id: str, job_id: int) -> None:
        with _connect(self._db_path) as conn:
            conn.execute(
                "UPDATE incidents SET job_id = ? WHERE id = ?",
                (job_id, incident_id),
            )
            conn.commit()
