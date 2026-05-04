from __future__ import annotations

import base64
import re

import httpx

from .bundle import ChangedFile

# File path pattern for extracting source references from log lines
_FILE_REF_RE = re.compile(
    r"(?:^|[\s(\"'])([a-zA-Z0-9_./\-]+\.(?:py|ts|js|go|java|rb|rs|cpp|c|h|tsx|jsx))\b"
)
_MAX_SOURCE_FILES = 5


def _extract_file_refs(log_lines: list[str]) -> list[str]:
    """Extract unique source file paths mentioned in log lines."""
    seen: set[str] = set()
    refs: list[str] = []
    for line in log_lines:
        for m in _FILE_REF_RE.finditer(line):
            path = m.group(1)
            if path not in seen:
                seen.add(path)
                refs.append(path)
            if len(refs) >= _MAX_SOURCE_FILES:
                return refs
    return refs


async def fetch_workflow_yaml(
    client: httpx.AsyncClient, repo: str, run_id: int, sha: str
) -> str | None:
    """Fetch the workflow YAML file that triggered this run.

    Looks up the workflow path via the run details, then fetches the file
    at the given SHA. Returns None if unavailable.
    """
    # Get the workflow_id from the run
    run_resp = await client.get(f"/repos/{repo}/actions/runs/{run_id}")
    if run_resp.status_code != 200:
        return None
    workflow_id = run_resp.json().get("workflow_id")
    if not workflow_id:
        return None

    # Get the workflow file path
    wf_resp = await client.get(f"/repos/{repo}/actions/workflows/{workflow_id}")
    if wf_resp.status_code != 200:
        return None
    path: str = wf_resp.json().get("path", "")
    if not path:
        return None

    # Fetch file content at the specific SHA
    content_resp = await client.get(
        f"/repos/{repo}/contents/{path}", params={"ref": sha}
    )
    if content_resp.status_code != 200:
        return None

    data = content_resp.json()
    encoded = data.get("content", "")
    if not encoded:
        return None
    return base64.b64decode(encoded).decode("utf-8", errors="replace")


async def fetch_pr_files(
    client: httpx.AsyncClient, repo: str, pr_number: int
) -> list[ChangedFile]:
    """Return the list of files changed in a PR, with patch diffs."""
    response = await client.get(f"/repos/{repo}/pulls/{pr_number}/files")
    if response.status_code != 200:
        return []
    return [
        ChangedFile(
            filename=f["filename"],
            status=f["status"],
            patch=f.get("patch"),
        )
        for f in response.json()
    ]


async def fetch_source_snippets(
    client: httpx.AsyncClient,
    repo: str,
    sha: str,
    log_lines: list[str],
) -> dict[str, str]:
    """Fetch content of source files referenced in the log window.

    Limits to the first _MAX_SOURCE_FILES unique file paths found.
    Returns a mapping of filepath → decoded file content.
    """
    refs = _extract_file_refs(log_lines)
    snippets: dict[str, str] = {}
    for path in refs:
        resp = await client.get(
            f"/repos/{repo}/contents/{path}", params={"ref": sha}
        )
        if resp.status_code != 200:
            continue
        data = resp.json()
        encoded = data.get("content", "")
        if encoded:
            snippets[path] = base64.b64decode(encoded).decode("utf-8", errors="replace")
    return snippets
