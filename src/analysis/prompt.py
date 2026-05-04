from __future__ import annotations

from src.parsing.diagnosis import DiagnosisInput

SYSTEM_PROMPT = """\
You are a CI failure analyzer. Given evidence from a failed CI run, identify the root cause.

Respond with ONLY a JSON object — no markdown, no explanation — matching this schema exactly:
{
  "probable_root_cause": "<root cause description, or the string 'insufficient_information'>",
  "confidence": <float 0.0–1.0>,
  "affected_files": ["<repo-relative path>", ...],
  "fix_plan": "<concrete fix steps, or the string 'insufficient_information'>"
}

Rules:
- Set probable_root_cause to the string "insufficient_information" if you cannot determine the cause.
- Set fix_plan to the string "insufficient_information" if you cannot determine a fix.
- confidence: 0.0 = no idea, 1.0 = certain. Reflect actual certainty — do not inflate.
- affected_files: only include files you are confident are involved in the bug. May be empty.
- fix_plan: be concrete and reference specific files and changes where possible.\
"""


def build_user_prompt(diagnosis: DiagnosisInput) -> str:
    parts: list[str] = [
        f"Error type: {diagnosis.error_type}",
        f"Suspected files: {', '.join(diagnosis.suspected_files) if diagnosis.suspected_files else 'none identified'}",
        "",
        "Log evidence:",
        *diagnosis.top_lines,
    ]
    if diagnosis.code_context:
        parts.append("")
        parts.append("Code context:")
        for path, snippet in diagnosis.code_context.items():
            parts.append(f"\n--- {path} ---")
            parts.append(snippet)
    return "\n".join(parts)
