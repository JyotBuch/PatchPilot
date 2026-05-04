from __future__ import annotations

import asyncio
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.repro.runner import _build_script, reproduce
from src.retrieval.bundle import FailureBundle, make_bundle


def _make_bundle(**overrides) -> FailureBundle:
    defaults = dict(
        incident_id="inc-001",
        failing_job="test",
        failing_step="Run tests",
        failing_command="pytest tests/",
        log_window=[],
        workflow_yaml=None,
        changed_files=[],
        source_snippets={},
    )
    defaults.update(overrides)
    return make_bundle(**defaults)


class _MockProcess:
    def __init__(self, returncode: int = 0, stdout: bytes = b"", stderr: bytes = b"") -> None:
        self.returncode = returncode
        self._stdout = stdout
        self._stderr = stderr

    async def communicate(self) -> tuple[bytes, bytes]:
        return self._stdout, self._stderr

    def kill(self) -> None:
        pass


# --- _build_script ---

def test_build_script_contains_clone() -> None:
    script = _build_script("owner/repo", "abc123", "pytest")
    assert "git clone" in script
    assert "owner/repo" in script


def test_build_script_contains_checkout() -> None:
    script = _build_script("owner/repo", "abc123", "pytest")
    assert "abc123" in script


def test_build_script_contains_command() -> None:
    script = _build_script("owner/repo", "abc123", "npm test")
    assert "npm test" in script


def test_build_script_empty_command_uses_true() -> None:
    script = _build_script("owner/repo", "abc123", "")
    assert script.endswith("true")


# --- reproduce ---

def test_reproduce_success() -> None:
    bundle = _make_bundle()
    mock_proc = _MockProcess(returncode=0, stdout=b"1 passed", stderr=b"")

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)):
        result = asyncio.run(reproduce(bundle, "owner/repo", "abc123", token="tok"))

    assert result.incident_id == "inc-001"
    assert result.exit_code == 0
    assert result.stdout == "1 passed"
    assert result.timed_out is False


def test_reproduce_failure_exit_code() -> None:
    bundle = _make_bundle()
    mock_proc = _MockProcess(returncode=1, stdout=b"", stderr=b"AssertionError")

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)):
        result = asyncio.run(reproduce(bundle, "owner/repo", "abc123", token="tok"))

    assert result.exit_code == 1
    assert result.stderr == "AssertionError"
    assert result.timed_out is False


def test_reproduce_timeout() -> None:
    bundle = _make_bundle()
    mock_proc = _MockProcess(returncode=0, stdout=b"", stderr=b"")

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)):
        with patch("asyncio.wait_for", side_effect=asyncio.TimeoutError):
            result = asyncio.run(reproduce(bundle, "owner/repo", "abc123", token="tok"))

    assert result.timed_out is True
    assert result.exit_code == -1


def test_reproduce_no_command() -> None:
    bundle = _make_bundle(failing_command=None)
    mock_proc = _MockProcess(returncode=0, stdout=b"ok", stderr=b"")

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)):
        result = asyncio.run(reproduce(bundle, "owner/repo", "abc123", token="tok"))

    assert result.exit_code == 0


def test_reproduce_uses_env_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "env-token")
    bundle = _make_bundle()
    mock_proc = _MockProcess(returncode=0)
    captured: list[tuple] = []

    async def mock_exec(*args, **kwargs):
        captured.append(args)
        return mock_proc

    with patch("asyncio.create_subprocess_exec", new=mock_exec):
        asyncio.run(reproduce(bundle, "owner/repo", "abc123"))

    args = captured[0]
    assert "env-token" in " ".join(str(a) for a in args)
