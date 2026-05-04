from __future__ import annotations

import json
import logging
import os

import httpx

from src.analysis.report import DiagnosisReport

from .patch import Patch, make_patch
from .prompt import SYSTEM_PROMPT, build_user_prompt

logger = logging.getLogger(__name__)

_DEFAULT_BASE_URL = "https://api.openai.com/v1"
_DEFAULT_MODEL = "gpt-4o"


def _validate(data: dict) -> None:
    required = {"diff", "explanation"}
    missing = required - data.keys()
    if missing:
        raise ValueError(f"LLM response missing required fields: {missing}")
    if not isinstance(data["diff"], str):
        raise ValueError("diff must be a string")
    if not isinstance(data["explanation"], str):
        raise ValueError("explanation must be a string")
    if not data["explanation"].strip():
        raise ValueError("explanation must not be empty")


async def call_llm(
    report: DiagnosisReport,
    code_context: dict[str, str],
    previous_diff: str | None = None,
    validation_output: str | None = None,
) -> tuple[Patch, int, int]:
    """Call the LLM and return (Patch, prompt_tokens, completion_tokens)."""
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY", "")
    base_url = os.environ.get("LLM_BASE_URL", _DEFAULT_BASE_URL).rstrip("/")
    model = os.environ.get("LLM_MODEL", _DEFAULT_MODEL)
    user_prompt = build_user_prompt(report, code_context, previous_diff, validation_output)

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
        "patching LLM usage for incident=%s prompt=%d completion=%d",
        report.incident_id, prompt_tokens, completion_tokens,
    )

    try:
        content = body["choices"][0]["message"]["content"]
        data = json.loads(content)
    except (KeyError, IndexError) as exc:
        raise ValueError(f"Unexpected LLM response shape: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM returned non-JSON content: {exc}") from exc

    _validate(data)

    patch = make_patch(
        incident_id=report.incident_id,
        diff=data["diff"],
        explanation=data["explanation"],
        affected_files=report.affected_files,
    )
    return patch, prompt_tokens, completion_tokens
