"""Synchronous GitHub REST API client covering the endpoints we need."""
from __future__ import annotations

from typing import Any

import httpx

GITHUB_API = "https://api.github.com"
USER_AGENT = "mcp-pr-summarizer"


class GitHubClient:
    """Minimal GitHub client built on httpx.

    The client is intentionally small: it only exposes the endpoints needed by
    the MCP tools (list / get / files / diff). Each method returns a curated
    dict so the LLM never sees fields it does not need.
    """

    def __init__(self, token: str | None = None, timeout: float = 30.0) -> None:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": USER_AGENT,
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(base_url=GITHUB_API, headers=headers, timeout=timeout)

    def list_pulls(
        self,
        owner: str,
        name: str,
        state: str = "open",
        per_page: int = 20,
    ) -> list[dict[str, Any]]:
        per_page = max(1, min(per_page, 100))
        resp = self._client.get(
            f"/repos/{owner}/{name}/pulls",
            params={"state": state, "per_page": per_page},
        )
        resp.raise_for_status()
        return [self._summarize_pull(p) for p in resp.json()]

    def get_pull(self, owner: str, name: str, pr_number: int) -> dict[str, Any]:
        resp = self._client.get(f"/repos/{owner}/{name}/pulls/{pr_number}")
        resp.raise_for_status()
        return self._curate_pull(resp.json())

    def list_pull_files(
        self,
        owner: str,
        name: str,
        pr_number: int,
    ) -> list[dict[str, Any]]:
        resp = self._client.get(
            f"/repos/{owner}/{name}/pulls/{pr_number}/files",
            params={"per_page": 100},
        )
        resp.raise_for_status()
        return [
            {
                "filename": f["filename"],
                "status": f["status"],
                "additions": f["additions"],
                "deletions": f["deletions"],
                "changes": f["changes"],
            }
            for f in resp.json()
        ]

    def get_pull_diff(self, owner: str, name: str, pr_number: int) -> str:
        resp = self._client.get(
            f"/repos/{owner}/{name}/pulls/{pr_number}",
            headers={"Accept": "application/vnd.github.v3.diff"},
        )
        resp.raise_for_status()
        return resp.text

    @staticmethod
    def _summarize_pull(p: dict[str, Any]) -> dict[str, Any]:
        return {
            "number": p["number"],
            "title": p["title"],
            "state": p["state"],
            "author": p["user"]["login"],
            "draft": p.get("draft", False),
            "url": p["html_url"],
            "created_at": p["created_at"],
            "updated_at": p["updated_at"],
        }

    @staticmethod
    def _curate_pull(p: dict[str, Any]) -> dict[str, Any]:
        return {
            "number": p["number"],
            "title": p["title"],
            "state": p["state"],
            "author": p["user"]["login"],
            "body": p.get("body") or "",
            "head": p["head"]["ref"],
            "base": p["base"]["ref"],
            "additions": p.get("additions", 0),
            "deletions": p.get("deletions", 0),
            "changed_files": p.get("changed_files", 0),
            "merged": p.get("merged", False),
            "url": p["html_url"],
            "created_at": p["created_at"],
            "updated_at": p["updated_at"],
        }
