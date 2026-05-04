from __future__ import annotations

import json
import logging
import os

import httpx

from src.parsing.diagnosis import DiagnosisInput

from .prompt import SYSTEM_PROMPT, build_user_prompt
from .report import DiagnosisReport

logger = logging.getLogger(__name__)

_DEFAULT_BASE_URL = "https://api.openai.com/v1"
_DEFAULT_MODEL = "gpt-4o"


def _validate(data: dict) -> None:
    required = {"probable_root_cause", "confidence", "affected_files", "fix_plan"}
    missing = required - data.keys()
    if missing:
        raise ValueError(f"LLM response missing required fields: {missing}")
    if not isinstance(data["confidence"], (int, float)):
        raise ValueError(f"confidence must be a number, got {type(data['confidence'])}")
    conf = float(data["confidence"])
    if not 0.0 <= conf <= 1.0:
        raise ValueError(f"confidence {conf} out of range [0.0, 1.0]")
    if not isinstance(data["affected_files"], list):
        raise ValueError("affected_files must be a list")
    if not all(isinstance(f, str) for f in data["affected_files"]):
        raise ValueError("affected_files entries must be strings")
    if not isinstance(data["probable_root_cause"], str):
        raise ValueError("probable_root_cause must be a string")
    if not isinstance(data["fix_plan"], str):
        raise ValueError("fix_plan must be a string")


async def call_llm(diagnosis: DiagnosisInput) -> tuple[DiagnosisReport, int, int]:
    """Call the LLM and return (DiagnosisReport, prompt_tokens, completion_tokens)."""
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY", "")
    base_url = os.environ.get("LLM_BASE_URL", _DEFAULT_BASE_URL).rstrip("/")
    model = os.environ.get("LLM_MODEL", _DEFAULT_MODEL)
    user_prompt = build_user_prompt(diagnosis)

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0,
                "max_tokens": 1024,
                "response_format": {"type": "json_object"},
            },
            timeout=60.0,
        )
        response.raise_for_status()

    body = response.json()
    usage = body.get("usage", {})
    prompt_tokens: int = usage.get("prompt_tokens", 0)
    completion_tokens: int = usage.get("completion_tokens", 0)
    logger.debug(
        "LLM usage for incident=%s prompt=%d completion=%d",
        diagnosis.incident_id, prompt_tokens, completion_tokens,
    )

    try:
        content = body["choices"][0]["message"]["content"]
        data = json.loads(content)
    except (KeyError, IndexError) as exc:
        raise ValueError(f"Unexpected LLM response shape: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM returned non-JSON content: {exc}") from exc

    _validate(data)

    report = DiagnosisReport(
        incident_id=diagnosis.incident_id,
        probable_root_cause=data["probable_root_cause"],
        confidence=float(data["confidence"]),
        affected_files=data["affected_files"],
        fix_plan=data["fix_plan"],
    )
    return report, prompt_tokens, completion_tokens
