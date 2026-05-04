from __future__ import annotations

from src.analysis.report import DiagnosisReport

SYSTEM_PROMPT = """\
You are a code patch generator. Given a CI failure diagnosis, produce a unified diff patch that fixes the bug.

Respond with ONLY a JSON object — no markdown, no text outside the JSON:
{
  "diff": "<unified diff in standard format, or the string 'insufficient_information'>",
  "explanation": "<1–3 sentences: what the patch changes and why it fixes the bug>"
}

Unified diff format rules:
- Header lines: --- a/<file>  and  +++ b/<file>
- Hunk header: @@ -<start>,<count> +<start>,<count> @@
- Context lines (unchanged): space prefix
- Removed lines: - prefix
- Added lines: + prefix

Rules:
- Set diff to the string "insufficient_information" if you cannot produce a confident, correct patch.
- Only fix the specific bug — do not refactor, rename, or improve unrelated code.
- explanation must always be a non-empty string.\
"""


def build_user_prompt(
    report: DiagnosisReport,
    code_context: dict[str, str],
    previous_diff: str | None = None,
    validation_output: str | None = None,
) -> str:
    parts: list[str] = [
        f"Root cause: {report.probable_root_cause}",
        f"Fix plan: {report.fix_plan}",
        f"Affected files: {', '.join(report.affected_files) if report.affected_files else 'unknown'}",
    ]
    if code_context:
        parts.append("")
        parts.append("Source code of affected files:")
        for path, snippet in code_context.items():
            parts.append(f"\n--- {path} ---")
            parts.append(snippet)
    if previous_diff is not None and validation_output is not None:
        parts += [
            "",
            "Previous patch attempt failed validation:",
            f"```diff\n{previous_diff}\n```",
            "",
            "Validation failure output (truncated to 500 chars):",
            validation_output[:500],
            "",
            "Generate a corrected patch that addresses the above failure.",
        ]
    return "\n".join(parts)
