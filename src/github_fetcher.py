"""GitHub REST API tree and concurrent raw Python file fetcher."""

from __future__ import annotations

import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import PurePosixPath
from urllib.parse import quote, urlparse

import requests

GITHUB_API_BASE = "https://api.github.com"
GITHUB_RAW_BASE = "https://raw.githubusercontent.com"

EXCLUDED_DIRS = frozenset(
    {
        "tests",
        "test",
        "docs",
        "doc",
        "migrations",
        "venv",
        ".venv",
        "env",
        ".env",
        "__pycache__",
        "build",
        "dist",
        "examples",
        "example",
        ".git",
        ".github",
        "node_modules",
        ".tox",
        ".nox",
        ".eggs",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "site-packages",
    }
)

_VALID_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class GitHubFetcherError(Exception):
    """Base exception raised by the GitHub fetcher."""


class InvalidRepoURLError(GitHubFetcherError):
    """Raised when the provided GitHub repository URL is invalid."""


class RepoNotFoundError(GitHubFetcherError):
    """Raised when the repository or branch cannot be found (404 / private)."""


class RateLimitError(GitHubFetcherError):
    """Raised when the GitHub API rate limit is exceeded (403 / 429)."""


class NoPythonFilesError(GitHubFetcherError):
    """Raised when no eligible Python files are found in the repository."""


def parse_github_url(repo_url: str) -> tuple[str, str]:
    """Extract ``(owner, repo)`` from a GitHub repository URL.

    Accepts formats such as:
    - ``https://github.com/owner/repo``
    - ``https://github.com/owner/repo/``
    - ``https://github.com/owner/repo.git``
    - ``https://github.com/owner/repo/tree/main``
    """
    raw = (repo_url or "").strip()
    if not raw:
        raise InvalidRepoURLError("Please enter a GitHub repository URL.")

    if "://" not in raw:
        if raw.startswith("github.com/"):
            raw = f"https://{raw}"
        else:
            raise InvalidRepoURLError(
                f"Invalid GitHub URL '{repo_url}'. Expected format: https://github.com/owner/repo"
            )

    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise InvalidRepoURLError(f"Unsupported URL scheme '{parsed.scheme}'. Use https://github.com/owner/repo.")

    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise InvalidRepoURLError(
            f"Unsupported host '{parsed.netloc}'. Only github.com URLs are supported."
        )

    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        raise InvalidRepoURLError(
            f"Invalid GitHub URL '{repo_url}'. Expected https://github.com/owner/repo."
        )

    owner = parts[0]
    repo = parts[1][:-4] if parts[1].endswith(".git") else parts[1]

    if not owner or not repo or not _VALID_SEGMENT_RE.match(owner) or not _VALID_SEGMENT_RE.match(repo):
        raise InvalidRepoURLError(f"Invalid owner or repository name in '{repo_url}'.")

    return owner, repo


def _is_eligible_python_file(path: str) -> bool:
    if not path.endswith(".py"):
        return False
    parts = path.split("/")
    dir_parts = [p.lower() for p in parts[:-1]]
    if any(part in EXCLUDED_DIRS or part.endswith(".egg-info") for part in dir_parts):
        return False
    return True


def _prioritize_paths(paths: list[str]) -> list[str]:
    """Prioritize shallower paths and package roots (``__init__.py``)."""
    return sorted(
        paths,
        key=lambda p: (
            p.count("/"),
            0 if PurePosixPath(p).name == "__init__.py" else 1,
            p.lower(),
        ),
    )


def _raise_for_status(resp: requests.Response, owner: str, repo: str) -> None:
    if resp.status_code == 404:
        raise RepoNotFoundError(
            f"Repository '{owner}/{repo}' was not found (404). "
            "Verify the URL or provide a GITHUB_TOKEN if it is private."
        )
    if resp.status_code == 401:
        raise GitHubFetcherError(
            "GitHub authentication failed (401). Please check your GITHUB_TOKEN."
        )
    if resp.status_code in (403, 429):
        remaining = resp.headers.get("X-RateLimit-Remaining")
        reset_ts = resp.headers.get("X-RateLimit-Reset")
        if remaining == "0" or resp.status_code == 429:
            reset_hint = ""
            if reset_ts and reset_ts.isdigit():
                dt = datetime.fromtimestamp(int(reset_ts), tz=timezone.utc)
                reset_hint = f" Limit resets at {dt.strftime('%H:%M:%S UTC')}."
            raise RateLimitError(
                "GitHub API rate limit exceeded (403)."
                f"{reset_hint} Add a GITHUB_TOKEN to raise the limit from 60 to 5,000 req/hr."
            )
        raise RateLimitError(
            f"Access forbidden (403) when accessing '{owner}/{repo}'. Provide a valid GITHUB_TOKEN."
        )
    if not resp.ok:
        raise GitHubFetcherError(
            f"GitHub API request failed with HTTP {resp.status_code}: {resp.text[:200]}"
        )


