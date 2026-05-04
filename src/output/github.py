from __future__ import annotations

import logging

from src.retrieval.client import make_github_client

logger = logging.getLogger(__name__)


async def post_pr_comment(repo: str, pr_number: int, body: str) -> None:
    async with make_github_client() as client:
        response = await client.post(
            f"/repos/{repo}/issues/{pr_number}/comments",
            json={"body": body},
        )
        response.raise_for_status()
    logger.info("posted PR comment on %s#%d", repo, pr_number)
