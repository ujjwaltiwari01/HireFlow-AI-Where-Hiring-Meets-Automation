"""
ATS SCORER — keyword matching WITHOUT using AI (free and fast).

ATS = Applicant Tracking System.
Real companies use software that searches resumes for keywords like "Python", "SQL".

Our scorer mimics that:
  Job Description says "Python, SQL, Docker"
  Resume says "Python, SQL, React"
  → Good overlap! High score.

We DON'T call ChatGPT here. Just math and word counting.
Like playing "find the matching words" between two lists.
"""

from __future__ import annotations

import re
from typing import Any

# Words we IGNORE (they appear in every document, not useful for matching)
STOP_WORDS = {
    "the", "and", "a", "an", "to", "for", "of", "in", "on", "with", "by", "as", "at",
    "is", "are", "be", "this", "that", "those", "these", "it", "we", "you", "our",
    "your", "their", "they", "from", "or", "not", "will", "can", "should", "must",
    "have", "has", "had", "over", "across", "using", "use", "used",
}

# Important tech words we specifically look for in resumes
TECH_SKILLS = [
    "python", "java", "c++", "javascript", "typescript", "sql", "pandas", "numpy",
    "scikit-learn", "tensorflow", "pytorch", "langchain", "huggingface", "aws",
    "azure", "gcp", "docker", "kubernetes", "nlp", "llm", "ml", "deep", "cv",
    "opencv", "spark", "airflow",
]

# Strong action words on good resumes ("I BUILT this", "I DEPLOYED that")
ACTION_VERBS = [
    "built", "designed", "led", "delivered", "optimized", "deployed", "created",
    "implemented", "scaled", "automated", "integrated",
]

# Standard sections a good resume should have
RESUME_SECTIONS = ["education", "experience", "projects", "skills"]


def tokenize(text: str) -> list[str]:
    """
    Break text into individual words (tokens).

    "I know Python well" → ["know", "python", "well"]
    (We skip "I" because it's too short, and skip stop words)
    """
    raw = re.findall(r"[a-zA-Z0-9+#\.\-]+", (text or "").lower())
    return [t for t in raw if len(t) > 2 and t not in STOP_WORDS]


def _bigrams(tokens: list[str]) -> list[str]:
    """
    Make pairs of consecutive words (2-grams / bigrams).

    ["machine", "learning", "python"] → ["machine learning", "learning python"]

    Why? Matching "machine learning" as a PHRASE is smarter than matching
    "machine" and "learning" separately.
    """
    return [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]


def compute_ats_score(
    job_description: str,
    resume_text: str,
    weights: dict[str, float] | None = None,
    boost: float = 1.0,
) -> dict[str, Any]:
    """
    Calculate ATS score from 0 to 100.

    Six ingredients mixed together (like a recipe):
      40% — Do resume words match job description words?
      15% — Do resume PHRASES match job description phrases?
      25% — How many tech skills appear?
      10% — How many action verbs ("built", "deployed")?
       5% — Does seniority level match? (both say "senior" or both don't)
       5% — Does resume have standard sections (education, projects, etc.)?

    weights = optional custom importance, e.g. {"python": 3} means python counts 3x
    """

    weights = weights or {}
    jd_tokens = set(tokenize(job_description))      # Words in job description
    resume_tokens = set(tokenize(resume_text))      # Words in resume

    # --- Ingredient 1: Weighted keyword overlap ---
    total_weight = hit_weight = 0.0
    for token in jd_tokens:
        w = max(0.0, float(weights.get(token, 1.0)))  # Default weight = 1.0
        total_weight += w
        if token in resume_tokens:
            hit_weight += w  # This word from JD also appears in resume!
    overlap = hit_weight / total_weight if total_weight else 0.0  # 0.0 to 1.0

    # --- Ingredient 2: Phrase (bigram) overlap ---
    jd_bigrams = set(_bigrams(tokenize(job_description)))
    resume_bigrams = set(_bigrams(tokenize(resume_text)))
    phrase_overlap = len(jd_bigrams & resume_bigrams) / max(1, len(jd_bigrams)) if jd_bigrams else 0.0
    # & means "words in BOTH sets" (intersection)

    # --- Ingredient 3: Tech skill hits ---
    skill_hits = sum(1 for skill in TECH_SKILLS if skill in resume_tokens)
    skill_score = min(1.0, skill_hits / 8.0)  # Cap at 1.0 (100%)

    # --- Ingredient 4: Action verb count ---
    verb_hits = sum(
        len(re.findall(rf"\b{re.escape(verb)}\b", resume_text, flags=re.I))
        for verb in ACTION_VERBS
    )
    verb_score = min(1.0, verb_hits / 8.0)

    # --- Ingredient 5: Seniority alignment ---
    jd_senior = bool(re.search(r"\b(senior|lead|staff|principal|manager)\b", job_description, re.I))
    resume_senior = bool(re.search(r"\b(senior|lead|staff|principal|manager)\b", resume_text, re.I))
    senior_score = 1.0 if jd_senior == resume_senior else 0.6  # Partial credit if mismatch

    # --- Ingredient 6: Resume section completeness ---
    section_hits = sum(
        1 for section in RESUME_SECTIONS
        if re.search(rf"\b{section}\b", resume_text, flags=re.I)
    )
    section_score = section_hits / len(RESUME_SECTIONS)

    # --- Mix all ingredients with their recipe percentages ---
    combined = (
        0.40 * overlap
        + 0.15 * phrase_overlap
        + 0.25 * skill_score
        + 0.10 * verb_score
        + 0.05 * senior_score
        + 0.05 * section_score
    )
    score = int(round(100 * max(0.0, min(1.0, combined * boost))))  # Scale to 0-100

    return {
        "ats_score": score,
        "ats_reasons": [
            f"Weighted JD overlap: {int(100 * overlap)}% ({hit_weight:.1f}/{total_weight:.1f})",
            f"Phrase overlap (bigrams): {int(100 * phrase_overlap)}%",
            f"Skill matches: {skill_hits}",
            f"Action verbs: {verb_hits}",
            f"Seniority aligned: {'yes' if senior_score == 1.0 else 'partial'}",
            f"Sections present: {section_hits}/{len(RESUME_SECTIONS)}",
        ],
    }
