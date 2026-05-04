# PatchPilot

Automated CI failure analysis and patch generation. PatchPilot listens for failing GitHub Actions runs, reproduces the failure in Docker, uses an LLM to diagnose the root cause, generates a patch, validates it in Docker, and posts the result as a PR comment — without any manual intervention.

---

## How it works

```
GitHub webhook → Ingestion → Retrieval → Reproduction → Parsing
                                                              ↓
GitHub PR comment ← Output ← Validation ← Patching ← Analysis
```

| Layer | What it does |
|---|---|
| 1 · Ingestion | Receives GitHub webhook, verifies HMAC signature, queues incident |
| 2 · Retrieval | Fetches job logs, workflow YAML, and PR diff from GitHub API |
| 3 · Reproduction | Clones repo at failing SHA and reruns the failing command in Docker |
| 4 · Parsing | Classifies error type, extracts top signal lines and suspected files |
| 5 · Analysis | LLM root-cause analysis on the parsed evidence |
| 6 · Patching | LLM generates a unified diff patch |
| 7 · Validation | Applies the patch in Docker and reruns tests; retries with LLM refinement on failure (up to 3 attempts) |
| 8 · Output | Posts a PR comment with root cause, confidence, and diff — only on `pass` |
| 9 · Orchestration | Background worker, dedup, cost controls ($0.50/incident), timeouts |

Every layer persists its output to SQLite before handing off, making the pipeline resumable and auditable.

---

## Requirements

- Python 3.11+
- Docker (running locally or on the server)
- GitHub personal access token with `repo` and `workflow` scopes
- OpenAI API key

---

## Setup

```bash
git clone https://github.com/JyotBuch/PatchPilot
cd PatchPilot
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in values
```

**.env**
```
GITHUB_TOKEN=ghp_...
GITHUB_WEBHOOK_SECRET=your-secret
OPENAI_API_KEY=sk-...
```

Optional env vars:
```
LLM_MODEL=gpt-4o          # default
LLM_BASE_URL=...           # override for non-OpenAI endpoints
ENABLE_POLLING=1           # poll GitHub instead of waiting for webhooks
```

---

## Running

**Start the server** (background worker starts automatically):
```bash
uvicorn src.main:app --reload
```

**Expose it to GitHub** (for local development):
```bash
ngrok http 8000
# then set your repo webhook URL to: https://<ngrok-url>/webhook
```

**Run a demo against a specific failing run:**
```bash
python demo.py --repo <owner/repo> --run-id <run-id>
```

Grab the latest failing run ID automatically:
```bash
RUN_ID=$(gh run list --repo <owner/repo> --status failure --limit 1 \
  --json databaseId --jq '.[0].databaseId')
python demo.py --repo <owner/repo> --run-id $RUN_ID
```

---

## Tests

```bash
pytest tests/unit/
```

177 unit tests, no live API or Docker calls required. Docker tests can be skipped with `SKIP_DOCKER=1`.

---

## Project structure

```
src/
  ingestion/     # Layer 1
  retrieval/     # Layer 2
  repro/         # Layer 3
  parsing/       # Layer 4
  analysis/      # Layer 5
  patching/      # Layer 6
  validation/    # Layer 7
  output/        # Layer 8
  orchestration/ # Layer 9
  main.py        # FastAPI app entry point
docs/
  architecture.md
  api-contracts.md
tests/
  unit/
  fixtures/
demo.py
```

---

## Guardrails

- **Cost cap**: $0.50 LLM spend per incident (hard limit, raises `CostLimitExceeded`)
- **Docker timeout**: 10 minutes per run, enforced with `asyncio.wait_for`
- **Patch gating**: patches are never posted to GitHub unless validation passes
- **Log slicing**: raw logs are never sent to the LLM; only ±50 lines around the first error marker
- **Agentic retry**: validation failure feeds back into the LLM as refinement context — up to 3 attempts before giving up

---

## Webhook setup (GitHub)

1. Go to your repo → Settings → Webhooks → Add webhook
2. Payload URL: `https://<your-server>/webhook`
3. Content type: `application/json`
4. Secret: same value as `GITHUB_WEBHOOK_SECRET` in `.env`
5. Events: select **Workflow runs**
