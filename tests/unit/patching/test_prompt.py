from __future__ import annotations

from src.analysis.report import DiagnosisReport
from src.patching.prompt import SYSTEM_PROMPT, build_user_prompt


def _make_report(**overrides) -> DiagnosisReport:
    defaults = dict(
        incident_id="inc-001",
        probable_root_cause="Off-by-one in multiply()",
        confidence=0.9,
        affected_files=["src/math.py"],
        fix_plan="Change return value from a*b+1 to a*b",
    )
    defaults.update(overrides)
    return DiagnosisReport(**defaults)


def test_system_prompt_mentions_insufficient_information() -> None:
    assert "insufficient_information" in SYSTEM_PROMPT


def test_system_prompt_mentions_unified_diff() -> None:
    assert "unified diff" in SYSTEM_PROMPT.lower()


def test_user_prompt_contains_root_cause() -> None:
    prompt = build_user_prompt(_make_report(), {})
    assert "Off-by-one in multiply()" in prompt


def test_user_prompt_contains_fix_plan() -> None:
    prompt = build_user_prompt(_make_report(), {})
    assert "Change return value" in prompt


def test_user_prompt_contains_affected_files() -> None:
    prompt = build_user_prompt(_make_report(), {})
    assert "src/math.py" in prompt


def test_user_prompt_contains_code_context() -> None:
    ctx = {"src/math.py": "def multiply(a, b): return a*b+1"}
    prompt = build_user_prompt(_make_report(), ctx)
    assert "a*b+1" in prompt


def test_user_prompt_no_code_section_when_empty_context() -> None:
    prompt = build_user_prompt(_make_report(), {})
    assert "Source code" not in prompt


def test_user_prompt_unknown_files_when_empty() -> None:
    prompt = build_user_prompt(_make_report(affected_files=[]), {})
    assert "unknown" in prompt
