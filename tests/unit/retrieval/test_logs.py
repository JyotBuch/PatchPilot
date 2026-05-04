from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from src.retrieval.logs import (
    detect_command,
    extract_step_section,
    get_log_window,
    slice_log_window,
)

FIXTURE_ZIP = Path(__file__).parents[2] / "fixtures" / "logs" / "sample_job.zip"
FIXTURE_PARSED = Path(__file__).parents[2] / "fixtures" / "logs" / "sample_job_parsed.txt"


@pytest.fixture()
def log_text() -> str:
    """Load the combined log text from the fixture zip."""
    with zipfile.ZipFile(FIXTURE_ZIP) as zf:
        parts = [zf.read(n).decode("utf-8", errors="replace") for n in sorted(zf.namelist()) if n.endswith(".txt")]
    return "\n".join(parts)


@pytest.fixture()
def expected_parsed() -> list[str]:
    lines = FIXTURE_PARSED.read_text().splitlines()
    # drop trailing empty line from file
    while lines and lines[-1] == "":
        lines.pop()
    return lines


# --- extract_step_section ---

def test_extract_known_step(log_text: str) -> None:
    section = extract_step_section(log_text, "Run tests")
    assert len(section) > 0


def test_extract_excludes_other_steps(log_text: str) -> None:
    section = extract_step_section(log_text, "Run tests")
    for line in section:
        assert "##[group]" not in line
        assert "##[endgroup]" not in line
        assert "Set up job" not in line
        assert "Checkout" not in line


def test_extract_unknown_step_returns_empty(log_text: str) -> None:
    section = extract_step_section(log_text, "Nonexistent Step XYZ")
    assert section == []


def test_timestamps_stripped(log_text: str) -> None:
    section = extract_step_section(log_text, "Run tests")
    for line in section:
        # No line should start with an ISO timestamp
        assert not line[:4].isdigit() or "T" not in line[:20]


# --- slice_log_window ---

def test_slice_centers_on_error(log_text: str) -> None:
    section = extract_step_section(log_text, "Run tests")
    window = slice_log_window(section, window=50)
    # The error line must be in the window
    assert any("##[error]" in l for l in window)


def test_slice_window_does_not_exceed_bounds() -> None:
    lines = [f"line {i}" for i in range(10)]
    lines[5] = "##[error]something bad"
    result = slice_log_window(lines, window=50)
    assert result == lines  # all lines fit in window


def test_slice_window_exactly_50_each_side() -> None:
    lines = ["normal"] * 60 + ["##[error]boom"] + ["after"] * 60
    result = slice_log_window(lines, window=50)
    assert len(result) == 50 + 1 + 50


def test_slice_no_error_returns_tail() -> None:
    lines = [f"line {i}" for i in range(200)]
    result = slice_log_window(lines, window=50)
    assert result == lines[-50:]


# --- detect_command ---

def test_detect_command_found() -> None:
    lines = ["Run pytest tests/", "some output"]
    assert detect_command(lines) == "pytest tests/"


def test_detect_command_not_found() -> None:
    lines = ["some output", "more output"]
    assert detect_command(lines) is None


def test_detect_command_multiword() -> None:
    lines = ["Run npm run test -- --coverage"]
    assert detect_command(lines) == "npm run test -- --coverage"


# --- get_log_window (integration of extract + slice + detect) ---

def test_get_log_window_matches_fixture(log_text: str, expected_parsed: list[str]) -> None:
    window, _cmd = get_log_window(log_text, "Run tests")
    assert window == expected_parsed


def test_get_log_window_detects_command(log_text: str) -> None:
    _window, command = get_log_window(log_text, "Run tests")
    assert command == "pytest tests/"


def test_get_log_window_never_full_blob(log_text: str) -> None:
    """The returned window must be smaller than the raw log."""
    window, _ = get_log_window(log_text, "Run tests")
    total_lines = len(log_text.splitlines())
    assert len(window) < total_lines


# --- zip parsing (smoke test for fetch_job_logs logic) ---

def test_zip_fixture_readable() -> None:
    """Confirm the fixture zip contains at least one .txt file."""
    with zipfile.ZipFile(FIXTURE_ZIP) as zf:
        txt_files = [n for n in zf.namelist() if n.endswith(".txt")]
    assert len(txt_files) >= 1
