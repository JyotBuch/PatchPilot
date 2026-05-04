from __future__ import annotations

from datetime import datetime

import pytest

from src.retrieval.bundle import ChangedFile, FailureBundle, make_bundle


def _make_bundle(**overrides) -> FailureBundle:
    defaults = dict(
        incident_id="abc123",
        failing_job="build",
        failing_step="Run tests",
        failing_command="pytest tests/",
        log_window=["line1", "##[error]boom", "line3"],
        workflow_yaml="name: CI\non: push\n",
        changed_files=[],
        source_snippets={},
    )
    defaults.update(overrides)
    return make_bundle(**defaults)


# --- make_bundle ---

def test_returns_failure_bundle() -> None:
    bundle = _make_bundle()
    assert isinstance(bundle, FailureBundle)


def test_fields_are_set() -> None:
    bundle = _make_bundle()
    assert bundle.incident_id == "abc123"
    assert bundle.failing_job == "build"
    assert bundle.failing_step == "Run tests"
    assert bundle.failing_command == "pytest tests/"
    assert bundle.log_window == ["line1", "##[error]boom", "line3"]
    assert bundle.workflow_yaml == "name: CI\non: push\n"


def test_fetched_at_is_iso8601() -> None:
    bundle = _make_bundle()
    dt = datetime.fromisoformat(bundle.fetched_at)
    assert dt.tzinfo is not None


def test_failing_command_can_be_none() -> None:
    bundle = _make_bundle(failing_command=None)
    assert bundle.failing_command is None


def test_workflow_yaml_can_be_none() -> None:
    bundle = _make_bundle(workflow_yaml=None)
    assert bundle.workflow_yaml is None


def test_empty_changed_files() -> None:
    bundle = _make_bundle(changed_files=[])
    assert bundle.changed_files == []


def test_changed_files_preserved() -> None:
    files = [
        ChangedFile(filename="src/foo.py", status="modified", patch="@@ -1 +1 @@\n-old\n+new"),
        ChangedFile(filename="tests/test_foo.py", status="added", patch=None),
    ]
    bundle = _make_bundle(changed_files=files)
    assert len(bundle.changed_files) == 2
    assert bundle.changed_files[0].filename == "src/foo.py"
    assert bundle.changed_files[1].patch is None


def test_source_snippets_preserved() -> None:
    snippets = {"src/foo.py": "def foo():\n    return 42\n"}
    bundle = _make_bundle(source_snippets=snippets)
    assert bundle.source_snippets["src/foo.py"].startswith("def foo")


def test_empty_source_snippets() -> None:
    bundle = _make_bundle(source_snippets={})
    assert bundle.source_snippets == {}


# --- ChangedFile ---

def test_changed_file_fields() -> None:
    cf = ChangedFile(filename="app/main.py", status="modified", patch="-old\n+new")
    assert cf.filename == "app/main.py"
    assert cf.status == "modified"
    assert cf.patch == "-old\n+new"


def test_changed_file_patch_none() -> None:
    cf = ChangedFile(filename="image.png", status="added", patch=None)
    assert cf.patch is None


# --- determinism ---

def test_two_bundles_same_inputs_equal_except_fetched_at() -> None:
    b1 = _make_bundle()
    b2 = _make_bundle()
    # fetched_at may differ by a fraction of a second; everything else is equal
    assert b1.incident_id == b2.incident_id
    assert b1.log_window == b2.log_window
    assert b1.failing_step == b2.failing_step
