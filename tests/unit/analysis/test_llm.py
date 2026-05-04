from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.analysis.llm import _validate, call_llm
from src.parsing.diagnosis import DiagnosisInput


def _make_diagnosis() -> DiagnosisInput:
    return DiagnosisInput(
        incident_id="inc-001",
        error_type="test_failure",
        top_lines=["##[error]AssertionError: assert 1 == 2"],
        suspected_files=["tests/test_foo.py"],
        code_context={},
    )


def _mock_response(payload: dict, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = {
        "choices": [{"message": {"content": json.dumps(payload)}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 50},
    }
    resp.raise_for_status = MagicMock()
    return resp


_VALID_PAYLOAD = {
    "probable_root_cause": "test_multiply asserts 4 == 5",
    "confidence": 0.9,
    "affected_files": ["tests/test_foo.py"],
    "fix_plan": "Fix the expected value in the assertion",
}

_INSUFFICIENT_PAYLOAD = {
    "probable_root_cause": "insufficient_information",
    "confidence": 0.0,
    "affected_files": [],
    "fix_plan": "insufficient_information",
}


# --- _validate ---

def test_validate_passes_valid_payload() -> None:
    _validate(_VALID_PAYLOAD)


def test_validate_passes_insufficient_information() -> None:
    _validate(_INSUFFICIENT_PAYLOAD)


def test_validate_raises_on_missing_field() -> None:
    bad = {k: v for k, v in _VALID_PAYLOAD.items() if k != "confidence"}
    with pytest.raises(ValueError, match="missing required fields"):
        _validate(bad)


def test_validate_raises_on_confidence_out_of_range() -> None:
    bad = {**_VALID_PAYLOAD, "confidence": 1.5}
    with pytest.raises(ValueError, match="out of range"):
        _validate(bad)


def test_validate_raises_on_non_numeric_confidence() -> None:
    bad = {**_VALID_PAYLOAD, "confidence": "high"}
    with pytest.raises(ValueError, match="must be a number"):
        _validate(bad)


def test_validate_raises_on_non_list_affected_files() -> None:
    bad = {**_VALID_PAYLOAD, "affected_files": "src/foo.py"}
    with pytest.raises(ValueError, match="must be a list"):
        _validate(bad)


def test_validate_raises_on_non_string_root_cause() -> None:
    bad = {**_VALID_PAYLOAD, "probable_root_cause": 42}
    with pytest.raises(ValueError, match="must be a string"):
        _validate(bad)


# --- call_llm ---

def test_call_llm_returns_report() -> None:
    diagnosis = _make_diagnosis()
    mock_resp = _mock_response(_VALID_PAYLOAD)

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mock_resp)):
        report, pt, ct = asyncio.run(call_llm(diagnosis))

    assert report.incident_id == "inc-001"
    assert report.probable_root_cause == _VALID_PAYLOAD["probable_root_cause"]
    assert report.confidence == 0.9
    assert report.affected_files == ["tests/test_foo.py"]
    assert pt == 100
    assert ct == 50


def test_call_llm_accepts_insufficient_information() -> None:
    diagnosis = _make_diagnosis()
    mock_resp = _mock_response(_INSUFFICIENT_PAYLOAD)

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mock_resp)):
        report, _, _ = asyncio.run(call_llm(diagnosis))

    assert report.probable_root_cause == "insufficient_information"
    assert report.fix_plan == "insufficient_information"
    assert report.confidence == 0.0


def test_call_llm_raises_on_invalid_json_content() -> None:
    diagnosis = _make_diagnosis()
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {
        "choices": [{"message": {"content": "not json {"}}],
        "usage": {},
    }

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=resp)):
        with pytest.raises(ValueError, match="non-JSON"):
            asyncio.run(call_llm(diagnosis))


def test_call_llm_raises_on_schema_violation() -> None:
    diagnosis = _make_diagnosis()
    bad_payload = {**_VALID_PAYLOAD, "confidence": 2.0}
    mock_resp = _mock_response(bad_payload)

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mock_resp)):
        with pytest.raises(ValueError, match="out of range"):
            asyncio.run(call_llm(diagnosis))
