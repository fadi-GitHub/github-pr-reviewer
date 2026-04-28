from __future__ import annotations

import re
from urllib.parse import urlparse

_REPO_RE = re.compile(r"^([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)$")
_PR_URL_RE = re.compile(r"/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)/pull/(\d+)")


def parse_repo(value: str) -> tuple[str, str]:
    """Return (owner, name) from 'owner/repo' or any GitHub URL.

    Accepts:
      - owner/repo
      - https://github.com/owner/repo
      - https://github.com/owner/repo/pull/123 (the trailing PR is ignored)

    Raises:
        ValueError: if the input cannot be parsed.
    """
    value = value.strip().rstrip("/")

    match = _REPO_RE.match(value)
    if match:
        return match.group(1), match.group(2)

    parsed = urlparse(value)
    if "github.com" in parsed.netloc:
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2:
            return parts[0], parts[1]

    raise ValueError(f"Could not parse repository from: {value!r}")


def parse_pr_reference(value: str) -> tuple[str, str, int]:
    """Return (owner, name, pr_number) from a PR URL.

    Accepts:
      - https://github.com/owner/repo/pull/123
      - github.com/owner/repo/pull/123
    """
    match = _PR_URL_RE.search(value.strip())
    if not match:
        raise ValueError(f"Could not parse PR reference from: {value!r}")
    return match.group(1), match.group(2), int(match.group(3))
