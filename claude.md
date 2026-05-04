# CI Debugger

Automated GitHub Actions failure analysis pipeline. Ingests failed workflow runs via webhook,
reproduces failures in Docker, parses error signals, runs LLM root-cause analysis, generates
and validates patches, then posts results back to GitHub as PR comments or draft PRs.

Architecture reference: `docs/architecture.md` (layers 0–10, read before touching core pipeline)

---

## Project structure

```
src/
  ingestion/     # Layer 1 — webhook listener, incident queue
  retrieval/     # Layer 2 — GitHub API: logs, jobs, workflow YAML, PR diff
  repro/         # Layer 3 — Docker-based reproduction engine
  parsing/       # Layer 4 — log parsing, error classification, evidence extraction
  analysis/      # Layer 5 — LLM root-cause analysis
  patching/      # Layer 6 — patch generation
  validation/    # Layer 7 — patch validation loop
  output/        # Layer 8 — GitHub comment / draft PR creation
  orchestration/ # Layer 9 — queue, worker pool, dedup, cost controls
docs/
  architecture.md
  api-contracts.md  # incident object, failure bundle, diagnosis report, patch schemas
tests/
  fixtures/      # sample GitHub webhook payloads, raw log zips, repro outputs
```

---

## Core data shapes

Four canonical objects flow through the pipeline. Their schemas live in `docs/api-contracts.md`.
Read that file before adding fields or changing types.

- **Incident** — output of layer 1: `repo, workflow_name, run_id, job_id, sha, branch, pr_number`
- **Failure bundle** — output of layer 2: `failing_step, command, raw_log, workflow_yaml, changed_files[]`
- **Diagnosis input** — output of layer 4: `error_type, top_lines[], suspected_files[], code_context`
- **Diagnosis report** — output of layer 5: `probable_root_cause, confidence, affected_files[], fix_plan`

Never add ad-hoc fields directly to these objects. Open `docs/api-contracts.md` and update the
schema there first, then implement.

---

## Commands

```bash
# Run full test suite
npm test

# Run a single layer's tests
npm test -- --testPathPattern=src/parsing

# Start webhook listener locally (requires .env)
npm run dev

# Reproduce a specific failed run
npm run repro -- --run-id=<id> --repo=<owner/repo>

# Lint
npm run lint
```

`.env.example` lists all required env vars. Never commit `.env`.

---

## Key constraints

**GitHub API**: Use Octokit (`@octokit/rest`). Don't write raw fetch calls against api.github.com.
Rate limit: 5000 req/hr authenticated. Log `x-ratelimit-remaining` on every response in debug mode.

**Docker**: All repro and validation runs use `--rm` (ephemeral). No named containers. Working dir
is always `/repo` inside the container. Capture stdout, stderr, and exit code — never just exit code.

**LLM calls** (layer 5 and 6): Model is `openai/gpt-oss-120b`, temperature `0`, max_tokens `1024`.
Always request JSON output. Validate the schema before accepting the response. `insufficient_information`
must be a valid answer from the model — never force a guess by removing it from the schema.

**Cost controls**: Hard limit of $0.50 LLM spend per incident. Hard timeout of 10 min per Docker run.
Both are enforced in `src/orchestration/limits.py` — don't bypass them for "just this test."

**Log slicing**: Never pass raw log output directly to the LLM. Always pass the parsed evidence
packet from layer 4. The slicing window is ±50 lines around the first error marker.

---

## Testing conventions

- Each layer has unit tests in `tests/unit/<layer>/`
- Integration tests use fixture payloads from `tests/fixtures/` — don't make live GitHub API calls in tests
- Repro tests run against a local Docker daemon — skip with `SKIP_DOCKER=1` if Docker isn't available
- When adding a new error classifier in layer 4, add a corresponding fixture log in `tests/fixtures/logs/`

---

## What not to do

- Don't add new npm dependencies without checking if the stdlib or an existing dep handles it
- Don't change the LLM prompt format in `src/analysis/` without updating `tests/unit/analysis/`
- Don't surface a patch to GitHub (layer 8) if `validation.status !== 'pass'`
- Don't poll GitHub for workflow runs — webhook only, with polling strictly as a fallback flag
- Don't catch and swallow Docker errors — let them propagate as typed errors to the orchestrator