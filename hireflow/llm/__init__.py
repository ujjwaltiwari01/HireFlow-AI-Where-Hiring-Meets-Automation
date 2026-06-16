# This folder is the AI layer:
#   prompts.py = what we tell ChatGPT
#   client.py  = how we call ChatGPT

from hireflow.llm.client import (
    generate_interview_email,
    score_ats_with_llm,
    score_project_with_llm,
    score_resume_with_llm,
)

__all__ = [
    "score_resume_with_llm",
    "score_ats_with_llm",
    "score_project_with_llm",
    "generate_interview_email",
]
