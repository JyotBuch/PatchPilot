from __future__ import annotations

import io
import re
import zipfile

import httpx

# Matches GitHub Actions log timestamp prefix: "2024-01-15T10:23:45.1234567Z "
_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d+Z ")

# Matches "Run <command>" lines that GitHub Actions prepends to every step
_RUN_COMMAND_RE = re.compile(r"^Run (.+)$")

_LOG_WINDOW = 50


def _strip_timestamp(line: str) -> str:
    return _TIMESTAMP_RE.sub("", line)


async def fetch_job_logs(client: httpx.AsyncClient, repo: str, job_id: int) -> str:
    """Download and return the combined log text for a job.

    The GitHub API responds with a redirect to a zip file. We follow the
    redirect, download the zip, and concatenate all .txt files inside.
    Unzipping is done in memory — no temp files.
    """
    response = await client.get(f"/repos/{repo}/actions/jobs/{job_id}/logs")
    response.raise_for_status()

    buf = io.BytesIO(response.content)
    parts: list[str] = []
    with zipfile.ZipFile(buf) as zf:
        for name in sorted(zf.namelist()):
            if name.endswith(".txt"):
                parts.append(zf.read(name).decode("utf-8", errors="replace"))
    return "\n".join(parts)


def extract_step_section(log_text: str, step_name: str) -> list[str]:
    """Return lines belonging to *step_name*, with timestamps stripped.

    Looks for ``##[group]{step_name}`` … ``##[endgroup]`` markers.
    Returns an empty list if the section is not found.
    """
    lines = log_text.splitlines()
    in_section = False
    section: list[str] = []

    for line in lines:
        clean = _strip_timestamp(line)
        if not in_section:
            if clean.startswith("##[group]") and step_name in clean:
                in_section = True
            continue
        if clean.startswith("##[endgroup]"):
            break
        section.append(clean)

    return section


def _find_first_error_index(lines: list[str]) -> int | None:
    """Return the index of the first line that looks like an error."""
    for i, line in enumerate(lines):
        if "##[error]" in line:
            return i
    # Fallback: look for common error patterns
    for i, line in enumerate(lines):
        if re.search(r"\b(Error|FAILED|error:|Traceback)\b", line):
            return i
    return None


def slice_log_window(lines: list[str], window: int = _LOG_WINDOW) -> list[str]:
    """Return ±*window* lines around the first error line.

    If no error is found, returns the last *window* lines.
    """
    error_idx = _find_first_error_index(lines)
    if error_idx is None:
        return lines[-window:] if len(lines) > window else lines
    start = max(0, error_idx - window)
    end = min(len(lines), error_idx + window + 1)
    return lines[start:end]


def detect_command(lines: list[str]) -> str | None:
    """Extract the command from a 'Run <command>' line, if present."""
    for line in lines[:5]:  # GitHub puts it on the first line of the step
        m = _RUN_COMMAND_RE.match(line.strip())
        if m:
            return m.group(1)
    return None


def get_log_window(log_text: str, step_name: str) -> tuple[list[str], str | None]:
    """High-level helper: extract step section, slice around error, detect command.

    Returns (sliced_lines, command_or_None).
    """
    section = extract_step_section(log_text, step_name)
    command = detect_command(section)
    window = slice_log_window(section)
    return window, command
