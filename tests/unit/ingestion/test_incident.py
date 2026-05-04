from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from src.ingestion.incident import Incident, make_incident, _make_id

FIXTURE = Path(__file__).parents[2] / "fixtures" / "workflow_run_failed.json"


@pytest.fixture()
def payload() -> dict:
    return json.loads(FIXTURE.read_text())


def test_make_incident_returns_dataclass(payload: dict) -> None:
    inc = make_incident(payload)
    assert isinstance(inc, Incident)


def test_repo_field(payload: dict) -> None:
    inc = make_incident(payload)
    assert inc.repo == "octocat/hello-world"


def test_workflow_name(payload: dict) -> None:
    inc = make_incident(payload)
    assert inc.workflow_name == "CI"


def test_run_id(payload: dict) -> None:
    inc = make_incident(payload)
    assert inc.run_id == 9876543210


def test_sha(payload: dict) -> None:
    inc = make_incident(payload)
    assert inc.sha == "abc123def456abc123def456abc123def456abc1"


def test_branch(payload: dict) -> None:
    inc = make_incident(payload)
    assert inc.branch == "main"


def test_pr_number_extracted(payload: dict) -> None:
    inc = make_incident(payload)
    assert inc.pr_number == 42


def test_pr_number_none_when_absent(payload: dict) -> None:
    payload["workflow_run"]["pull_requests"] = []
    inc = make_incident(payload)
    assert inc.pr_number is None


def test_status_is_pending(payload: dict) -> None:
    inc = make_incident(payload)
    assert inc.status == "pending"


def test_job_id_is_none(payload: dict) -> None:
    inc = make_incident(payload)
    assert inc.job_id is None


def test_id_is_deterministic(payload: dict) -> None:
    inc1 = make_incident(payload)
    inc2 = make_incident(payload)
    assert inc1.id == inc2.id


def test_id_matches_sha256() -> None:
    expected = hashlib.sha256(b"owner/repo:My Workflow:deadbeef").hexdigest()
    assert _make_id("owner/repo", "My Workflow", "deadbeef") == expected


def test_created_at_is_iso8601(payload: dict) -> None:
    from datetime import datetime
    inc = make_incident(payload)
    # Should parse without raising
    dt = datetime.fromisoformat(inc.created_at)
    assert dt.tzinfo is not None
