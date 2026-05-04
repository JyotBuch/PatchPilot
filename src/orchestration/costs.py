from __future__ import annotations

import sqlite3
from pathlib import Path

from .limits import MAX_LLM_SPEND_USD

_DB_PATH = Path("incidents.db")
_COST_PER_1K_TOKENS: float = 0.002

_DDL = """
CREATE TABLE IF NOT EXISTS llm_costs (
    incident_id       TEXT NOT NULL,
    layer             TEXT NOT NULL,
    prompt_tokens     INTEGER NOT NULL,
    completion_tokens INTEGER NOT NULL,
    PRIMARY KEY (incident_id, layer)
);
"""


class CostLimitExceeded(Exception):
    pass


def _connect(db_path: Path = _DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(_DDL)
    return conn


def record_usage(
    incident_id: str,
    layer: str,
    prompt_tokens: int,
    completion_tokens: int,
    db_path: Path = _DB_PATH,
) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO llm_costs (incident_id, layer, prompt_tokens, completion_tokens)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(incident_id, layer) DO UPDATE SET
                prompt_tokens=excluded.prompt_tokens,
                completion_tokens=excluded.completion_tokens
            """,
            (incident_id, layer, prompt_tokens, completion_tokens),
        )
        conn.commit()


def get_total_spend(incident_id: str, db_path: Path = _DB_PATH) -> float:
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT prompt_tokens, completion_tokens FROM llm_costs WHERE incident_id = ?",
            (incident_id,),
        ).fetchall()
    total_tokens = sum(r["prompt_tokens"] + r["completion_tokens"] for r in rows)
    return total_tokens / 1000 * _COST_PER_1K_TOKENS


def check_cost_limit(incident_id: str, db_path: Path = _DB_PATH) -> None:
    total = get_total_spend(incident_id, db_path)
    if total >= MAX_LLM_SPEND_USD:
        raise CostLimitExceeded(
            f"incident {incident_id!r} exceeded ${MAX_LLM_SPEND_USD:.2f} LLM spend limit"
            f" (current: ${total:.4f})"
        )
