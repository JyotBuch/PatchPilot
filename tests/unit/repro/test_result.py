from __future__ import annotations

from datetime import datetime

from src.repro.result import ReproResult


def _make_result(**overrides) -> ReproResult:
    defaults = dict(
        incident_id="inc-001",
        exit_code=1,
        stdout="FAILED test_foo.py",
        stderr="",
        timed_out=False,
        reproduced_at="2024-01-01T00:00:00+00:00",
    )
    defaults.update(overrides)
    return ReproResult(**defaults)


def test_fields_set() -> None:
    r = _make_result()
    assert r.incident_id == "inc-001"
    assert r.exit_code == 1
    assert r.stdout == "FAILED test_foo.py"
    assert r.stderr == ""
    assert r.timed_out is False


def test_timed_out_true() -> None:
    r = _make_result(timed_out=True, exit_code=-1)
    assert r.timed_out is True
    assert r.exit_code == -1


def test_exit_code_zero_on_success() -> None:
    r = _make_result(exit_code=0)
    assert r.exit_code == 0


def test_reproduced_at_is_iso8601() -> None:
    r = _make_result()
    dt = datetime.fromisoformat(r.reproduced_at)
    assert dt.tzinfo is not None


def test_stdout_and_stderr_can_be_empty() -> None:
    r = _make_result(stdout="", stderr="")
    assert r.stdout == ""
    assert r.stderr == ""
