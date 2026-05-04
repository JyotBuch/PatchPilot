from __future__ import annotations

import tempfile
from pathlib import Path

from src.validation.result import ValidationResult
from src.validation.store import ValidationStore


def _make(**overrides) -> ValidationResult:
    defaults = dict(
        incident_id="inc-001",
        status="pass",
        exit_code=0,
        stdout="1 passed",
        stderr="",
        validated_at="2024-01-01T00:00:00+00:00",
    )
    defaults.update(overrides)
    return ValidationResult(**defaults)


def _store() -> ValidationStore:
    return ValidationStore(db_path=Path(tempfile.mkdtemp()) / "test.db")


def test_get_missing_returns_none() -> None:
    assert _store().get("nonexistent") is None


def test_save_and_get_roundtrip() -> None:
    store = _store()
    r = _make()
    store.save(r)
    fetched = store.get(r.incident_id)
    assert fetched is not None
    assert fetched.status == "pass"
    assert fetched.stdout == "1 passed"


def test_upsert_overwrites() -> None:
    store = _store()
    store.save(_make(status="fail", exit_code=1))
    store.save(_make(status="pass", exit_code=0))
    assert store.get("inc-001").status == "pass"


def test_fail_result_roundtrip() -> None:
    store = _store()
    r = _make(status="fail", exit_code=1, stderr="AssertionError")
    store.save(r)
    fetched = store.get(r.incident_id)
    assert fetched.status == "fail"
    assert fetched.stderr == "AssertionError"
