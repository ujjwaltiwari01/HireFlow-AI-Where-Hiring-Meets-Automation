"""
TALK TO CHATGPT — this file actually calls the OpenAI API.

prompts.py = WHAT to say to ChatGPT (the recipe)
client.py  = HOW to say it (the phone call)

Flow for every AI call:
  1. Build a message (system prompt + user content)
  2. Send to OpenAI API
  3. Get text back
  4. Parse it as JSON
  5. Return a Python dictionary we can use
"""

from __future__ import annotations

import json
import re
from typing import Any

from openai import OpenAI

from hireflow.llm.prompts import (
    ATS_SCORE_SYSTEM,
    EMAIL_REJECTED_SYSTEM,
    EMAIL_SELECTED_SYSTEM,
    PROJECT_SCORE_SYSTEM,
    RESUME_SCORE_SYSTEM,
)


def _parse_json_response(content: str, fallback: dict[str, Any]) -> dict[str, Any]:
    """
    ChatGPT is supposed to return JSON, but sometimes adds extra text.
    This function tries hard to extract the JSON part.

    Like finding the answer sheet inside a messy notebook page.
    """
    try:
        return json.loads(content)  # Try parsing the whole thing
    except Exception:
        match = re.search(r"\{[\s\S]*\}", content)  # Find anything between { and }
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                pass
    return fallback  # Give up — return empty/default data


def _chat_json(client: OpenAI, model: str, system: str, user: str, temperature: float = 0.0) -> dict[str, Any]:
    """
    Generic helper: send a chat message to OpenAI, get JSON back.

    - client:      OpenAI connection (needs API key)
    - model:       e.g. "gpt-4o-mini"
    - system:      Instructions for ChatGPT (from prompts.py)
    - user:        The actual data (job description + resume text)
    - temperature: 0.0 = very predictable/focused, 1.0 = more creative
    """
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},  # "You are a recruiting assistant..."
            {"role": "user", "content": user},      # "Here is the job description..."
        ],
        temperature=temperature,
        response_format={"type": "json_object"},  # Force ChatGPT to reply in JSON
    )
    return _parse_json_response(response.choices[0].message.content or "", {})


def score_resume_with_llm(
    client: OpenAI, model: str, job_description: str, resume_text: str
) -> dict[str, Any]:
    """
    Ask ChatGPT: "How well does this resume fit this job?"

    Also extracts: candidate name, email, phone, skills list, reasons.
    This is the MAIN AI scoring call in the pipeline.
    """
    data = _chat_json(
        client,
        model,
        RESUME_SCORE_SYSTEM,
        f"Job Description:\n{job_description}\n\nResume:\n{resume_text}\n\nRespond ONLY with JSON.",
        temperature=0.2,  # Slightly creative but mostly consistent
    )
    # Make sure all expected keys exist (fill defaults if ChatGPT forgot one)
    data.setdefault("final_score", data.get("llm_score", 0))
    data.setdefault("llm_score", data.get("final_score", 0))
    data.setdefault("skills", [])
    data.setdefault("reasons", [])
    data.setdefault("candidate", {"name": "", "email": "", "phone": ""})
    return data


def score_ats_with_llm(
    client: OpenAI, model: str, job_description: str, resume_text: str
) -> dict[str, Any]:
    """
    OPTIONAL: Use ChatGPT instead of rule-based ATS scoring.
    Costs money but might catch things keywords miss.
    """
    data = _chat_json(
        client,
        model,
        ATS_SCORE_SYSTEM,
        f"Job Description:\n{job_description}\n\nResume:\n{resume_text}\n\nRespond ONLY with JSON.",
    )
    try:
        score = int(max(0, min(100, int(data.get("ats_score", 0)))))  # Clamp 0-100
        return {"ats_score": score, "ats_reasons": data.get("ats_reasons", []) or []}
    except Exception:
        return {"ats_score": 0, "ats_reasons": ["Unable to parse LLM ATS score."]}


def score_project_with_llm(client: OpenAI, model: str, resume_text: str) -> dict[str, Any]:
    """
    OPTIONAL: Use ChatGPT to judge project portfolio quality.
    """
    data = _chat_json(
        client,
        model,
        PROJECT_SCORE_SYSTEM,
        f"Resume:\n{resume_text}\n\nRespond ONLY with JSON.",
    )
    try:
        score = int(max(0, min(100, int(data.get("project_score", 0)))))
        return {
            "project_score": score,
            "project_reasons": data.get("project_reasons", []) or [],
            "github_links": data.get("github_links", []) or [],
        }
    except Exception:
        return {
            "project_score": 0,
            "project_reasons": ["Unable to parse LLM project score."],
            "github_links": [],
        }


def generate_interview_email(
    client: OpenAI,
    model: str,
    status: str,
    candidate_name: str,
    candidate_email: str,
    job_description: str,
    resume_text: str,
    hr_context: dict[str, str],
) -> dict[str, str]:
    """
    Ask ChatGPT to write a personalized email.

    status = "selected" → congratulations + interview details
    status = "rejected" → polite thank-you + encouragement

    hr_context = dict with company name, interview date/time, location, etc.
    resume_text = used to personalize ("We noticed your PyTorch project...")
    """
    if not candidate_email:
        return {"subject": "", "html": "", "to": ""}

    system = EMAIL_SELECTED_SYSTEM if status == "selected" else EMAIL_REJECTED_SYSTEM

    if status == "selected":
        user = (
            f"Candidate: {candidate_name} <{candidate_email}>\n"
            f"Status: selected for interview\n"
            f"Company: {hr_context.get('company_name', '')}\n"
            f"Role: {hr_context.get('job_role', '')}\n"
            f"Round: {hr_context.get('hr_round', '')}\n"
            f"Date: {hr_context.get('hr_date', '')}\n"
            f"Time: {hr_context.get('hr_time', '')}\n"
            f"Mode: {hr_context.get('hr_mode', '')}\n"
            f"Location/Link: {hr_context.get('hr_location', '')}\n"
            f"Extra: {hr_context.get('hr_extra', '')}\n"
            "Compose an inviting email. Congratulate the candidate, mention company and role, "
            "then list interview details.\n"
            f"Job Description (summarize relevant parts):\n{(job_description or '')[:2000]}\n"
            f"Resume (personalize with 1-2 skills/projects):\n{(resume_text or '')[:2000]}"
        )
    else:
        user = (
            f"Candidate: {candidate_name} <{candidate_email}>\n"
            f"Status: not selected. Company: {hr_context.get('company_name', '')}, "
            f"Role: {hr_context.get('job_role', '')}\n"
            "Compose a warm appreciation note within 150 words. Mention 1-2 strengths from resume.\n"
            f"{(resume_text or '')[:1500]}"
        )

    data = _chat_json(client, model, system, user, temperature=0.2)
    return {
        "subject": data.get("subject", ""),
        "html": data.get("html", ""),
        "to": candidate_email,
    }
