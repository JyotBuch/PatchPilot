from __future__ import annotations

from src.analysis.report import DiagnosisReport
from src.output.formatter import format_pr_comment
from src.patching.patch import make_patch


def _report(**overrides) -> DiagnosisReport:
    defaults = dict(
        incident_id="inc-001",
        probable_root_cause="Off-by-one in multiply()",
        confidence=0.9,
        affected_files=["src/math.py"],
        fix_plan="Change a*b+1 to a*b",
    )
    defaults.update(overrides)
    return DiagnosisReport(**defaults)


def _patch(**overrides) -> object:
    defaults = dict(
        incident_id="inc-001",
        diff="--- a/src/math.py\n+++ b/src/math.py\n@@ -1 +1 @@\n-return a*b+1\n+return a*b\n",
        explanation="Remove erroneous +1.",
        affected_files=["src/math.py"],
    )
    defaults.update(overrides)
    return make_patch(**defaults)


def test_comment_contains_root_cause() -> None:
    body = format_pr_comment(_report(), _patch())
    assert "Off-by-one in multiply()" in body


def test_comment_contains_confidence() -> None:
    body = format_pr_comment(_report(confidence=0.9), _patch())
    assert "90%" in body


def test_comment_contains_diff() -> None:
    body = format_pr_comment(_report(), _patch())
    assert "```diff" in body
    assert "-return a*b+1" in body


def test_comment_contains_explanation() -> None:
    body = format_pr_comment(_report(), _patch())
    assert "Remove erroneous +1." in body


def test_comment_contains_patchpilot_attribution() -> None:
    body = format_pr_comment(_report(), _patch())
    assert "PatchPilot" in body


def test_insufficient_information_diff_included() -> None:
    p = _patch(diff="insufficient_information")
    body = format_pr_comment(_report(), p)
    assert "insufficient_information" in body
