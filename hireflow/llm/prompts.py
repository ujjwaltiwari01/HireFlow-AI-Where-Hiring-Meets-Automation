"""
PROMPT RECIPES — the exact instructions we give to ChatGPT.

A "prompt" = what you type to ChatGPT to tell it what to do.

We keep ALL prompts in this one file so:
  1. You can read them easily before an interview
  2. Changing a prompt doesn't require touching the API code

Every prompt says "Return ONLY strict JSON" — we need structured data back,
not a friendly paragraph. JSON = a format computers can read, like:
  {"score": 85, "reasons": ["Good Python skills"]}
"""

# --- Prompt 1: Main resume scoring ---
# ChatGPT reads job description + resume, returns score + skills + candidate info
RESUME_SCORE_SYSTEM = """\
You are a recruiting assistant. Analyze the resume against the job description.
Return ONLY strict JSON with this schema:
{
  "final_score": integer (0-100),
  "llm_score": integer (0-100),
  "skills": string[],
  "reasons": string[],
  "candidate": { "name": string, "email": string, "phone": string }
}
Do not include any extra keys or prose.
Rules: email must match [a-z0-9._%+-]+@[a-z0-9-]+(\\.[a-z0-9-]+)+ (lowercase preferred).
Phone should be digits/spaces/+ only. If unknown, use empty string.
Scores must be integers (0-100)."""

# --- Prompt 2: Optional AI-based ATS scoring (replaces rule-based ATS) ---
ATS_SCORE_SYSTEM = """\
You are an ATS scoring engine. Return ONLY strict JSON:
{
  "ats_score": integer (0-100),
  "ats_reasons": string[]
}
Judge alignment of resume to JD based on required skills, responsibilities, seniority, and relevant experience."""

# --- Prompt 3: Optional AI-based project scoring ---
PROJECT_SCORE_SYSTEM = """\
You evaluate project portfolio strength. Return ONLY strict JSON:
{
  "project_score": integer (0-100),
  "project_reasons": string[],
  "github_links": string[]
}
Score for real projects, originality, initiative, visible repos, frameworks used, and production demos."""

# --- Prompt 4: Write interview invitation email for SELECTED candidates ---
EMAIL_SELECTED_SYSTEM = """\
You write concise, professional recruitment emails. Return ONLY strict JSON:
{
  "subject": string,
  "html": string
}
Constraints: <= 200 words, friendly and professional, short paragraphs and bullets where helpful, no placeholders left blank."""

# Rejection emails use the same writing style rules
EMAIL_REJECTED_SYSTEM = EMAIL_SELECTED_SYSTEM
