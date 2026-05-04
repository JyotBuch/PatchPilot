#!/usr/bin/env python3
"""
PatchPilot demo — run the full pipeline against a real GitHub Actions failure.

Usage:
  python demo.py --repo <owner/repo> --run-id <run_id>
  python demo.py --incident-id <id>   # resume an existing incident
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

# ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent))

logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s %(name)s: %(message)s",
)

from src.analysis.store import ReportStore
from src.ingestion.incident import make_incident
from src.ingestion.store import IncidentStore
from src.orchestration import pipeline
from src.patching.store import PatchStore
from src.repro.store import ReproStore
from src.retrieval.store import BundleStore
from src.validation.store import ValidationStore


def _section(title: str) -> None:
    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print('─' * 60)


def _check_env() -> None:
    missing = []
    if not os.environ.get("GITHUB_TOKEN"):
        missing.append("GITHUB_TOKEN")
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY")):
        missing.append("OPENAI_API_KEY")
    if missing:
        print(f"[error] missing env vars: {', '.join(missing)}")
        print("  Set them in .env and run:  source .env  (or use export)")
        sys.exit(1)


def _make_fake_payload(repo: str, run_id: int) -> dict:
    owner, name = repo.split("/", 1)
    return {
        "action": "completed",
        "workflow_run": {
            "id": run_id,
            "name": "CI",
            "head_sha": "0000000000000000000000000000000000000000",
            "head_branch": "main",
            "conclusion": "failure",
            "pull_requests": [],
        },
        "repository": {"id": 0, "full_name": repo, "private": False},
        "sender": {"login": owner},
    }


async def _run_demo(incident_id: str) -> None:
    store = IncidentStore()
    incident = store.get(incident_id)
    if incident is None:
        print(f"[error] incident {incident_id!r} not found in DB")
        sys.exit(1)

    _section(f"Incident  {incident_id[:16]}…")
    print(f"  repo     : {incident.repo}")
    print(f"  workflow : {incident.workflow_name}")
    print(f"  run_id   : {incident.run_id}")
    print(f"  branch   : {incident.branch}")
    print(f"  pr       : #{incident.pr_number}" if incident.pr_number else "  pr       : none")

    print("\nRunning pipeline…  (this may take a few minutes)")

    await pipeline.process_incident(incident_id)

    incident = store.get(incident_id)

    _section("Layer 2 — Failure Bundle")
    bundle = BundleStore().get(incident_id)
    if bundle:
        print(f"  failing step    : {bundle.failing_step}")
        print(f"  failing command : {bundle.failing_command}")
        print(f"  log window      : {len(bundle.log_window)} lines")
        print(f"  changed files   : {len(bundle.changed_files)}")
    else:
        print("  (not available)")

    _section("Layer 3 — Reproduction")
    repro = ReproStore().get(incident_id)
    if repro:
        status = "REPRODUCED" if repro.exit_code != 0 else "did not reproduce"
        print(f"  status   : {status} (exit_code={repro.exit_code})")
        print(f"  timed out: {repro.timed_out}")
        if repro.stdout.strip():
            print(f"  stdout   : {repro.stdout[:300].strip()}")
    else:
        print("  (not available)")

    _section("Layer 5 — Root-Cause Analysis")
    report = ReportStore().get(incident_id)
    if report:
        print(f"  root cause : {report.probable_root_cause}")
        print(f"  confidence : {report.confidence:.0%}")
        print(f"  fix plan   : {report.fix_plan}")
        print(f"  files      : {', '.join(report.affected_files) or 'none'}")
    else:
        print("  (not available)")

    _section("Layer 6 — Generated Patch")
    patch = PatchStore().get(incident_id)
    if patch:
        if patch.diff == "insufficient_information":
            print("  insufficient information — no patch generated")
        else:
            print(f"  explanation : {patch.explanation}")
            print()
            for line in patch.diff.splitlines()[:40]:
                prefix = line[:1]
                if prefix == "+":
                    print(f"  \033[32m{line}\033[0m")
                elif prefix == "-":
                    print(f"  \033[31m{line}\033[0m")
                else:
                    print(f"  {line}")
    else:
        print("  (not available)")

    _section("Layer 7 — Validation")
    val = ValidationStore().get(incident_id)
    if val:
        color = "\033[32m" if val.status == "pass" else "\033[31m"
        reset = "\033[0m"
        print(f"  status   : {color}{val.status.upper()}{reset}")
        print(f"  exit code: {val.exit_code}")
        if val.status == "pass":
            print("  Patch validated in Docker!")
        else:
            print(f"  stderr   : {val.stderr[:200].strip()}")
    else:
        print("  (not available)")

    _section("Summary")
    print(f"  incident status : {incident.status}")
    if val and val.status == "pass" and incident.pr_number:
        print(f"  PR comment posted to #{incident.pr_number}")
    elif val and val.status == "pass":
        print("  patch passed validation — no PR to comment on")
    else:
        print("  patch did not pass validation — nothing posted to GitHub")


def main() -> None:
    parser = argparse.ArgumentParser(description="PatchPilot demo")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--incident-id", help="Resume an existing incident by ID")
    group.add_argument("--run-id", type=int, help="GitHub Actions run ID")
    parser.add_argument("--repo", help="owner/repo (required with --run-id)")
    args = parser.parse_args()

    _check_env()

    if args.run_id:
        if not args.repo:
            parser.error("--repo is required with --run-id")
        payload = _make_fake_payload(args.repo, args.run_id)
        incident = make_incident(payload)
        IncidentStore().save(incident)
        incident_id = incident.id
        print(f"Created incident {incident_id[:16]}… for {args.repo} run #{args.run_id}")
    else:
        incident_id = args.incident_id

    asyncio.run(_run_demo(incident_id))


if __name__ == "__main__":
    main()
