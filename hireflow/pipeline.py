"""
THE BRAIN of the whole project — the scoring pipeline.

Imagine a factory assembly line for ONE resume:

  Resume text goes in
       ↓
  Step 1: Find emails
  Step 2: Ask ChatGPT to score + extract name
  Step 3: Score keywords (ATS)
  Step 4: Score projects (GitHub, demos)
  Step 5: Optionally ask ChatGPT again for ATS/Project
  Step 6: Average the 3 scores
       ↓
  ScoreBreakdown report card comes out

This file does NOT draw the website. It only THINKS.
The UI file (hireflow/ui/app.py) calls us.
"""

from __future__ import annotations

import re

from openai import OpenAI

from hireflow.email_extractor import extract_emails, select_best_email
from hireflow.integrations.github import fetch_repo_metrics
from hireflow.llm.client import score_ats_with_llm, score_project_with_llm, score_resume_with_llm
from hireflow.models import CandidateInfo, ProcessingOptions, ScoreBreakdown
from hireflow.scoring.ats import compute_ats_score
from hireflow.scoring.project import compute_project_score


def score_single_resume(
    client: OpenAI,
    model: str,
    job_description: str,
    resume_text: str,
    file_name: str,
    options: ProcessingOptions,
) -> ScoreBreakdown:
    """
    Score ONE resume completely. Returns a filled ScoreBreakdown report card.

    Arguments explained:
    - client:     Our connection to OpenAI (needs API key)
    - model:      Which ChatGPT model, e.g. "gpt-4o-mini"
    - job_description: The job posting text the HR person pasted
    - resume_text: Plain text extracted from the PDF/Word file
    - file_name:  Original filename, e.g. "alice_resume.pdf"
    - options:    User's checkbox settings (use LLM? use GitHub?)
    """

    # --- STEP 1: Find emails with regex (free, no AI needed) ---
    emails_found = extract_emails(resume_text)

    # --- STEP 2: Ask ChatGPT to score the resume and extract name/phone ---
    llm_result = score_resume_with_llm(client, model, job_description, resume_text)
    cand = llm_result.get("candidate") or {}
    candidate = CandidateInfo(
        name=cand.get("name", ""),
        email=cand.get("email", ""),
        phone=cand.get("phone", ""),
    )

    # Trust our regex email MORE than ChatGPT's email (PDF fixes)
    best_email = select_best_email(emails_found)
    if best_email:
        candidate.email = best_email

    # --- STEP 3: Rule-based ATS score (keyword matching, FREE) ---
    ats = compute_ats_score(job_description, resume_text, weights=options.keyword_weights)
    live_metrics: dict[str, dict[str, int]] = {}

    # --- STEP 4 (optional): Fetch REAL GitHub stars/forks from the internet ---
    if options.use_github_live:
        links = re.findall(r"https?://\S+", resume_text)  # Find all URLs in resume
        gh_links = [url for url in links if "github.com" in url.lower()]
        if gh_links:
            live_metrics = fetch_repo_metrics(gh_links, token=options.github_token or None)

    # --- STEP 5: Rule-based project/portfolio score ---
    project = compute_project_score(resume_text, live_metrics=live_metrics)

    # --- STEP 6 (optional): Let ChatGPT OVERRIDE the ATS score ---
    if options.use_llm_ats:
        llm_ats = score_ats_with_llm(client, model, job_description, resume_text)
        if llm_ats.get("ats_score", 0) > 0:
            ats = llm_ats  # Replace rule-based score with AI score

    # --- STEP 7 (optional): Let ChatGPT OVERRIDE the project score ---
    if options.use_llm_project:
        llm_project = score_project_with_llm(client, model, resume_text)
        if llm_project.get("project_score", 0) > 0:
            # Merge GitHub links found by rules AND by AI
            merged_links = list({*project.get("github_links", []), *llm_project.get("github_links", [])})
            project = {**project, **llm_project, "github_links": merged_links}

    # --- STEP 8: Calculate final score = average of all three ---
    llm_score = int(llm_result.get("llm_score", 0))
    ats_score = int(ats.get("ats_score", 0))
    project_score = int(project.get("project_score", 0))
    final_score = round((llm_score + ats_score + project_score) / 3, 2)

    # --- STEP 9: Pack everything into one report card object ---
    return ScoreBreakdown(
        file_name=file_name,
        candidate=candidate,
        llm_score=llm_score,
        ats_score=ats_score,
        project_score=project_score,
        final_score=final_score,
        skills=llm_result.get("skills", []) or [],
        llm_reasons=llm_result.get("reasons", []) or [],
        ats_reasons=ats.get("ats_reasons", []) or [],
        project_reasons=project.get("project_reasons", []) or [],
        github_links=project.get("github_links", []) or [],
        emails_found=emails_found,
        github_live=live_metrics,
        resume_text=resume_text,
    )


def score_single_resume_safe(
    client: OpenAI,
    model: str,
    job_description: str,
    resume_text: str,
    file_name: str,
    options: ProcessingOptions,
) -> ScoreBreakdown:
    """
    Same as score_single_resume, but wrapped in a safety net (try/except).

    If ONE resume breaks (bad PDF, API timeout), we don't crash the whole batch.
    We return a ScoreBreakdown with an error message instead.

    Like: if one egg is rotten, throw away that egg — don't throw away the whole carton.
    """
    try:
        if not resume_text.strip():
            raise ValueError("Empty text extracted from file")
        return score_single_resume(client, model, job_description, resume_text, file_name, options)
    except Exception as exc:
        return ScoreBreakdown(
            file_name=file_name,
            candidate=CandidateInfo(),
            error=str(exc),
            llm_reasons=[f"Error: {exc}"],
        )
