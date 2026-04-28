from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from github_client import GitHubClient
from prompts import REVIEW_PROMPT, SUMMARY_PROMPT
from repo_parser import parse_pr_reference, parse_repo
from summarizer import LLMSummarizer

load_dotenv()

mcp = FastMCP(name="github-pr-summarizer", stateless_http=True)

_github = GitHubClient(token=os.getenv("GITHUB_TOKEN"))
_llm = LLMSummarizer(
    api_key=os.getenv("OPENAI_API_KEY"),
    default_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
)

_DEFAULT_DIFF_BUDGET = 60_000


def _format_pr_context(
    meta: dict[str, Any],
    diff: str,
    max_diff_chars: int = _DEFAULT_DIFF_BUDGET,
) -> str:
    """Build the user message we send to the LLM (metadata + truncated diff)."""
    truncated = diff
    if len(diff) > max_diff_chars:
        truncated = (
            diff[:max_diff_chars]
            + f"\n\n... [diff truncated at {max_diff_chars} characters]"
        )
    return (
        f"Title: {meta['title']}\n"
        f"Author: {meta['author']}\n"
        f"State: {meta['state']}\n"
        f"Branch: {meta['base']} <- {meta['head']}\n"
        f"Stats: +{meta['additions']} -{meta['deletions']} across "
        f"{meta['changed_files']} files\n\n"
        f"Description:\n{meta['body'] or '(no description)'}\n\n"
        f"Diff:\n```diff\n{truncated}\n```"
    )


@mcp.tool()
def list_pull_requests(
    repo: str,
    state: str = "open",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """List pull requests for a repository.

    Args:
        repo: Repository in 'owner/repo' form or any GitHub URL.
        state: One of 'open', 'closed', or 'all'. Defaults to 'open'.
        limit: Maximum number of PRs to return (1-100). Defaults to 20.
    """
    try:
        owner, name = parse_repo(repo)
        return _github.list_pulls(owner, name, state=state, per_page=limit)
    except Exception as exc:
        return [{"error": str(exc)}]


@mcp.tool()
def get_pull_request(repo: str, pr_number: int) -> dict[str, Any]:
    """Return curated metadata for a single pull request."""
    try:
        owner, name = parse_repo(repo)
        return _github.get_pull(owner, name, pr_number)
    except Exception as exc:
        return {"error": str(exc)}


@mcp.tool()
def list_pull_request_files(repo: str, pr_number: int) -> list[dict[str, Any]]:
    """List the files changed by a pull request, with per-file stats."""
    try:
        owner, name = parse_repo(repo)
        return _github.list_pull_files(owner, name, pr_number)
    except Exception as exc:
        return [{"error": str(exc)}]


@mcp.tool()
def get_pull_request_diff(
    repo: str,
    pr_number: int,
    max_chars: int = 50_000,
) -> str:
    """Return the raw unified diff of a PR, truncated to max_chars."""
    try:
        owner, name = parse_repo(repo)
        diff = _github.get_pull_diff(owner, name, pr_number)
        if len(diff) > max_chars:
            return (
                diff[:max_chars]
                + f"\n\n... [diff truncated at {max_chars} characters]"
            )
        return diff
    except Exception as exc:
        return f"Error: {exc}"


@mcp.tool()
def summarize_pull_request(
    repo: str,
    pr_number: int,
    model: str | None = None,
) -> str:
    """Summarize a pull request: what it does, how, and what to watch for."""
    try:
        owner, name = parse_repo(repo)
        meta = _github.get_pull(owner, name, pr_number)
        diff = _github.get_pull_diff(owner, name, pr_number)
        return _llm.complete(
            SUMMARY_PROMPT,
            _format_pr_context(meta, diff),
            model=model,
        )
    except Exception as exc:
        return f"Error summarizing PR: {exc}"


@mcp.tool()
def review_pull_request(
    repo: str,
    pr_number: int,
    model: str | None = None,
) -> str:
    """Produce a short code review with risks, smells, and suggestions."""
    try:
        owner, name = parse_repo(repo)
        meta = _github.get_pull(owner, name, pr_number)
        diff = _github.get_pull_diff(owner, name, pr_number)
        return _llm.complete(
            REVIEW_PROMPT,
            _format_pr_context(meta, diff),
            model=model,
        )
    except Exception as exc:
        return f"Error reviewing PR: {exc}"


@mcp.tool()
def summarize_pr_url(url: str, model: str | None = None) -> str:
    """Convenience tool that takes a full PR URL.

    Example URL: https://github.com/owner/repo/pull/123
    """
    try:
        owner, name, pr_number = parse_pr_reference(url)
        meta = _github.get_pull(owner, name, pr_number)
        diff = _github.get_pull_diff(owner, name, pr_number)
        return _llm.complete(
            SUMMARY_PROMPT,
            _format_pr_context(meta, diff),
            model=model,
        )
    except Exception as exc:
        return f"Error: {exc}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
