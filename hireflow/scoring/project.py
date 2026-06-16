"""
PROJECT / PORTFOLIO SCORER — does this person have REAL proof of skills?

Anyone can write "Expert in PyTorch" on a resume.
This scorer looks for EVIDENCE:
  - GitHub links (show me your code!)
  - AI framework names (tensorflow, langchain...)
  - Words like "hackathon", "kaggle", "research paper"
  - Live demo links (streamlit.app, huggingface.co...)
  - Real GitHub stars/forks (if we fetched them from GitHub API)

Like a detective looking for proof, not just claims.
"""

from __future__ import annotations

import re
from typing import Any

# AI/ML tools we look for in the resume text
AI_FRAMEWORKS = [
    "tensorflow", "pytorch", "keras", "scikit-learn", "xgboost", "lightgbm",
    "langchain", "llamaindex", "transformers", "diffusers",
]

# Words that suggest the person actually DID projects (not just studied)
PROJECT_INDICATORS = [
    "project", "capstone", "hackathon", "competition", "kaggle",
    "research", "paper", "open-source", "contributed",
]

# Website domains that usually mean "I deployed a live demo!"
DEMO_DOMAINS = [
    "vercel.app", "netlify.app", "herokuapp.com", "render.com",
    "streamlit.app", "huggingface.co", "gradio.live",
]


def compute_project_score(
    resume_text: str,
    live_metrics: dict[str, dict[str, int]] | None = None,
    boost: float = 1.0,
) -> dict[str, Any]:
    """
    Score how strong the candidate's project portfolio is (0 to 100).

    live_metrics = optional real data from GitHub API, like:
      {"https://github.com/user/repo": {"stargazers_count": 50, "forks_count": 10}}
    """

    text = resume_text or ""

    # Find every URL (http:// or https://...) in the resume
    links = re.findall(r"https?://\S+", text)
    github_links = [url for url in links if "github.com" in url.lower()]

    # Count how many AI frameworks are mentioned
    framework_hits = sum(
        1 for fw in AI_FRAMEWORKS if re.search(rf"\b{fw}\b", text, flags=re.I)
    )

    # Count project-related words
    project_hits = sum(
        len(re.findall(rf"\b{re.escape(term)}\b", text, flags=re.I))
        for term in PROJECT_INDICATORS
    )

    # Did they mention stars/forks in the text itself?
    star_mentions = len(re.findall(r"\b(star|stars|fork|forks)\b", text, flags=re.I))

    # Add up REAL stars/forks from GitHub API (if we fetched them)
    live_stars = live_forks = 0
    for metrics in (live_metrics or {}).values():
        live_stars += int(metrics.get("stargazers_count", 0))
        live_forks += int(metrics.get("forks_count", 0))
    # Normalize: 50 stars + 20 forks = max score for this part
    live_component = min(1.0, live_stars / 50.0 + live_forks / 20.0)

    # Find live demo deployment links
    demo_links = [url for url in links if any(d in url.lower() for d in DEMO_DOMAINS)]

    # Mix ingredients (each part has a weight)
    combined = (
        min(1.0, len(github_links) / 2.0) * 0.25   # 25% — has GitHub links?
        + min(1.0, framework_hits / 5.0) * 0.30     # 30% — mentions AI tools?
        + min(1.0, project_hits / 6.0) * 0.20       # 20% — project words?
        + min(1.0, star_mentions / 3.0) * 0.05      #  5% — mentions stars?
        + live_component * 0.10                        # 10% — real GitHub stars
        + min(1.0, len(demo_links)) * 0.10           # 10% — live demo deployed?
    )
    score = int(round(100 * min(1.0, combined * boost)))

    return {
        "project_score": score,
        "project_reasons": [
            f"GitHub links: {len(github_links)}",
            f"AI frameworks mentioned: {framework_hits}",
            f"Project indicators: {project_hits}",
            f"Stars/Forks mentions: {star_mentions}",
            f"Live stars: {live_stars}, live forks: {live_forks}",
            f"Live demos: {len(demo_links)}",
        ],
        "github_links": github_links,
    }
