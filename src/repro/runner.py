from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone

from src.orchestration.limits import DOCKER_TIMEOUT_SECONDS
from src.retrieval.bundle import FailureBundle

from .result import ReproResult

logger = logging.getLogger(__name__)

_DEFAULT_IMAGE = "ubuntu:22.04"


def _build_script(repo: str, sha: str, command: str) -> str:
    return "\n".join([
        "set -e",
        "export DEBIAN_FRONTEND=noninteractive",
        "apt-get update -qq >/dev/null 2>&1",
        "apt-get install -y -qq git >/dev/null 2>&1",
        f"git clone --quiet https://x-access-token:${{GITHUB_TOKEN}}@github.com/{repo}.git /repo",
        f"git -C /repo checkout -q {sha}",
        "cd /repo",
        command or "true",
    ])


async def reproduce(
    bundle: FailureBundle,
    repo: str,
    sha: str,
    token: str | None = None,
) -> ReproResult:
    effective_token = token or os.environ.get("GITHUB_TOKEN", "")
    command = bundle.failing_command or ""
    script = _build_script(repo, sha, command)

    logger.debug(
        "repro incident=%s image=%s command=%r", bundle.incident_id, _DEFAULT_IMAGE, command
    )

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
        logger.warning("Docker run timed out for incident %s", bundle.incident_id)

    return ReproResult(
        incident_id=bundle.incident_id,
        exit_code=exit_code,
        stdout=stdout_bytes.decode(errors="replace"),
        stderr=stderr_bytes.decode(errors="replace"),
        timed_out=timed_out,
        reproduced_at=datetime.now(timezone.utc).isoformat(),
    )
