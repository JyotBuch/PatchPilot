from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass
class JobInfo:
    job_id: int
    job_name: str
    step_name: str


async def fetch_failed_job(client: httpx.AsyncClient, repo: str, run_id: int) -> JobInfo:
    """Find the first failed job and failed step for a workflow run.

    Raises ValueError if no failed job or step is found.
    Raises httpx.HTTPStatusError on API errors.
    """
    response = await client.get(f"/repos/{repo}/actions/runs/{run_id}/jobs")
    response.raise_for_status()
    data = response.json()

    for job in data.get("jobs", []):
        if job.get("conclusion") != "failure":
            continue
        job_id: int = job["id"]
        job_name: str = job["name"]
        for step in job.get("steps", []):
            if step.get("conclusion") == "failure":
                return JobInfo(
                    job_id=job_id,
                    job_name=job_name,
                    step_name=step["name"],
                )
        # Job failed but no individual step marked failed — return job with unknown step
        return JobInfo(job_id=job_id, job_name=job_name, step_name="unknown")

    raise ValueError(f"No failed job found for run {run_id} in {repo}")
