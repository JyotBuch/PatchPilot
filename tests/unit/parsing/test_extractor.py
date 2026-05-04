from __future__ import annotations

from pathlib import Path

from src.parsing.extractor import extract_suspected_files, extract_top_lines

FIXTURES = Path(__file__).parents[2] / "fixtures" / "logs"


def _lines(filename: str) -> list[str]:
    return (FIXTURES / filename).read_text().splitlines()


# --- extract_top_lines ---

def test_top_lines_prefers_error_signals() -> None:
    lines = ["ok line", "##[error]boom", "another ok", "AssertionError: x != y"]
    top = extract_top_lines(lines, max_lines=2)
    assert "##[error]boom" in top
    assert "AssertionError: x != y" in top


def test_top_lines_fills_from_remaining_when_few_signals() -> None:
    lines = ["line a", "line b", "##[error]oops", "line d"]
    top = extract_top_lines(lines, max_lines=3)
    assert len(top) == 3
    assert "##[error]oops" in top


def test_top_lines_respects_max() -> None:
    lines = [f"##[error]err{i}" for i in range(30)]
    top = extract_top_lines(lines, max_lines=20)
    assert len(top) == 20


def test_top_lines_empty_input() -> None:
    assert extract_top_lines([]) == []


def test_top_lines_no_signals_returns_lines_in_order() -> None:
    lines = ["a", "b", "c"]
    top = extract_top_lines(lines, max_lines=10)
    assert top == ["a", "b", "c"]


def test_top_lines_from_fixture() -> None:
    lines = _lines("test_failure.txt")
    top = extract_top_lines(lines)
    assert any("##[error]" in l or "FAILED" in l or "AssertionError" in l for l in top)


# --- extract_suspected_files ---

def test_extracts_python_file() -> None:
    lines = ["tests/test_math.py:12: AssertionError"]
    files = extract_suspected_files(lines)
    assert "tests/test_math.py" in files


def test_extracts_multiple_files() -> None:
    lines = [
        "##[error]tests/test_api.py::test_delete_user FAILED",
        "tests/test_utils.py:18: AssertionError",
    ]
    files = extract_suspected_files(lines)
    assert "tests/test_api.py" in files
    assert "tests/test_utils.py" in files


def test_deduplicates_files() -> None:
    lines = ["tests/test_api.py:1: error", "tests/test_api.py:2: error"]
    files = extract_suspected_files(lines)
    assert files.count("tests/test_api.py") == 1


def test_extracts_from_fixture() -> None:
    lines = _lines("test_failure.txt")
    files = extract_suspected_files(lines)
    assert any("test_api.py" in f or "test_utils.py" in f for f in files)


def test_empty_input_returns_empty() -> None:
    assert extract_suspected_files([]) == []


def test_no_files_in_plain_text() -> None:
    lines = ["everything passed", "no issues"]
    assert extract_suspected_files(lines) == []
