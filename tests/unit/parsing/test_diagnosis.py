from __future__ import annotations

from pathlib import Path

from src.parsing.diagnosis import DiagnosisInput, make_diagnosis_input
from src.repro.result import ReproResult
from src.retrieval.bundle import ChangedFile, FailureBundle, make_bundle

FIXTURES = Path(__file__).parents[2] / "fixtures" / "logs"


def _make_bundle(log_lines: list[str], source_snippets: dict | None = None) -> FailureBundle:
    return make_bundle(
        incident_id="inc-001",
        failing_job="test",
        failing_step="Run tests",
        failing_command="pytest tests/",
        log_window=log_lines,
        workflow_yaml=None,
        changed_files=[],
        source_snippets=source_snippets or {},
    )


def _make_result(timed_out: bool = False) -> ReproResult:
    return ReproResult(
        incident_id="inc-001",
        exit_code=-1 if timed_out else 1,
        stdout="",
        stderr="",
        timed_out=timed_out,
        reproduced_at="2024-01-01T00:00:00+00:00",
    )


def test_returns_diagnosis_input() -> None:
    bundle = _make_bundle(["##[error]FAILED tests/test_foo.py"])
    result = _make_result()
    d = make_diagnosis_input(bundle, result)
    assert isinstance(d, DiagnosisInput)


def test_incident_id_preserved() -> None:
    bundle = _make_bundle([])
    result = _make_result()
    d = make_diagnosis_input(bundle, result)
    assert d.incident_id == "inc-001"


def test_error_type_from_log() -> None:
    lines = (FIXTURES / "test_failure.txt").read_text().splitlines()
    bundle = _make_bundle(lines)
    result = _make_result()
    d = make_diagnosis_input(bundle, result)
    assert d.error_type == "test_failure"


def test_timeout_reflected_in_error_type() -> None:
    bundle = _make_bundle(["some output"])
    result = _make_result(timed_out=True)
    d = make_diagnosis_input(bundle, result)
    assert d.error_type == "timeout"


def test_top_lines_non_empty_for_signal_log() -> None:
    lines = ["##[error]AssertionError: assert 1 == 2"]
    bundle = _make_bundle(lines)
    result = _make_result()
    d = make_diagnosis_input(bundle, result)
    assert len(d.top_lines) >= 1


def test_code_context_filtered_to_suspected_files() -> None:
    lines = ["tests/test_foo.py:5: AssertionError"]
    snippets = {
        "tests/test_foo.py": "def test_foo(): assert False",
        "src/other.py": "def other(): pass",
    }
    bundle = _make_bundle(lines, source_snippets=snippets)
    result = _make_result()
    d = make_diagnosis_input(bundle, result)
    assert "tests/test_foo.py" in d.code_context
    assert "src/other.py" not in d.code_context


def test_code_context_empty_when_no_snippets_match() -> None:
    lines = ["##[error]AssertionError"]
    bundle = _make_bundle(lines, source_snippets={})
    result = _make_result()
    d = make_diagnosis_input(bundle, result)
    assert d.code_context == {}
