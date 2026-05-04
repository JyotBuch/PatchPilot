from __future__ import annotations

import tempfile
from pathlib import Path

from src.parsing.diagnosis import DiagnosisInput
from src.parsing.store import DiagnosisStore


def _make_diagnosis(**overrides) -> DiagnosisInput:
    defaults = dict(
        incident_id="inc-001",
        error_type="test_failure",
        top_lines=["##[error]FAILED tests/test_foo.py", "AssertionError: assert 1 == 2"],
        suspected_files=["tests/test_foo.py"],
        code_context={"tests/test_foo.py": "def test_foo(): assert False"},
    )
    defaults.update(overrides)
    return DiagnosisInput(**defaults)


def _store() -> DiagnosisStore:
    tmp = tempfile.mkdtemp()
    return DiagnosisStore(db_path=Path(tmp) / "test.db")


def test_get_missing_returns_none() -> None:
    store = _store()
    assert store.get("nonexistent") is None


def test_save_and_get_roundtrip() -> None:
    store = _store()
    d = _make_diagnosis()
    store.save(d)
    fetched = store.get(d.incident_id)
    assert fetched is not None
    assert fetched.incident_id == d.incident_id
    assert fetched.error_type == d.error_type
    assert fetched.top_lines == d.top_lines
    assert fetched.suspected_files == d.suspected_files
    assert fetched.code_context == d.code_context


def test_upsert_overwrites() -> None:
    store = _store()
    store.save(_make_diagnosis(error_type="test_failure"))
    store.save(_make_diagnosis(error_type="build_error"))
    fetched = store.get("inc-001")
    assert fetched.error_type == "build_error"


def test_empty_lists_and_dict() -> None:
    store = _store()
    d = _make_diagnosis(top_lines=[], suspected_files=[], code_context={})
    store.save(d)
    fetched = store.get(d.incident_id)
    assert fetched.top_lines == []
    assert fetched.suspected_files == []
    assert fetched.code_context == {}
