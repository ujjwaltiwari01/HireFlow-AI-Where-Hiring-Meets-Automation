"""
GITHUB HELPER — fetch REAL star and fork counts from the internet.

When a resume says "github.com/john/cool-project",
we can call GitHub's API to ask: "How many stars does this repo have?"

This proves the project is real and popular — not just words on paper.

requests = Python library for making HTTP calls (talking to websites/APIs)
"""

from __future__ import annotations

import re

import requests


def fetch_repo_metrics(
    links: list[str],
    token: str | None = None,
) -> dict[str, dict[str, int]]:
    """
    For each GitHub URL, fetch star count and fork count.

    Input:  ["https://github.com/user/repo1", "https://github.com/user/repo2"]
    Output: {
              "https://github.com/user/repo1": {"stargazers_count": 50, "forks_count": 10},
              ...
            }

    token = optional GitHub password — lets you make more API calls per hour
    If a repo fails (private, deleted, network error), we silently skip it.
    """
    metrics: dict[str, dict[str, int]] = {}
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"  # Log in to GitHub

    for url in links:
        # Extract owner and repo name from URL
        # "github.com/john/my-app" → owner="john", repo="my-app"
        match = re.search(r"github\.com/([^/]+)/([^/#?]+)", url, flags=re.I)
        if not match:
            continue
        owner, repo = match.group(1), match.group(2).rstrip(".git")
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        try:
            response = requests.get(api_url, headers=headers, timeout=10)  # Wait max 10 seconds
            if response.status_code == 200:  # 200 = success
                data = response.json()
                metrics[url] = {
                    "stargazers_count": int(data.get("stargazers_count", 0)),
                    "forks_count": int(data.get("forks_count", 0)),
                }
        except Exception:
            continue  # Skip this repo, try the next one
    return metrics
