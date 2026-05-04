from __future__ import annotations

import tempfile
from pathlib import Path

from src.analysis.report import DiagnosisReport
from src.analysis.store import ReportStore


def _make_report(**overrides) -> DiagnosisReport:
    defaults = dict(
        incident_id="inc-001",
        probable_root_cause="test_multiply asserts 4 == 5",
        confidence=0.9,
        affected_files=["tests/test_math.py"],
        fix_plan="Change expected value from 5 to 4",
    )
    defaults.update(overrides)
    return DiagnosisReport(**defaults)


def _store() -> ReportStore:
    tmp = tempfile.mkdtemp()
    return ReportStore(db_path=Path(tmp) / "test.db")


def test_get_missing_returns_none() -> None:
    assert _store().get("nonexistent") is None


def test_save_and_get_roundtrip() -> None:
    store = _store()
    r = _make_report()
    store.save(r)
    fetched = store.get(r.incident_id)
    assert fetched is not None
    assert fetched.incident_id == r.incident_id
    assert fetched.probable_root_cause == r.probable_root_cause
    assert fetched.confidence == r.confidence
    assert fetched.affected_files == r.affected_files
    assert fetched.fix_plan == r.fix_plan


def test_insufficient_information_roundtrip() -> None:
    store = _store()
    r = _make_report(
        probable_root_cause="insufficient_information",
        fix_plan="insufficient_information",
        confidence=0.0,
        affected_files=[],
    )
    store.save(r)
    fetched = store.get(r.incident_id)
    assert fetched.probable_root_cause == "insufficient_information"
    assert fetched.fix_plan == "insufficient_information"
    assert fetched.affected_files == []


def test_upsert_overwrites() -> None:
    store = _store()
    store.save(_make_report(confidence=0.5))
    store.save(_make_report(confidence=0.95))
    fetched = store.get("inc-001")
    assert fetched.confidence == 0.95


def test_empty_affected_files() -> None:
    store = _store()
    r = _make_report(affected_files=[])
    store.save(r)
    assert store.get(r.incident_id).affected_files == []
