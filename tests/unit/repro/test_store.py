from __future__ import annotations

import tempfile
from pathlib import Path

from src.repro.result import ReproResult
from src.repro.store import ReproStore


def _make_result(**overrides) -> ReproResult:
    defaults = dict(
        incident_id="inc-001",
        exit_code=1,
        stdout="FAILED",
        stderr="traceback here",
        timed_out=False,
        reproduced_at="2024-01-01T00:00:00+00:00",
    )
    defaults.update(overrides)
    return ReproResult(**defaults)


def _store() -> tuple[ReproStore, Path]:
    tmp = tempfile.mkdtemp()
    db = Path(tmp) / "test.db"
    return ReproStore(db_path=db), db


def test_get_missing_returns_none() -> None:
    store, _ = _store()
    assert store.get("nonexistent") is None


def test_save_and_get_roundtrip() -> None:
    store, _ = _store()
    result = _make_result()
    store.save(result)
    fetched = store.get(result.incident_id)
    assert fetched is not None
    assert fetched.incident_id == result.incident_id
    assert fetched.exit_code == result.exit_code
    assert fetched.stdout == result.stdout
    assert fetched.stderr == result.stderr
    assert fetched.timed_out == result.timed_out
    assert fetched.reproduced_at == result.reproduced_at


def test_timed_out_roundtrip() -> None:
    store, _ = _store()
    result = _make_result(timed_out=True, exit_code=-1)
    store.save(result)
    fetched = store.get(result.incident_id)
    assert fetched.timed_out is True
    assert fetched.exit_code == -1


def test_upsert_overwrites() -> None:
    store, _ = _store()
    store.save(_make_result(exit_code=1, stdout="first"))
    store.save(_make_result(exit_code=0, stdout="second"))
    fetched = store.get("inc-001")
    assert fetched.exit_code == 0
    assert fetched.stdout == "second"


def test_empty_stdout_stderr() -> None:
    store, _ = _store()
    result = _make_result(stdout="", stderr="")
    store.save(result)
    fetched = store.get(result.incident_id)
    assert fetched.stdout == ""
    assert fetched.stderr == ""
