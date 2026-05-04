from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch as mock_patch

from src.patching.patch import make_patch
from src.validation.runner import _build_script, run_validation


def _make_patch(**overrides):
    defaults = dict(
        incident_id="inc-001",
        diff="--- a/foo.py\n+++ b/foo.py\n@@ -1 +1 @@\n-bad\n+good\n",
        explanation="fix it",
        affected_files=["foo.py"],
    )
    defaults.update(overrides)
    return make_patch(**defaults)


class _MockProc:
    def __init__(self, returncode=0, stdout=b"", stderr=b""):
        self.returncode = returncode
        self._stdout = stdout
        self._stderr = stderr

    async def communicate(self):
        return self._stdout, self._stderr

    def kill(self):
        pass


def test_build_script_contains_apply() -> None:
    script = _build_script("owner/repo", "abc123", "ZGlmZg==", "pytest")
    assert "git -C /repo apply" in script


def test_build_script_contains_base64_decode() -> None:
    script = _build_script("owner/repo", "abc123", "ZGlmZg==", "pytest")
    assert "base64" in script


def test_build_script_contains_command() -> None:
    script = _build_script("owner/repo", "abc123", "ZGlmZg==", "npm test")
    assert "npm test" in script


def test_run_validation_pass() -> None:
    p = _make_patch()
    mock_proc = _MockProc(returncode=0, stdout=b"1 passed", stderr=b"")

    with mock_patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)):
        result = asyncio.run(run_validation(p, "owner/repo", "abc123", "pytest", token="tok"))

    assert result.status == "pass"
    assert result.exit_code == 0


def test_run_validation_fail() -> None:
    p = _make_patch()
    mock_proc = _MockProc(returncode=1, stdout=b"", stderr=b"AssertionError")

    with mock_patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)):
        result = asyncio.run(run_validation(p, "owner/repo", "abc123", "pytest", token="tok"))

    assert result.status == "fail"
    assert result.exit_code == 1


def test_run_validation_timeout() -> None:
    p = _make_patch()
    mock_proc = _MockProc(returncode=0)

    with mock_patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)):
        with mock_patch("asyncio.wait_for", side_effect=asyncio.TimeoutError):
            result = asyncio.run(run_validation(p, "owner/repo", "abc123", "pytest", token="tok"))

    assert result.status == "fail"
    assert result.exit_code == -1
