from __future__ import annotations

from datetime import datetime

from src.validation.result import ValidationResult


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


def test_pass_result() -> None:
    r = _make(status="pass", exit_code=0)
    assert r.status == "pass"
    assert r.exit_code == 0


def test_fail_result() -> None:
    r = _make(status="fail", exit_code=1)
    assert r.status == "fail"


def test_validated_at_is_iso8601() -> None:
    r = _make()
    dt = datetime.fromisoformat(r.validated_at)
    assert dt.tzinfo is not None
