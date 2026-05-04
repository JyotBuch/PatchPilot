from __future__ import annotations

import re

_ERROR_SIGNALS = [
    re.compile(r"##\[error\]"),
    re.compile(r"\bFAILED\b"),
    re.compile(r"\bError\b"),
    re.compile(r"\bfailed\b", re.IGNORECASE),
    re.compile(r"AssertionError"),
    re.compile(r"Traceback"),
    re.compile(r"^\s*>\s+", re.MULTILINE),  # pytest assertion line
]

_FILE_PATH_RE = re.compile(
    r'(?:^|[\s"\'(,\[\]])([a-zA-Z0-9_.\-][a-zA-Z0-9_./\-]*'
    r'\.(?:py|js|ts|go|java|rb|rs|cpp|c|h|yaml|yml|json|toml|sh))'
    r'(?::\d+)?'
)


def extract_top_lines(log_lines: list[str], max_lines: int = 20) -> list[str]:
    result: list[str] = []
    seen_indices: set[int] = set()

    for i, line in enumerate(log_lines):
        if any(p.search(line) for p in _ERROR_SIGNALS):
            result.append(line)
            seen_indices.add(i)
            if len(result) >= max_lines:
                return result

    for i, line in enumerate(log_lines):
        if i not in seen_indices:
            result.append(line)
            if len(result) >= max_lines:
                break

    return result


def extract_suspected_files(log_lines: list[str]) -> list[str]:
    seen: set[str] = set()
    files: list[str] = []
    for line in log_lines:
        for match in _FILE_PATH_RE.finditer(line):
            path = match.group(1)
            if path not in seen:
                seen.add(path)
                files.append(path)
    return files
