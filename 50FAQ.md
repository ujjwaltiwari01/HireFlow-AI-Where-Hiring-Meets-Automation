# HireFlow AI — 50 Interview Questions & Answers

> **How to use this file:** Read one section per day. Practice answers out loud.  
> **Project:** Day 3 / 30 — Autonomous Resume Evaluator & Interview Automation Agent  
> **Stack:** Python · Streamlit · OpenAI · Brevo · GitHub API

---

## Table of Contents

| # | Section | Questions |
|---|---------|-----------|
| 1 | [Project Overview](#section-1-project-overview) | Q1 – Q5 |
| 2 | [Architecture & Design](#section-2-architecture--design) | Q6 – Q12 |
| 3 | [Python & Code Structure](#section-3-python--code-structure) | Q13 – Q18 |
| 4 | [Resume Parsing & Email](#section-4-resume-parsing--email) | Q19 – Q23 |
| 5 | [ATS Scoring (Rule-Based)](#section-5-ats-scoring-rule-based) | Q24 – Q28 |
| 6 | [LLM / AI Layer](#section-6-llm--ai-layer) | Q29 – Q34 |
| 7 | [Project & GitHub Scoring](#section-7-project--github-scoring) | Q35 – Q38 |
| 8 | [Pipeline & Data Flow](#section-8-pipeline--data-flow) | Q39 – Q42 |
| 9 | [UI, Streamlit & UX](#section-9-ui-streamlit--ux) | Q43 – Q46 |
| 10 | [Production, Trade-offs & Improvements](#section-10-production-trade-offs--improvements) | Q47 – Q50 |

---

# Section 1: Project Overview

---

## Q1. What is HireFlow AI? Explain it in 30 seconds.

**Answer:**

HireFlow AI is an HR automation tool that helps recruiters screen many resumes quickly.

```
HR pastes Job Description
        ↓
Uploads 10–100 resumes (PDF / Word / Text)
        ↓
System scores each candidate (0–100)
        ↓
HR sets a cutoff → Selected vs Rejected
        ↓
System writes & sends personalized emails automatically
```

**One line for interview:**  
*"It takes resumes from upload to ranked shortlist to interview email — in one flow."*

---

## Q2. What problem does your project solve?

**Answer:**

| Problem (Real World) | How HireFlow Solves It |
|----------------------|------------------------|
| Reading 100 resumes takes hours | Bulk upload + auto scoring |
| Humans miss keyword matches | ATS scorer checks JD vs resume |
| Keyword match ≠ good fit | LLM understands context |
| Resume claims skills with no proof | Project scorer checks GitHub & demos |
| Writing individual emails is slow | GPT drafts + Brevo sends |

**Analogy:**  
Manual hiring = teacher grading 100 essays by hand.  
HireFlow = grading assistant + mail merge + send button.

---

## Q3. Who is the user and what do they do step by step?

**Answer:**

**User:** HR manager or recruiter (non-technical).

```
Step 1: Open website (streamlit run app.py)
Step 2: Paste job description
Step 3: Upload resumes
Step 4: Click "Process Resumes"
Step 5: See ranked table with scores
Step 6: Set cutoff (e.g. 60) → see Selected / Rejected
Step 7: Fill interview details in sidebar
Step 8: Generate email previews
Step 9: Send emails via Brevo
Step 10: Download CSV for records
```

---

## Q4. What is your tech stack?

**Answer:**

```
┌─────────────┬──────────────────────────────────────────┐
│ Layer       │ Technology                               │
├─────────────┼──────────────────────────────────────────┤
│ Frontend    │ Streamlit (Python web UI)                │
│ AI / LLM    │ OpenAI GPT-4o-mini (via openai SDK)    │
│ Scoring     │ Python regex + tokenization (no ML train)│
│ Email       │ Brevo API (transactional email)          │
│ GitHub      │ GitHub REST API (optional live metrics)  │
│ Data        │ pandas (tables), dataclasses (models)    │
│ Config      │ python-dotenv, Streamlit secrets         │
│ File parse  │ PyMuPDF, PyPDF2, docx2txt, chardet       │
└─────────────┴──────────────────────────────────────────┘
```

---

## Q5. Why is this project good for an AI Engineer role?

**Answer:**

It shows **real AI engineering**, not just "I called ChatGPT once":

```
✓ Hybrid system design     (rules + LLM + external APIs)
✓ Prompt engineering       (structured JSON outputs)
✓ Pipeline orchestration   (multi-step agent-like flow)
✓ Error handling           (one bad resume doesn't crash batch)
✓ Integration work         (OpenAI, GitHub, Brevo)
✓ Explainability           (every score has reasons[])
✓ End-to-end product       (not just a notebook experiment)
```

---

# Section 2: Architecture & Design

---

## Q6. Explain your high-level architecture.

**Answer:**

Four layers — like a restaurant:

```
┌────────────────────────────────────────┐
│  UI Layer (hireflow/ui/)               │  ← Customer / front counter
│  Collects input, shows results         │
└──────────────────┬─────────────────────┘
                   ↓
┌────────────────────────────────────────┐
│  Pipeline (hireflow/pipeline.py)       │  ← Head chef / conductor
│  Runs all steps in correct order       │
└──────────────────┬─────────────────────┘
                   ↓
┌────────────────────────────────────────┐
│  Workers                               │  ← Kitchen stations
│  parser · scoring · llm · integrations   │
└──────────────────┬─────────────────────┘
                   ↓
┌────────────────────────────────────────┐
│  Models (hireflow/models.py)           │  ← Report card format
│  ScoreBreakdown, CandidateInfo         │
└────────────────────────────────────────┘
```

**Key idea:** UI is thin. Brain is `pipeline.py`. Workers do one job each.

---

## Q7. Why did you split code into many files instead of one big app.py?

**Answer:**

| One big file | Modular package (our approach) |
|--------------|-------------------------------|
| Hard to read | Each file = one responsibility |
| Hard to test | Test ATS without running UI |
| Hard to explain in interview | "Open pipeline.py — that's the brain" |
| Team can't work in parallel | UI dev vs scoring dev can separate |

**Interview line:**  
*"Separation of concerns — UI, orchestration, scoring, and integrations are independent modules."*

---

## Q8. What is the entry point of the application?

**Answer:**

```
Terminal:  streamlit run app.py
                ↓
app.py  →  from hireflow.ui.app import main
                ↓
main() in hireflow/ui/app.py  →  builds webpage
```

`app.py` is only the **door**. Real logic lives in `hireflow/` package.

---

## Q9. What design pattern did you use?

**Answer:**

Main patterns:

```
1. PIPELINE PATTERN
   Input → Step1 → Step2 → Step3 → Output
   (pipeline.py orchestrates)

2. STRATEGY PATTERN (scoring)
   Same slot, different strategies:
   - Rule-based ATS  OR  LLM ATS
   - Rule-based Project OR LLM Project

3. DATACLASS / DTO PATTERN
   ScoreBreakdown = fixed shape for data transfer

4. FACADE PATTERN
   pipeline.py hides complexity from UI
   UI only calls score_single_resume_safe()
```

---

## Q10. Why hybrid scoring instead of LLM-only?

**Answer:**

```
                    LLM-ONLY              HYBRID (ours)
                    ────────              ─────────────
Cost                $$$ per resume        Rules = free
Speed               Slow (API calls)      Rules = instant
Explainability      Black box             ATS shows exact keyword hits
Reliability         Can hallucinate       Rules are deterministic
Quality             Very smart            LLM adds nuance on top
```

**Formula:**
```
final_score = average(llm_score, ats_score, project_score)
```

Best of both worlds: fast + cheap + smart + explainable.

---

## Q11. How is your folder structure organized?

**Answer:**

```
hireflow/
├── config.py           → secrets & OpenAI client
├── models.py           → data shapes (report cards)
├── resume_parser.py    → PDF/DOCX/TXT → text
├── email_extractor.py  → find emails in messy text
├── pipeline.py         → BRAIN (orchestrator)
├── scoring/
│   ├── ats.py          → keyword ATS score
│   └── project.py      → portfolio score
├── llm/
│   ├── prompts.py      → what we tell GPT
│   └── client.py       → API calls to OpenAI
├── integrations/
│   ├── github.py       → live repo stats
│   └── brevo.py        → send emails
└── ui/
    ├── app.py          → main page
    ├── sidebar.py      → settings panel
    ├── results.py      → table + emails
    └── state.py        → memory between clicks
```

---

## Q12. If you had to rebuild, what would you keep the same?

**Answer:**

```
KEEP:
  ✓ pipeline.py as single orchestrator
  ✓ prompts.py separate from client.py
  ✓ ScoreBreakdown dataclass
  ✓ Hybrid scoring approach
  ✓ score_single_resume_safe() error wrapper

CHANGE (future):
  → Add async for parallel resume processing
  → Add proper database instead of session_state
  → Add unit tests for ATS scorer
  → Add caching for duplicate resumes
```

---

# Section 3: Python & Code Structure

---

## Q13. What is a Python package and how does `hireflow` work?

**Answer:**

```
hireflow/               ← folder
├── __init__.py         ← makes it a "package" (importable)
├── pipeline.py         ← module (one .py file)
└── scoring/
    └── ats.py          ← sub-package module
```

**Import example:**
```python
from hireflow.pipeline import score_single_resume_safe
```

Python looks for folder `hireflow` with `__init__.py`, then loads `pipeline.py`.

**Analogy:** Package = labeled toolbox. Module = one tool inside.

---

## Q14. What is a `@dataclass` and why did you use it?

**Answer:**

`@dataclass` = auto-generates a class that holds data.

```python
@dataclass
class CandidateInfo:
    name: str = ""
    email: str = ""
    phone: str = ""
```

**Without dataclass:** write `__init__`, `__repr__` manually.  
**With dataclass:** Python does it for you.

**Why we use it:**
```
ScoreBreakdown has 15+ fields
→ dataclass keeps it readable
→ IDE autocomplete works
→ Type hints document the shape
→ to_display_row() method converts to table row
```

---

## Q15. What is `from __future__ import annotations`?

**Answer:**

It lets you use modern type hints without quotes:

```python
def foo() -> dict[str, Any]:   # works cleanly
```

**Simple explanation:** Makes type annotations friendlier. Optional but good practice in Python 3.10+.

---

## Q16. What does `import` do in your project?

**Answer:**

```
import = borrow code from another file or library

Examples in our project:
  import streamlit as st     → build website
  from openai import OpenAI  → talk to ChatGPT
  from hireflow.models import ScoreBreakdown  → our own code
```

**Flow when app starts:**
```
app.py imports ui/app.py
ui/app.py imports pipeline.py
pipeline.py imports scoring, llm, integrations
→ Python loads the whole chain
```

---

## Q17. What is `try/except` and where do you use it?

**Answer:**

```
try:
    do something risky
except Exception:
    handle failure gracefully
```

**Places we use it:**

| File | What we protect |
|------|-----------------|
| `pipeline.py` → `score_single_resume_safe` | One bad resume won't crash batch |
| `resume_parser.py` | PyMuPDF fails → fall back to PyPDF2 |
| `llm/client.py` → `_parse_json_response` | GPT returns bad JSON |
| `config.py` | Streamlit secrets may not exist |
| `github.py` | API timeout / private repo |

**Analogy:** Seatbelt — hope you don't need it, but you're glad it's there.

---

## Q18. What is `requirements.txt`?

**Answer:**

A shopping list of Python libraries:

```
streamlit   → website
openai      → ChatGPT API
pandas      → tables
PyPDF2      → read PDFs
requests    → HTTP calls (GitHub, Brevo)
...
```

Install all: `pip install -r requirements.txt`

---

# Section 4: Resume Parsing & Email

---

## Q19. How do you read a PDF resume?

**Answer:**

```
PDF file (bytes)
      ↓
Try PyMuPDF (fitz) first  ← better quality
      ↓ (if fails or empty)
Fall back to PyPDF2       ← backup reader
      ↓
Plain text string
```

**Code path:** `extract_text_from_upload()` → `read_pdf()`

**Why two libraries?**  
Some PDFs (especially from Overleaf/LaTeX) extract badly with PyPDF2. PyMuPDF handles them better.

---

## Q20. How do you handle DOCX and TXT files?

**Answer:**

```
File extension check:
  .pdf  → read_pdf()
  .docx → read_docx()  (uses docx2txt, needs temp file on disk)
  .txt  → read_txt()   (uses chardet to detect encoding)
```

**DOCX trick:** `docx2txt` needs a real file path, so we write bytes to a temp file, read it, then auto-delete.

**TXT trick:** Files can be UTF-8, Latin-1, etc. `chardet` guesses the encoding.

---

## Q21. Why do you need a separate email extractor?

**Answer:**

PDF extraction **breaks emails**:

```
Real email:     john@gmail.com
After PDF read: j ohn @ g mail . com   ← spaces everywhere!
```

ChatGPT might also miss or hallucinate emails.

**Our solution:**
```
resume text
    ↓
_normalize_for_email()   ← remove spaces around @ and .
    ↓
extract_emails()         ← regex pattern matching
    ↓
select_best_email()    ← pick best one (.edu preferred)
    ↓
OVERRIDE LLM email     ← trust regex more than AI
```

**Interview line:** *"Deterministic regex for known PDF artifacts; LLM for semantic tasks."*

---

## Q22. What is regex and how do you use it?

**Answer:**

**Regex** = pattern language for finding text.

```
EMAIL_PATTERN = r"[a-z0-9._%+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)+"
```

Matches things like: `john.doe@gmail.com`

**We use regex for:**
- Finding emails (`email_extractor.py`)
- Finding URLs (`pipeline.py`, `project.py`)
- Finding action verbs (`scoring/ats.py`)
- Parsing GitHub URLs (`integrations/github.py`)

**Analogy:** Regex = "Ctrl+F with superpowers."

---

## Q23. What happens if text extraction returns empty?

**Answer:**

```
extract_text_from_upload() → ""
        ↓
score_single_resume_safe() checks:
  if not resume_text.strip():
      raise ValueError("Empty text extracted from file")
        ↓
except block catches it
        ↓
Returns ScoreBreakdown with:
  error = "Empty text extracted from file"
  llm_reasons = ["Error: ..."]
  scores = 0
```

**Other resumes in the batch still process normally.**

---

# Section 5: ATS Scoring (Rule-Based)

---

## Q24. What is ATS scoring in your project?

**Answer:**

**ATS** = Applicant Tracking System. Companies use software that searches resumes for keywords from the job description.

Our `compute_ats_score()` mimics that **without AI**:

```
Job Description words:  {python, sql, docker, senior, ...}
Resume words:           {python, react, aws, ...}
                              ↓
                    How many match? → score 0-100
```

**File:** `hireflow/scoring/ats.py`

---

## Q25. Explain the ATS scoring formula.

**Answer:**

Six ingredients mixed with weights:

```
┌────────────────────┬────────┬─────────────────────────────┐
│ Ingredient         │ Weight │ What it measures            │
├────────────────────┼────────┼─────────────────────────────┤
│ Keyword overlap    │  40%   │ JD words found in resume    │
│ Phrase (bigram)    │  15%   │ "machine learning" as phrase│
│ Tech skills        │  25%   │ python, pytorch, docker...  │
│ Action verbs       │  10%   │ built, deployed, led...     │
│ Seniority match    │   5%   │ both say "senior" or not    │
│ Resume sections    │   5%   │ education, projects, skills │
└────────────────────┴────────┴─────────────────────────────┘
                          ↓
              combined score × 100 = ATS score (0-100)
```

---

## Q26. What are stop words and tokenization?

**Answer:**

**Tokenization** = break text into words:
```
"I know Python well" → ["know", "python", "well"]
```

**Stop words** = common useless words we ignore:
```
"the", "and", "is", "for", "with" ...
```

**Why?**  
"The" appears in every document — matching "the" tells us nothing about skills.

**Function:** `tokenize()` in `scoring/ats.py`

---

## Q27. What are bigrams and why use them?

**Answer:**

**Bigram** = pair of consecutive words:
```
["machine", "learning", "engineer"]
    → bigrams: ["machine learning", "learning engineer"]
```

**Why?**  
Matching `machine` AND `learning` separately is weaker than matching the phrase `machine learning` together.

```
JD has:     "machine learning"
Resume has: "machine learning project"
→ bigram match! ✓ (better signal)
```

---

## Q28. What are keyword weights?

**Answer:**

User can pass JSON like:
```json
{"python": 3, "pytorch": 2, "html": 1}
```

**Meaning:** If job description contains "python", that word counts **3×** in overlap calculation.

```
Without weights:  python match = 1 point
With weight 3:    python match = 3 points
```

**Use case:** HR says "Python is mandatory, React is nice-to-have."

**Parsed in:** `ui/app.py` → `_parse_weights()` → passed to `ProcessingOptions.keyword_weights`

---

# Section 6: LLM / AI Layer

---

## Q29. How do you use OpenAI in this project?

**Answer:**

```
OpenAI API Key
      ↓
create_openai_client()   (config.py)
      ↓
client.chat.completions.create()
      ↓
Four use cases:
  1. score_resume_with_llm()      → main fit score + extract name
  2. score_ats_with_llm()         → optional AI ATS
  3. score_project_with_llm()     → optional AI project score
  4. generate_interview_email()   → write HTML emails
```

**Default model:** `gpt-4o-mini` (cheaper, fast, good enough)

---

## Q30. What is prompt engineering in your project?

**Answer:**

Prompt = instructions we give ChatGPT. All prompts live in `llm/prompts.py`.

**Key techniques we use:**

```
1. ROLE SETTING
   "You are a recruiting assistant..."

2. STRICT JSON OUTPUT
   "Return ONLY strict JSON with this schema: {...}"

3. FIELD RULES
   "email must match regex... scores must be integers 0-100"

4. SEPARATE SYSTEM vs USER messages
   system = instructions
   user   = actual JD + resume text
```

**Why JSON?** Computers can parse it. Free text is hard to use in code.

---

## Q31. What is `response_format={"type": "json_object"}`?

**Answer:**

Tells OpenAI: **"Reply in JSON only."**

```python
response = client.chat.completions.create(
    model=model,
    messages=[...],
    response_format={"type": "json_object"},  ← forces JSON
)
```

**Without it:** GPT might say "Sure! Here's the analysis: The candidate..."  
**With it:** GPT returns `{"llm_score": 85, "skills": ["python"], ...}`

We still have `_parse_json_response()` as backup if JSON is malformed.

---

## Q32. What does the main LLM scoring call return?

**Answer:**

```json
{
  "llm_score": 85,
  "final_score": 85,
  "skills": ["python", "pytorch", "langchain"],
  "reasons": ["Strong ML background", "Relevant projects"],
  "candidate": {
    "name": "John Doe",
    "email": "john@email.com",
    "phone": "+91 98765 43210"
  }
}
```

**Used for:** LLM score, skills list, reasons, candidate name/phone.  
**Email:** Overridden by regex extractor when possible.

---

## Q33. What is temperature in LLM calls?

**Answer:**

```
temperature = 0.0  → very predictable, same answer each time
temperature = 1.0  → more creative, random
```

**Our choices:**
```
ATS scoring:      0.0  (we want consistency)
Resume scoring:   0.2  (slightly flexible)
Email generation: 0.2  (natural but professional)
```

**Analogy:** Temperature = creativity dial on a radio.

---

## Q34. Why separate `prompts.py` from `client.py`?

**Answer:**

```
prompts.py  = WHAT to say (the recipe)
client.py   = HOW to say it (the phone call)
```

**Benefits:**
```
✓ Change prompt without touching API logic
✓ Easy to review prompts in interview
✓ Easy to A/B test different prompts
✓ Non-engineers can edit prompts safely
```

---

# Section 7: Project & GitHub Scoring

---

## Q35. How does project/portfolio scoring work?

**Answer:**

Looks for **evidence**, not just claims:

```
┌─────────────────────┬────────┬────────────────────────────┐
│ Signal              │ Weight │ Example                    │
├─────────────────────┼────────┼────────────────────────────┤
│ GitHub links        │  25%   │ github.com/user/repo       │
│ AI frameworks       │  30%   │ pytorch, langchain         │
│ Project words       │  20%   │ hackathon, kaggle, paper   │
│ Star/fork mentions  │   5%   │ "50 stars on GitHub"       │
│ Live GitHub stats   │  10%   │ real API star count        │
│ Live demo links     │  10%   │ streamlit.app, huggingface │
└─────────────────────┴────────┴────────────────────────────┘
```

**File:** `hireflow/scoring/project.py`

---

## Q36. How does GitHub live metrics integration work?

**Answer:**

```
User enables "GitHub live metrics" checkbox
        ↓
pipeline finds github.com URLs in resume text
        ↓
fetch_repo_metrics() calls:
  GET https://api.github.com/repos/{owner}/{repo}
        ↓
Returns: {stargazers_count: 50, forks_count: 10}
        ↓
Fed into compute_project_score() as live_metrics
```

**Optional token:** Higher API rate limit (more calls per hour).

**On failure:** Silently skip that repo — don't crash.

---

## Q37. Why fetch GitHub stars instead of trusting the resume?

**Answer:**

```
Resume says:  "My project has 1000 stars"  ← might be lie
GitHub API:   stargazers_count: 12         ← ground truth
```

**This is RAG-like thinking:** verify claims with external data.

**Interview line:**  
*"We validate self-reported portfolio claims against live GitHub metrics."*

---

## Q38. What demo domains do you detect?

**Answer:**

```
vercel.app, netlify.app, herokuapp.com, render.com,
streamlit.app, huggingface.co, gradio.live
```

**Why?** These usually mean the candidate **deployed** something live — stronger signal than code-only.

---

# Section 8: Pipeline & Data Flow

---

## Q39. Walk me through `pipeline.py` step by step.

**Answer:**

```
INPUT: resume_text, job_description, options
│
├─ Step 1: extract_emails(resume_text)
├─ Step 2: score_resume_with_llm() → name, llm_score, skills
├─ Step 3: select_best_email() → override candidate.email
├─ Step 4: compute_ats_score() → rule-based ATS
├─ Step 5: fetch_repo_metrics() → if use_github_live
├─ Step 6: compute_project_score() → portfolio score
├─ Step 7: score_ats_with_llm() → if use_llm_ats (override)
├─ Step 8: score_project_with_llm() → if use_llm_project (override)
├─ Step 9: final_score = (llm + ats + project) / 3
│
OUTPUT: ScoreBreakdown
```

**This is the #1 function to know for your interview.**

---

## Q40. What is `ScoreBreakdown` and why is it important?

**Answer:**

The **report card** for one resume:

```
ScoreBreakdown
├── file_name: "alice.pdf"
├── candidate: CandidateInfo(name, email, phone)
├── llm_score: 80
├── ats_score: 72
├── project_score: 65
├── final_score: 72.33
├── skills: ["python", "nlp"]
├── llm_reasons: ["Good fit because..."]
├── ats_reasons: ["Skill matches: 8"]
├── project_reasons: ["GitHub links: 2"]
├── github_links: [...]
├── resume_text: "..." (for email personalization)
└── error: None (or error message if failed)
```

**Flow:**
```
pipeline creates it → to_display_row() → pandas table → CSV / UI
```

---

## Q41. What is `ProcessingOptions`?

**Answer:**

A bag of user settings:

```python
ProcessingOptions(
    use_llm_ats=True,        # checkbox
    use_llm_project=True,    # checkbox
    use_github_live=False,   # checkbox
    github_token="",         # optional
    keyword_weights={"python": 3}  # JSON from UI
)
```

**Why bundle?** Instead of passing 5 separate arguments to pipeline, pass one clean object.

---

## Q42. How does data flow from upload to email?

**Answer:**

```
UploadedFile (bytes)
    ↓ resume_parser.py
str (resume_text)
    ↓ pipeline.py
ScoreBreakdown
    ↓ .to_display_row()
dict (flat row)
    ↓ pandas DataFrame
Table in browser
    ↓ cutoff filter
selected_df / rejected_df
    ↓ generate_interview_email()
{subject, html, to}
    ↓ send_email() via Brevo
Email in candidate's inbox ✉️
```

---

# Section 9: UI, Streamlit & UX

---

## Q43. Why did you choose Streamlit?

**Answer:**

```
Pros for this project:
  ✓ Build web UI in pure Python (no HTML/CSS/JS)
  ✓ Fast to prototype
  ✓ Built-in file upload, tables, buttons
  ✓ Great for data/AI demos
  ✓ Easy deploy to Streamlit Cloud

Cons (know these too):
  ✗ Whole script reruns on every click
  ✗ Not ideal for large production apps
  ✗ Limited UI customization
```

**Interview line:** *"Streamlit was the right tool for an AI demo/MVP — fast iteration, Python-native."*

---

## Q44. What is `st.session_state` and why do you need it?

**Answer:**

**Problem:** Streamlit reruns entire script on every button click. Data would vanish!

**Solution:** `st.session_state` = memory that survives reruns.

```
User types API key     → saved in session_state
User processes resumes → results_df saved in session_state
User clicks email btn  → flag_gen_selected saved in session_state
```

**File:** `hireflow/ui/state.py` → `init_session_state()`

**Analogy:** Sticky notes on the fridge — survive every page refresh.

---

## Q45. What happens when user clicks "Process Resumes"?

**Answer:**

```
Click "Process Resumes"
    ↓
Streamlit reruns ui/app.py from top
    ↓
if process:  ← True this time
    ↓
Validate: JD exists? files uploaded? API key set?
    ↓
create_openai_client()
    ↓
Build ProcessingOptions from checkboxes
    ↓
FOR each uploaded file:
    extract_text_from_upload()
    score_single_resume_safe()
    append to results list
    update progress bar
    ↓
pd.DataFrame(results).sort by final_score
    ↓
Save to st.session_state["results_df"]
    ↓
render_results() shows table
```

---

## Q46. How does cutoff selection work?

**Answer:**

```
User sets cutoff = 60

selected_df = all rows where final_score >= 60
rejected_df = all rows where final_score < 60

Example:
  Alice: 85 → Selected
  Bob:   62 → Selected
  Carol: 45 → Rejected
```

**File:** `hireflow/ui/results.py`

Emails are generated separately for each group.

---

# Section 10: Production, Trade-offs & Improvements

---

## Q47. How do you handle API keys securely?

**Answer:**

```
Priority order (config.py):
  1. User types in sidebar (session only)
  2. Environment variable OPENAI_API_KEY
  3. Streamlit secrets (.streamlit/secrets.toml)
  4. .env file (never committed to git)

.gitignore blocks:
  .env
  .streamlit/secrets.toml
```

**Never:** hardcode keys in source code or commit to GitHub.

---

## Q48. How do you handle errors and failures?

**Answer:**

```
Layer 1: score_single_resume_safe()
         One bad resume → error in ScoreBreakdown, batch continues

Layer 2: _parse_json_response()
         Bad GPT JSON → fallback empty dict

Layer 3: github.py try/except
         Private repo / timeout → skip silently

Layer 4: UI validation
         Missing JD / files / API key → warning message, no crash

Layer 5: send_email() validation
         Missing fields → return {ok: False, error: "..."}
```

---

## Q49. What are the limitations of your project?

**Answer (be honest — interviewers love this):**

```
LIMITATION                          IMPACT
─────────────────────────────────────────────────────────
No database                         Results lost if session clears
No authentication                   Anyone with URL can use it
Sequential processing               Slow for 1000+ resumes
No resume deduplication             Same person uploaded twice = 2 rows
LLM cost                            Many resumes = API bills
PDF parsing imperfect               Scanned image PDFs won't work (no OCR)
English-focused                     Non-English resumes may score poorly
Simple average for final_score      Doesn't weight scores differently
No feedback loop                    System doesn't learn from HR corrections
```

**Follow up:** *"Here's how I'd fix each one..."* (shows maturity)

---

## Q50. How would you improve this project for production?

**Answer:**

```
SHORT TERM (1-2 weeks):
  → Add pytest for ATS scorer & email extractor
  → Add async/parallel resume processing
  → Add OCR (Tesseract) for scanned PDFs
  → Cache OpenAI responses for duplicate resumes

MEDIUM TERM (1-2 months):
  → PostgreSQL for candidate storage
  → FastAPI backend + React frontend (replace Streamlit)
  → User auth (HR login)
  → Webhook audit log for sent emails
  → Configurable score weights (not just average)

LONG TERM:
  → Fine-tuned model on HR feedback data
  → LinkedIn profile enrichment
  → Bias detection in scoring
  → Multi-language support
  → Calendar integration (Google Meet auto-link)
```

---

# Quick Revision Cheat Sheet

## 30-Second Pitch
> *"HireFlow AI screens bulk resumes using hybrid scoring — rule-based ATS, GPT semantic analysis, and portfolio evidence — then ranks candidates, applies a cutoff, and automates personalized interview emails via Brevo."*

## 5 Files to Know Cold
1. `hireflow/ui/app.py` — user flow
2. `hireflow/pipeline.py` — the brain
3. `hireflow/models.py` — ScoreBreakdown
4. `hireflow/scoring/ats.py` — keyword formula
5. `hireflow/llm/prompts.py` — AI instructions

## Final Score Formula
```
final_score = (llm_score + ats_score + project_score) / 3
```

## Architecture in One Line
```
UI → Parser → Pipeline → [ATS + LLM + Project + GitHub] → ScoreBreakdown → Table → Email
```

---

*Good luck with your interview. You've got this.* 🚀
