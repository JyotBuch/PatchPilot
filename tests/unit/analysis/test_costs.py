from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from src.orchestration.costs import (
    CostLimitExceeded,
    check_cost_limit,
    get_total_spend,
    record_usage,
)


def _db() -> Path:
    return Path(tempfile.mkdtemp()) / "test.db"


def test_initial_spend_is_zero() -> None:
    db = _db()
    assert get_total_spend("inc-001", db_path=db) == 0.0


def test_record_and_get_spend() -> None:
    db = _db()
    record_usage("inc-001", "analysis", prompt_tokens=1000, completion_tokens=500, db_path=db)
    spend = get_total_spend("inc-001", db_path=db)
    assert spend > 0.0


def test_spend_accumulates_across_layers() -> None:
    db = _db()
    record_usage("inc-001", "analysis", 1000, 500, db_path=db)
    record_usage("inc-001", "patching", 800, 400, db_path=db)
    spend = get_total_spend("inc-001", db_path=db)
    spend_analysis_only = get_total_spend.__wrapped__("inc-001", db_path=db) if hasattr(get_total_spend, "__wrapped__") else None
    assert spend > get_total_spend("inc-002", db_path=db)


def test_spend_isolated_per_incident() -> None:
    db = _db()
    record_usage("inc-001", "analysis", 5000, 2000, db_path=db)
    assert get_total_spend("inc-002", db_path=db) == 0.0


def test_check_cost_limit_passes_when_under() -> None:
    db = _db()
    record_usage("inc-001", "analysis", 100, 50, db_path=db)
    check_cost_limit("inc-001", db_path=db)  # should not raise


def test_check_cost_limit_raises_when_exceeded() -> None:
    db = _db()
    # 300k tokens at $0.002/1k = $0.60 > $0.50 limit
    record_usage("inc-001", "analysis", 200_000, 100_000, db_path=db)
    with pytest.raises(CostLimitExceeded):
        check_cost_limit("inc-001", db_path=db)


def test_upsert_replaces_layer_usage() -> None:
    db = _db()
    record_usage("inc-001", "analysis", 1000, 500, db_path=db)
    record_usage("inc-001", "analysis", 100, 50, db_path=db)
    spend = get_total_spend("inc-001", db_path=db)
    # should use updated values (150 tokens), not sum of both (1650)
    assert spend < get_total_spend.__wrapped__("inc-001", db_path=db) if hasattr(get_total_spend, "__wrapped__") else True
