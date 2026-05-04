# API Contracts — Canonical Data Shapes

These are the four objects that flow between pipeline layers.
**Never add fields without updating this file first.**

---

## Incident  (Layer 1 output)

```python
@dataclass
class Incident:
    id: str                  # SHA256(repo + ":" + workflow_name + ":" + sha)
    repo: str                # "owner/repo"
    workflow_name: str       # human-readable workflow name from GitHub
    run_id: int              # GitHub Actions run ID
    job_id: int | None       # filled by Layer 2; None until then
    sha: str                 # head commit SHA
    branch: str              # head branch name
    pr_number: int | None    # PR number if triggered by a PR, else None
    status: Literal['pending', 'processing', 'done', 'failed']
    created_at: str          # ISO 8601 UTC
```

Status transitions:
- Layer 1 creates with `pending`
- Layer 2 sets `processing` on start, `failed` on error
- Layer 9 sets `done` after full pipeline completion

---

## FailureBundle  (Layer 2 output)

```python
@dataclass
class ChangedFile:
    filename: str            # repo-relative path
    status: str              # "added" | "modified" | "removed" | "renamed"
    patch: str | None        # unified diff, None for binary files

@dataclass
class FailureBundle:
    incident_id: str
    failing_job: str         # job name from GitHub Actions
    failing_step: str        # step name from GitHub Actions
    failing_command: str | None   # extracted from "Run <cmd>" log prefix
    log_window: list[str]    # ±50 lines around first error; timestamps stripped
    workflow_yaml: str | None     # raw YAML of the workflow file
    changed_files: list[ChangedFile]  # from PR diff; empty if no PR
    source_snippets: dict[str, str]   # filepath → file content (files cited in logs)
    fetched_at: str          # ISO 8601 UTC
```

---

## DiagnosisInput  (Layer 4 output)

```python
@dataclass
class DiagnosisInput:
    incident_id: str
    error_type: str          # classified error category (e.g. "test_failure", "build_error")
    top_lines: list[str]     # most relevant lines from log_window
    suspected_files: list[str]   # file paths mentioned in error output
    code_context: dict[str, str] # filepath → relevant snippet
```

---

## ReproResult  (Layer 3 output)

```python
@dataclass
class ReproResult:
    incident_id: str
    exit_code: int           # -1 if timed out
    stdout: str
    stderr: str
    timed_out: bool
    reproduced_at: str       # ISO 8601 UTC
```

---

## Patch  (Layer 6 output)

```python
@dataclass
class Patch:
    incident_id: str
    diff: str              # unified diff, or the literal string "insufficient_information"
    explanation: str       # 1–3 sentence human-readable description of the change
    affected_files: list[str]
    generated_at: str      # ISO 8601 UTC
```

---

## DiagnosisReport  (Layer 5 output)

```python
@dataclass
class DiagnosisReport:
    incident_id: str
    probable_root_cause: str | Literal['insufficient_information']
    confidence: float        # 0.0–1.0
    affected_files: list[str]
    fix_plan: str | Literal['insufficient_information']
```

`insufficient_information` is always a valid value — never remove it from the schema.
