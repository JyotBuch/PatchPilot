from __future__ import annotations

import asyncio
import base64
import logging
import os
from datetime import datetime, timezone

from src.orchestration.limits import DOCKER_TIMEOUT_SECONDS
from src.patching.patch import Patch

from .result import ValidationResult

logger = logging.getLogger(__name__)

_DEFAULT_IMAGE = "ubuntu:22.04"


def _build_script(repo: str, sha: str, diff_b64: str, command: str) -> str:
    return "\n".join([
        "set -e",
        "export DEBIAN_FRONTEND=noninteractive",
        "apt-get update -qq >/dev/null 2>&1",
        "apt-get install -y -qq git >/dev/null 2>&1",
        f"git clone --quiet https://x-access-token:${{GITHUB_TOKEN}}@github.com/{repo}.git /repo",
        f"git -C /repo checkout -q {sha}",
        f"printf '%s' '{diff_b64}' | base64 -d > /tmp/fix.patch",
        "git -C /repo apply /tmp/fix.patch",
        "cd /repo",
        command or "true",
    ])


async def run_validation(
    patch: Patch,
    repo: str,
    sha: str,
    command: str | None,
    token: str | None = None,
) -> ValidationResult:
    effective_token = token or os.environ.get("GITHUB_TOKEN", "")
    diff_b64 = base64.b64encode(patch.diff.encode()).decode()
    script = _build_script(repo, sha, diff_b64, command or "true")

    logger.debug("validation attempt for incident=%s", patch.incident_id)

    proc = await asyncio.create_subprocess_exec(
        "docker", "run", "--rm",
        "-e", f"GITHUB_TOKEN={effective_token}",
        _DEFAULT_IMAGE, "/bin/bash", "-c", script,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    timed_out = False
    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(), timeout=DOCKER_TIMEOUT_SECONDS
        )
        exit_code = proc.returncode
    except asyncio.TimeoutError:
        timed_out = True
        proc.kill()
        stdout_bytes, stderr_bytes = await proc.communicate()
        exit_code = -1
        logger.warning("validation Docker run timed out for incident %s", patch.incident_id)

    status = "pass" if exit_code == 0 and not timed_out else "fail"
    return ValidationResult(
        incident_id=patch.incident_id,
        status=status,
        exit_code=exit_code,
        stdout=stdout_bytes.decode(errors="replace"),
        stderr=stderr_bytes.decode(errors="replace"),
        validated_at=datetime.now(timezone.utc).isoformat(),
    )
