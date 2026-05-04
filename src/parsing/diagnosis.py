from __future__ import annotations

from dataclasses import dataclass

from src.repro.result import ReproResult
from src.retrieval.bundle import FailureBundle

from .classifier import classify_error
from .extractor import extract_suspected_files, extract_top_lines


@dataclass
class DiagnosisInput:
    incident_id: str
    error_type: str
    top_lines: list[str]
    suspected_files: list[str]
    code_context: dict[str, str]


def make_diagnosis_input(bundle: FailureBundle, result: ReproResult) -> DiagnosisInput:
    log_lines = bundle.log_window
    error_type = classify_error(log_lines, timed_out=result.timed_out)
    top_lines = extract_top_lines(log_lines)
    suspected_files = extract_suspected_files(log_lines)
    code_context = {
        f: bundle.source_snippets[f]
        for f in suspected_files
        if f in bundle.source_snippets
    }
    return DiagnosisInput(
        incident_id=bundle.incident_id,
        error_type=error_type,
        top_lines=top_lines,
        suspected_files=suspected_files,
        code_context=code_context,
    )
