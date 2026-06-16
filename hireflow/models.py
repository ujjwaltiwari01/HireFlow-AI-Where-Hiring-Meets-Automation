"""
DATA SHAPES — what does our information LOOK like?

When you score a resume, you get lots of pieces:
name, email, scores, reasons, GitHub links...

Instead of throwing random dictionaries everywhere, we use @dataclass.
A dataclass = a simple box with labeled slots for data.

Like a report card with fixed fields: Name, Math grade, English grade, Comments.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CandidateInfo:
    """
    One person's contact details.

    Like a mini business card inside the bigger report.
    """
    name: str = ""   # Default "" means "empty string if we don't know yet"
    email: str = ""
    phone: str = ""


@dataclass
class ScoreBreakdown:
    """
    THE FULL REPORT CARD for one resume after we finish scoring.

    This is the most important data object in the whole project.
    Pipeline creates it → UI shows it → CSV export uses it.
    """

    file_name: str  # Which file this came from, e.g. "john_resume.pdf"
    candidate: CandidateInfo  # Name, email, phone

    # Three different scores (each 0 to 100)
    llm_score: int = 0       # AI (ChatGPT) thinks how good the fit is
    ats_score: int = 0       # Keyword matching score (like Ctrl+F on steroids)
    project_score: int = 0   # How strong their projects/portfolio look

    final_score: float = 0.0  # Average of the three scores above

    # Lists of text explaining WHY we gave those scores
    skills: list[str] = field(default_factory=list)
    llm_reasons: list[str] = field(default_factory=list)
    ats_reasons: list[str] = field(default_factory=list)
    project_reasons: list[str] = field(default_factory=list)

    github_links: list[str] = field(default_factory=list)
    emails_found: list[str] = field(default_factory=list)

    # Live GitHub stats: { "https://github.com/...": {"stargazers_count": 10, ...} }
    github_live: dict[str, dict[str, int]] = field(default_factory=dict)

    resume_text: str = ""  # The plain text we extracted — used for personalized emails
    error: str | None = None  # If something broke, we store the error message here

    def to_display_row(self) -> dict[str, Any]:
        """
        Turn this object into ONE ROW for a table (like Excel).

        The website shows a table. Tables need flat dictionaries, not nested objects.
        So we flatten: lists become "item1 | item2 | item3" strings.
        """
        return {
            "name": self.candidate.name,
            "email": self.candidate.email,
            "phone": self.candidate.phone,
            "llm_score": self.llm_score,
            "ats_score": self.ats_score,
            "project_score": self.project_score,
            "final_score": self.final_score,
            "emails_found": " | ".join(self.emails_found),
            "skills": ", ".join(self.skills),
            "reasons": " | ".join(self.llm_reasons),
            "ats_reasons": " | ".join(self.ats_reasons),
            "project_reasons": " | ".join(self.project_reasons),
            "github_links": " | ".join(self.github_links),
            "github_live_stars": sum(
                self.github_live.get(url, {}).get("stargazers_count", 0)
                for url in self.github_links
            ),
            "github_live_forks": sum(
                self.github_live.get(url, {}).get("forks_count", 0)
                for url in self.github_links
            ),
            "resume_text": self.resume_text,
        }


@dataclass
class ProcessingOptions:
    """
    All the CHECKBOXES and settings the user picked on the website.

    Instead of passing 5 separate True/False flags everywhere,
    we bundle them in one "options bag".
    """

    use_llm_ats: bool = True       # Use ChatGPT for ATS score? (costs money)
    use_llm_project: bool = True   # Use ChatGPT for project score?
    use_github_live: bool = False  # Call GitHub API for real star counts?
    github_token: str = ""         # Optional GitHub password for more API calls
    keyword_weights: dict[str, float] = field(default_factory=dict)
    # keyword_weights example: {"python": 3, "react": 1}
    # Means "python" matches count 3x more than normal words
