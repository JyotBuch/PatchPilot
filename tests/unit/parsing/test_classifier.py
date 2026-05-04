from __future__ import annotations

from pathlib import Path

from src.parsing.classifier import classify_error

FIXTURES = Path(__file__).parents[2] / "fixtures" / "logs"


def _lines(filename: str) -> list[str]:
    return (FIXTURES / filename).read_text().splitlines()


def test_timeout_takes_priority() -> None:
    lines = _lines("test_failure.txt")
    assert classify_error(lines, timed_out=True) == "timeout"


def test_test_failure_fixture() -> None:
    assert classify_error(_lines("test_failure.txt")) == "test_failure"


def test_build_error_fixture() -> None:
    assert classify_error(_lines("build_error.txt")) == "build_error"


def test_lint_error_fixture() -> None:
    assert classify_error(_lines("lint_error.txt")) == "lint_error"


def test_dependency_error_fixture() -> None:
    assert classify_error(_lines("dependency_error.txt")) == "dependency_error"


def test_dependency_error_beats_test_failure() -> None:
    lines = ["ModuleNotFoundError: No module named 'foo'", "FAILED tests/test_foo.py"]
    assert classify_error(lines) == "dependency_error"


def test_unknown_on_empty() -> None:
    assert classify_error([]) == "unknown"


def test_unknown_on_no_signals() -> None:
    assert classify_error(["all good", "everything passed"]) == "unknown"


def test_module_not_found_is_dependency() -> None:
    lines = ["ModuleNotFoundError: No module named 'requests'"]
    assert classify_error(lines) == "dependency_error"


def test_assertion_error_is_test_failure() -> None:
    lines = ["AssertionError: assert 1 == 2"]
    assert classify_error(lines) == "test_failure"


def test_syntax_error_is_build_error() -> None:
    lines = ["SyntaxError: invalid syntax"]
    assert classify_error(lines) == "build_error"


def test_flake8_is_lint() -> None:
    lines = ["src/foo.py:1:1: F401 'os' imported but unused", "flake8 found errors"]
    assert classify_error(lines) == "lint_error"
