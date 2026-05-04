from __future__ import annotations

import re

_DEPENDENCY_PATTERNS = [
    re.compile(r"No module named", re.IGNORECASE),
    re.compile(r"ModuleNotFoundError"),
    re.compile(r"cannot find module", re.IGNORECASE),
    re.compile(r"npm ERR!"),
    re.compile(r"could not find.*package", re.IGNORECASE),
    re.compile(r"package .* not found", re.IGNORECASE),
    re.compile(r"ImportError"),
]

_TEST_FAILURE_PATTERNS = [
    re.compile(r"\bFAILED\b"),
    re.compile(r"AssertionError"),
    re.compile(r"\d+ failed"),
    re.compile(r"test.*failed", re.IGNORECASE),
]

_BUILD_ERROR_PATTERNS = [
    re.compile(r"SyntaxError"),
    re.compile(r"compilation failed", re.IGNORECASE),
    re.compile(r"build failed", re.IGNORECASE),
    re.compile(r"##\[error\].*error", re.IGNORECASE),
    re.compile(r"^error\b", re.IGNORECASE | re.MULTILINE),
]

_LINT_PATTERNS = [
    re.compile(r"\bflake8\b|\bpylint\b|\bmypy\b|\bruff\b|\beslint\b|\btslint\b|\brubocop\b", re.IGNORECASE),
]


def classify_error(log_lines: list[str], timed_out: bool = False) -> str:
    if timed_out:
        return "timeout"

    text = "\n".join(log_lines)

    if any(p.search(text) for p in _DEPENDENCY_PATTERNS):
        return "dependency_error"
    if any(p.search(text) for p in _LINT_PATTERNS):
        return "lint_error"
    if any(p.search(text) for p in _TEST_FAILURE_PATTERNS):
        return "test_failure"
    if any(p.search(text) for p in _BUILD_ERROR_PATTERNS):
        return "build_error"
    return "unknown"