def fetch_repo_python_files(
    repo_url: str,
    token: str | None = None,
    max_files: int = 60,
) -> dict:
    """Fetch eligible Python source files from a GitHub repository via REST API.

    Returns:
        ``{"repo_name": "owner/repo", "default_branch": str, "files": {filepath: code_str},
        "total_py_files": int, "truncated": bool}``
    """
    owner, repo = parse_github_url(repo_url)
    effective_token = (token or "").strip() or (os.getenv("GITHUB_TOKEN") or "").strip() or None

    base_headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "RepoAtlas/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if effective_token:
        base_headers["Authorization"] = f"Bearer {effective_token}"

    thread_local = threading.local()

    def get_session() -> requests.Session:
        sess = getattr(thread_local, "session", None)
        if sess is None:
            sess = requests.Session()
            sess.headers.update(base_headers)
            thread_local.session = sess
        return sess

    api_session = get_session()
    timeout = 15.0

    # 1. Fetch repository metadata (default branch)
    repo_api_url = f"{GITHUB_API_BASE}/repos/{quote(owner)}/{quote(repo)}"
    try:
        meta_resp = api_session.get(repo_api_url, timeout=timeout)
    except requests.RequestException as exc:
        raise GitHubFetcherError(f"Network error contacting GitHub API: {exc}") from exc
    _raise_for_status(meta_resp, owner, repo)
    default_branch = meta_resp.json().get("default_branch") or "main"

    # 2. Fetch recursive git tree
    tree_api_url = (
        f"{GITHUB_API_BASE}/repos/{quote(owner)}/{quote(repo)}"
        f"/git/trees/{quote(default_branch, safe='')}?recursive=1"
    )
    try:
        tree_resp = api_session.get(tree_api_url, timeout=timeout)
    except requests.RequestException as exc:
        raise GitHubFetcherError(f"Network error fetching repository tree: {exc}") from exc
    _raise_for_status(tree_resp, owner, repo)
    tree_json = tree_resp.json()
    tree_truncated = bool(tree_json.get("truncated", False))

    eligible_paths = [
        item["path"]
        for item in tree_json.get("tree", [])
        if item.get("type") == "blob" and "path" in item and _is_eligible_python_file(item["path"])
    ]

    if not eligible_paths:
        raise NoPythonFilesError(
            f"No eligible Python files found in '{owner}/{repo}' (excluding tests/docs/vendor dirs)."
        )

    total_py_files = len(eligible_paths)
    prioritized = _prioritize_paths(eligible_paths)
    capped = len(prioritized) > max_files
    selected_paths = prioritized[:max_files]
    truncated = tree_truncated or capped

    # 3. Concurrently fetch raw file contents
    def fetch_one(path: str) -> tuple[str, str | None]:
        sess = get_session()
        encoded_path = "/".join(quote(part, safe="") for part in path.split("/"))
        raw_url = (
            f"{GITHUB_RAW_BASE}/{quote(owner)}/{quote(repo)}/"
            f"{quote(default_branch, safe='')}/{encoded_path}"
        )
        try:
            resp = sess.get(raw_url, timeout=timeout)
            if resp.ok:
                return path, resp.content.decode("utf-8", errors="replace")
        except requests.RequestException:
            pass

        # Fallback to GitHub Contents API (needed for private repos or special branch names)
        contents_url = (
            f"{GITHUB_API_BASE}/repos/{quote(owner)}/{quote(repo)}/contents/{encoded_path}"
            f"?ref={quote(default_branch, safe='')}"
        )
        try:
            resp = sess.get(
                contents_url,
                headers={"Accept": "application/vnd.github.raw+json"},
                timeout=timeout,
            )
            if resp.ok:
                return path, resp.content.decode("utf-8", errors="replace")
        except requests.RequestException:
            pass
        return path, None

    files: dict[str, str] = {}
    workers = max(1, min(8, len(selected_paths)))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(fetch_one, path) for path in selected_paths]
        for future in as_completed(futures):
            path, content = future.result()
            if content is not None:
                files[path] = content

    if not files:
        raise GitHubFetcherError(
            f"Found {total_py_files} Python file(s) in '{owner}/{repo}', but could not download their contents."
        )

    ordered_files = {p: files[p] for p in selected_paths if p in files}
    return {
        "repo_name": f"{owner}/{repo}",
        "default_branch": default_branch,
        "files": ordered_files,
        "total_py_files": total_py_files,
        "truncated": truncated,
    }
