# Architecture — CI Debugger Pipeline

The pipeline is a linear sequence of layers. Each layer consumes the output of the
previous one and produces a richer object. Layers are decoupled: they communicate
only through the canonical data shapes defined in `docs/api-contracts.md`.

```
GitHub webhook
      │
      ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 1 — Ingestion (src/ingestion/)                   │
│  Webhook listener + HMAC verification                   │
│  Output: Incident  (status: pending)  → SQLite          │
└────────────────────────┬────────────────────────────────┘
                         │ Incident
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 2 — Retrieval (src/retrieval/)                   │
│  GitHub API: jobs, logs, workflow YAML, PR diff         │
│  Output: FailureBundle               → SQLite          │
└────────────────────────┬────────────────────────────────┘
                         │ FailureBundle
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 3 — Reproduction (src/repro/)                    │
│  Docker-based failure reproduction                      │
│  Output: ReproResult                 → SQLite          │
└────────────────────────┬────────────────────────────────┘
                         │ ReproResult
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 4 — Parsing (src/parsing/)                       │
│  Log parsing, error classification, evidence extraction │
│  Output: DiagnosisInput              → SQLite          │
└────────────────────────┬────────────────────────────────┘
                         │ DiagnosisInput
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 5 — Analysis (src/analysis/)                     │
│  LLM root-cause analysis                                │
│  Output: DiagnosisReport             → SQLite          │
└────────────────────────┬────────────────────────────────┘
                         │ DiagnosisReport
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 6 — Patching (src/patching/)                     │
│  LLM patch generation                                   │
│  Output: Patch                       → SQLite          │
└────────────────────────┬────────────────────────────────┘
                         │ Patch
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 7 — Validation (src/validation/)                 │
│  Docker-based patch validation loop                     │
│  Output: ValidationResult            → SQLite          │
└────────────────────────┬────────────────────────────────┘
                         │ ValidationResult (status: pass)
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 8 — Output (src/output/)                         │
│  GitHub PR comment or draft PR                          │
└─────────────────────────────────────────────────────────┘

Layer 9 — Orchestration (src/orchestration/)
  Queue, worker pool, dedup, cost controls ($0.50/incident),
  timeout enforcement (10 min/Docker run).
```

## Key invariants

- Every layer reads from SQLite and writes back to SQLite before handing off.
- Incident status tracks pipeline progress: `pending → processing → done | failed`.
- No layer skips or bypasses the layer before it.
- Log data is always sliced (±50 lines) before reaching Layer 5. Raw blobs never
  touch the LLM.
- Patches are never surfaced to GitHub unless `validation.status == 'pass'`.
