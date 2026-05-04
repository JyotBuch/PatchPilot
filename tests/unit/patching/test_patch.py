from __future__ import annotations

from datetime import datetime

from src.patching.patch import Patch, make_patch


def test_make_patch_sets_fields() -> None:
    p = make_patch("inc-001", "--- a/foo.py\n+++ b/foo.py\n", "Fix assertion", ["foo.py"])
    assert p.incident_id == "inc-001"
    assert p.diff.startswith("---")
    assert p.explanation == "Fix assertion"
    assert p.affected_files == ["foo.py"]


def test_make_patch_generated_at_is_iso8601() -> None:
    p = make_patch("inc-001", "diff", "explanation", [])
    dt = datetime.fromisoformat(p.generated_at)
    assert dt.tzinfo is not None


def test_insufficient_information_diff() -> None:
    p = make_patch("inc-001", "insufficient_information", "Cannot determine fix", [])
    assert p.diff == "insufficient_information"


def test_empty_affected_files() -> None:
    p = make_patch("inc-001", "diff", "explanation", [])
    assert p.affected_files == []
