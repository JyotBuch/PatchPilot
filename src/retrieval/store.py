from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .bundle import ChangedFile, FailureBundle

_DB_PATH = Path("incidents.db")

_DDL = """
CREATE TABLE IF NOT EXISTS failure_bundles (
    incident_id      TEXT PRIMARY KEY,
    failing_job      TEXT NOT NULL,
    failing_step     TEXT NOT NULL,
    failing_command  TEXT,
    log_window       TEXT NOT NULL,   -- JSON array of strings
    workflow_yaml    TEXT,
    changed_files    TEXT NOT NULL,   -- JSON array of objects
    source_snippets  TEXT NOT NULL,   -- JSON object
    fetched_at       TEXT NOT NULL
);
"""


def _connect(db_path: Path = _DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(_DDL)
    return conn


def _bundle_to_row(bundle: FailureBundle) -> dict:
    return {
        "incident_id": bundle.incident_id,
        "failing_job": bundle.failing_job,
        "failing_step": bundle.failing_step,
        "failing_command": bundle.failing_command,
        "log_window": json.dumps(bundle.log_window),
        "workflow_yaml": bundle.workflow_yaml,
        "changed_files": json.dumps(
            [{"filename": f.filename, "status": f.status, "patch": f.patch}
             for f in bundle.changed_files]
        ),
        "source_snippets": json.dumps(bundle.source_snippets),
        "fetched_at": bundle.fetched_at,
    }


def _row_to_bundle(row: sqlite3.Row) -> FailureBundle:
    return FailureBundle(
        incident_id=row["incident_id"],
        failing_job=row["failing_job"],
        failing_step=row["failing_step"],
        failing_command=row["failing_command"],
        log_window=json.loads(row["log_window"]),
        workflow_yaml=row["workflow_yaml"],
        changed_files=[
            ChangedFile(**f) for f in json.loads(row["changed_files"])
        ],
        source_snippets=json.loads(row["source_snippets"]),
        fetched_at=row["fetched_at"],
    )


class BundleStore:
    def __init__(self, db_path: Path = _DB_PATH) -> None:
        self._db_path = db_path
        with _connect(db_path) as conn:
            conn.commit()

    def save(self, bundle: FailureBundle) -> None:
        row = _bundle_to_row(bundle)
        with _connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT INTO failure_bundles
                    (incident_id, failing_job, failing_step, failing_command,
                     log_window, workflow_yaml, changed_files, source_snippets, fetched_at)
                VALUES
                    (:incident_id, :failing_job, :failing_step, :failing_command,
                     :log_window, :workflow_yaml, :changed_files, :source_snippets, :fetched_at)
                ON CONFLICT(incident_id) DO UPDATE SET
                    failing_job=excluded.failing_job,
                    failing_step=excluded.failing_step,
                    failing_command=excluded.failing_command,
                    log_window=excluded.log_window,
                    workflow_yaml=excluded.workflow_yaml,
                    changed_files=excluded.changed_files,
                    source_snippets=excluded.source_snippets,
                    fetched_at=excluded.fetched_at
                """,
                row,
            )
            conn.commit()

    def get(self, incident_id: str) -> FailureBundle | None:
        with _connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT * FROM failure_bundles WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        return _row_to_bundle(row) if row else None
