from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.analysis.report import DiagnosisReport
from src.patching.llm import _validate, call_llm

_REPORT = DiagnosisReport(
    incident_id="inc-001",
    probable_root_cause="Off-by-one in multiply()",
    confidence=0.9,
    affected_files=["src/math.py"],
    fix_plan="Change a*b+1 to a*b",
)

_VALID_PAYLOAD = {
    "diff": "--- a/src/math.py\n+++ b/src/math.py\n@@ -1 +1 @@\n-return a*b+1\n+return a*b\n",
    "explanation": "Remove the erroneous +1 from the multiply return value.",
}

_INSUFFICIENT_PAYLOAD = {
    "diff": "insufficient_information",
    "explanation": "Not enough context to generate a patch.",
}


def _mock_response(payload: dict) -> MagicMock:
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {
        "choices": [{"message": {"content": json.dumps(payload)}}],
        "usage": {"prompt_tokens": 200, "completion_tokens": 80},
    }
    return resp


# --- _validate ---

def test_validate_passes_valid() -> None:
    _validate(_VALID_PAYLOAD)


def test_validate_passes_insufficient() -> None:
    _validate(_INSUFFICIENT_PAYLOAD)


def test_validate_raises_on_missing_diff() -> None:
    with pytest.raises(ValueError, match="missing"):
        _validate({"explanation": "ok"})


def test_validate_raises_on_missing_explanation() -> None:
    with pytest.raises(ValueError, match="missing"):
        _validate({"diff": "ok"})


def test_validate_raises_on_non_string_diff() -> None:
    with pytest.raises(ValueError, match="must be a string"):
        _validate({"diff": 42, "explanation": "ok"})


def test_validate_raises_on_empty_explanation() -> None:
    with pytest.raises(ValueError, match="empty"):
        _validate({"diff": "ok", "explanation": "   "})


# --- call_llm ---

def test_call_llm_returns_patch() -> None:
    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=_mock_response(_VALID_PAYLOAD))):
        patch_obj, pt, ct = asyncio.run(call_llm(_REPORT, {}))

    assert patch_obj.incident_id == "inc-001"
    assert "src/math.py" in patch_obj.diff
    assert pt == 200
    assert ct == 80


def test_call_llm_accepts_insufficient() -> None:
    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=_mock_response(_INSUFFICIENT_PAYLOAD))):
        patch_obj, _, _ = asyncio.run(call_llm(_REPORT, {}))

    assert patch_obj.diff == "insufficient_information"


def test_call_llm_raises_on_invalid_json() -> None:
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {"choices": [{"message": {"content": "not { json"}}], "usage": {}}

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=resp)):
        with pytest.raises(ValueError, match="non-JSON"):
            asyncio.run(call_llm(_REPORT, {}))


def test_call_llm_passes_code_context_in_prompt() -> None:
    captured: list[dict] = []

    async def mock_post(self, url, **kwargs):
        captured.append(kwargs.get("json", {}))
        return _mock_response(_VALID_PAYLOAD)

    with patch("httpx.AsyncClient.post", new=mock_post):
        asyncio.run(call_llm(_REPORT, {"src/math.py": "def multiply(a, b): return a*b+1"}))

    messages = captured[0]["messages"]
    user_content = next(m["content"] for m in messages if m["role"] == "user")
    assert "a*b+1" in user_content
