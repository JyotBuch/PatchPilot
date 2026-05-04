from __future__ import annotations

from src.analysis.prompt import SYSTEM_PROMPT, build_user_prompt
from src.parsing.diagnosis import DiagnosisInput


def _make_diagnosis(**overrides) -> DiagnosisInput:
    defaults = dict(
        incident_id="inc-001",
        error_type="test_failure",
        top_lines=["##[error]FAILED tests/test_foo.py", "AssertionError: assert 1 == 2"],
        suspected_files=["tests/test_foo.py"],
        code_context={"tests/test_foo.py": "def test_foo(): assert False"},
    )
    defaults.update(overrides)
    return DiagnosisInput(**defaults)


def test_system_prompt_mentions_insufficient_information() -> None:
    assert "insufficient_information" in SYSTEM_PROMPT


def test_system_prompt_mentions_json() -> None:
    assert "JSON" in SYSTEM_PROMPT


def test_user_prompt_contains_error_type() -> None:
    d = _make_diagnosis(error_type="build_error")
    prompt = build_user_prompt(d)
    assert "build_error" in prompt


def test_user_prompt_contains_suspected_files() -> None:
    d = _make_diagnosis(suspected_files=["src/foo.py"])
    prompt = build_user_prompt(d)
    assert "src/foo.py" in prompt


def test_user_prompt_contains_top_lines() -> None:
    d = _make_diagnosis(top_lines=["##[error]unique-sentinel-line"])
    prompt = build_user_prompt(d)
    assert "unique-sentinel-line" in prompt


def test_user_prompt_contains_code_context() -> None:
    d = _make_diagnosis(code_context={"src/foo.py": "def sentinel(): pass"})
    prompt = build_user_prompt(d)
    assert "sentinel" in prompt


def test_user_prompt_no_code_context_section_when_empty() -> None:
    d = _make_diagnosis(code_context={})
    prompt = build_user_prompt(d)
    assert "Code context:" not in prompt


def test_user_prompt_no_files_shows_none_identified() -> None:
    d = _make_diagnosis(suspected_files=[])
    prompt = build_user_prompt(d)
    assert "none identified" in prompt
