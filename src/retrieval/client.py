from __future__ import annotations

import logging
import os

import httpx

logger = logging.getLogger(__name__)

_GITHUB_API = "https://api.github.com"


class _RateLimitLoggingTransport(httpx.AsyncBaseTransport):
    """Wrap another transport to log x-ratelimit-remaining at DEBUG level."""

    def __init__(self, wrapped: httpx.AsyncBaseTransport) -> None:
        self._wrapped = wrapped

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        response = await self._wrapped.handle_async_request(request)
        remaining = response.headers.get("x-ratelimit-remaining")
        if remaining is not None:
            logger.debug("GitHub rate-limit remaining: %s", remaining)
        return response


def make_github_client(token: str | None = None) -> httpx.AsyncClient:
    """Return an authenticated async httpx client for the GitHub REST API."""
    auth_token = token or os.environ.get("GITHUB_TOKEN", "")
    headers: dict[str, str] = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    transport = _RateLimitLoggingTransport(httpx.AsyncHTTPTransport())
    return httpx.AsyncClient(
        base_url=_GITHUB_API,
        headers=headers,
        transport=transport,
        timeout=30,
        follow_redirects=True,
    )
