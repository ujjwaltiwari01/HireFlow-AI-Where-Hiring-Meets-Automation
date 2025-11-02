import os
import io
import json
import re
import tempfile
from typing import Any, Dict, List, Tuple
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from PyPDF2 import PdfReader
import docx2txt
import chardet
import json as _json
import requests

# Optional better PDF extractor
try:
    import fitz  # PyMuPDF
except Exception:
    fitz = None

# OpenAI SDK
from openai import OpenAI


def load_env() -> Dict[str, str]:
    # Try session state first (persisted from sidebar input)
    api_key = (st.session_state.get("OPENAI_API_KEY", "") or "").strip()

    # Try environment variable
    if not api_key:
        api_key = (os.getenv("OPENAI_API_KEY") or "").strip()

    # Try Streamlit secrets if available
    if not api_key:
        try:
            api_key = (st.secrets.get("OPENAI_API_KEY", "").strip())
        except Exception:
            pass

    # Try explicit .env beside this file
    if not api_key:
        env_path = Path(__file__).with_name(".env")
        if env_path.exists():
            load_dotenv(dotenv_path=env_path, override=False)
            api_key = (os.getenv("OPENAI_API_KEY") or "").strip()

    # Fallback: default dotenv search from CWD
    if not api_key:
        load_dotenv(override=False)
        api_key = (os.getenv("OPENAI_API_KEY") or "").strip()

    return {"api_key": api_key}


def init_client(api_key: str) -> OpenAI:
    if not api_key:
        raise ValueError("Missing OPENAI_API_KEY in environment.")
    return OpenAI(api_key=api_key)


def read_pdf(file_bytes: bytes) -> str:
    # Try PyMuPDF first for more faithful text extraction from Overleaf PDFs
    if fitz is not None:
        try:
            out = []
            with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                for p in doc:
                    out.append(p.get_text("text"))
            txt = "\n".join(out).strip()
            if txt:
                return txt
        except Exception:
            pass
    # Fallback to PyPDF2
    reader = PdfReader(io.BytesIO(file_bytes))
    texts = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        texts.append(txt)
    return "\n".join(texts).strip()


def read_docx(file_bytes: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=True) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        text = docx2txt.process(tmp.name) or ""
    return text.strip()


def read_txt(file_bytes: bytes) -> str:
    # detect encoding
    enc = chardet.detect(file_bytes).get("encoding") or "utf-8"
    try:
        return file_bytes.decode(enc, errors="ignore").strip()
    except Exception:
        return file_bytes.decode("utf-8", errors="ignore").strip()


def extract_text_from_upload(upload) -> str:
    content = upload.read()
    name = upload.name.lower()
    if name.endswith(".pdf"):
        return read_pdf(content)
    if name.endswith(".docx"):
        return read_docx(content)
    return read_txt(content)


def _normalize_for_email(text: str) -> str:
    # Remove zero-width and soft hyphen characters, collapse newlines
    text = (
        text.replace("\u200b", "")
            .replace("\u200c", "")
            .replace("\u200d", "")
            .replace("\ufeff", "")
            .replace("\u00ad", "")
    )
    text = re.sub(r"[\r\n]+", " ", text)
    # Tighten around @ and . which often get spaced by PDF extraction
    text = re.sub(r"\s*@\s*", "@", text)
    text = re.sub(r"\s*\.\s*", ".", text)
    # Remove stray spaces inside common TLD sequences accidentally split
    text = re.sub(r"(\.co)\s+(m)\b", r"\1\2", text, flags=re.I)
    text = re.sub(r"(\.ac)\s+(\.in|in)\b", r"\1\2", text, flags=re.I)
    text = re.sub(r"(\.in)\s*\b", r".in", text, flags=re.I)
    return text


def extract_emails_from_text(text: str) -> List[str]:
    if not text:
        return []
    norm = _normalize_for_email(text)
    # Robust email regex that tolerates hyphens and plus signs in local part
    full_re = r"[a-z0-9._%+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)+"
    base_pat = re.compile(full_re, re.I)
    # Find candidates then attempt to left-expand local-part up to 12 valid chars to recover prefixes
    valid_local = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._%+-")
    emails: List[str] = []
    for m in base_pat.finditer(norm):
        start, end = m.span()
        # left-expand
        i = start - 1
        expanded = 0
        while i >= 0 and norm[i] in valid_local and expanded < 12:
            i -= 1
            expanded += 1
        candidate = norm[i+1:end]
        # validate
        if re.fullmatch(full_re, candidate, re.I):
            emails.append(candidate)
        else:
            emails.append(m.group(0))
    # Relaxed pass: allow spaces sprinkled in local part and domain segments, then compact
    relaxed_pat = re.compile(
        r"([a-z0-9._%+\-](?:\s?[a-z0-9._%+\-]){2,})\s*@\s*([a-z0-9\-](?:\s?[a-z0-9\-])*(?:\s*\.\s*[a-z0-9\-]+)+)",
        re.I,
    )
    for m in relaxed_pat.finditer(norm):
        local = re.sub(r"\s+", "", m.group(1))
        domain = re.sub(r"\s+", "", m.group(2))
        candidate = f"{local}@{domain}"
        if re.fullmatch(full_re, candidate, re.I):
            emails.append(candidate)

    # Merge: drop partial suffix emails when a longer one exists within <=3 extra leading chars
    kept: List[str] = []
    lower_all = [e.lower() for e in emails]
    for i, e in enumerate(emails):
        el = e.lower()
        is_suffix_of_longer = False
        for j, f in enumerate(emails):
            if i == j:
                continue
            fl = f.lower()
            if fl.endswith(el) and 1 <= (len(f) - len(e)) <= 3:
                is_suffix_of_longer = True
                break
        if not is_suffix_of_longer:
            kept.append(e)
    emails = kept
    # Deduplicate preserving order
    seen = set()
    ordered = []
    for e in emails:
        el = e.lower()
        if el not in seen:
            seen.add(el)
            ordered.append(e)
    return ordered


def select_best_email(emails: List[str]) -> str:
    if not emails:
        return ""
    # Rank by domain preference, then by length (to avoid truncated ones)
    domain_priority = [".ac.in", ".edu", ".edu.in"]
    def rank(e: str) -> tuple:
        el = e.lower()
        pr = 10
        for i, d in enumerate(domain_priority):
            if el.endswith(d):
                pr = i
                break
        # prefer longer email to avoid truncated/partial variants
        return (pr, -len(e))
    return sorted(emails, key=rank)[0]


def call_longcat_score(client: OpenAI, model: str, job_desc: str, resume_text: str) -> Dict[str, Any]:
    system_prompt = (
        "You are a recruiting assistant. Analyze the resume thoroughly against the job description.\n"
        "Return ONLY strict JSON with this schema: {\n"
        "  final_score: integer (0-100),\n"
        "  llm_score: integer (0-100),\n"
        "  skills: string[],\n"
        "  reasons: string[],\n"
        "  candidate: { name: string, email: string, phone: string }\n"
        "}. Do not include any extra keys or prose.\n"
        "Rules: email must match [a-z0-9._%+-]+@[a-z0-9-]+(\\.[a-z0-9-]+)+ (lowercase preferred). "
        "Phone should be digits/spaces/+ only. If unknown, use empty string. "
        "Scores must be integers (0-100)."
    )
    user_prompt = (
        f"Job Description:\n{job_desc}\n\n"
        f"Resume:\n{resume_text}\n\n"
        "Respond ONLY with JSON."
    )

    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )

    content = resp.choices[0].message.content
    try:
        data = json.loads(content)
    except Exception:
        # Fallback: try to extract JSON block if any
        m = re.search(r"\{[\s\S]*\}", content)
        data = json.loads(m.group(0)) if m else {
            "final_score": 0,
            "llm_score": 0,
            "skills": [],
            "reasons": ["Unable to parse model output."],
            "candidate": {"name": "", "email": "", "phone": ""},
        }
    # Ensure required keys
    data.setdefault("final_score", data.get("llm_score", 0))
    data.setdefault("llm_score", data.get("final_score", 0))
    data.setdefault("skills", [])
    data.setdefault("reasons", [])
    data.setdefault("candidate", {"name": "", "email": "", "phone": ""})
    return data


def call_openai_ats_score(client: OpenAI, model: str, jd_text: str, resume_text: str) -> Dict[str, Any]:
    system = (
        "You are an ATS scoring engine. Return ONLY strict JSON: {\\n"
        "  ats_score: integer (0-100),\\n"
        "  ats_reasons: string[]\\n"
        "}.\\n"
        "Judge alignment of resume to JD based on required skills, responsibilities, seniority, and relevant experience."
    )
    user = (
        f"Job Description:\n{jd_text}\n\n"
        f"Resume:\n{resume_text}\n\n"
        "Respond ONLY with JSON."
    )
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.0,
        response_format={"type": "json_object"},
    )
    content = resp.choices[0].message.content
    try:
        data = json.loads(content)
        s = int(max(0, min(100, int(data.get("ats_score", 0)))))
        reasons = data.get("ats_reasons", []) or []
        return {"ats_score": s, "ats_reasons": reasons}
    except Exception:
        return {"ats_score": 0, "ats_reasons": ["Unable to parse LLM ATS score."]}


def call_openai_project_score(client: OpenAI, model: str, resume_text: str) -> Dict[str, Any]:
    system = (
        "You evaluate project portfolio strength. Return ONLY strict JSON: {\\n"
        "  project_score: integer (0-100),\\n"
        "  project_reasons: string[],\\n"
        "  github_links: string[]\\n"
        "}.\\n"
        "Score for real projects, originality, initiative, visible repos, frameworks used, and production demos."
    )
    user = (
        f"Resume:\n{resume_text}\n\n"
        "Respond ONLY with JSON."
    )
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.0,
        response_format={"type": "json_object"},
    )
    content = resp.choices[0].message.content
    try:
        data = json.loads(content)
        s = int(max(0, min(100, int(data.get("project_score", 0)))))
        reasons = data.get("project_reasons", []) or []
        links = data.get("github_links", []) or []
        return {"project_score": s, "project_reasons": reasons, "github_links": links}
    except Exception:
        return {"project_score": 0, "project_reasons": ["Unable to parse LLM project score."], "github_links": []}


def _tokens(s: str) -> List[str]:
    raw = re.findall(r"[a-zA-Z0-9+#\.\-]+", (s or "").lower())
    stop = {
        "the","and","a","an","to","for","of","in","on","with","by","as","at","is","are","be","this","that","those","these","it","we","you","our","your","their","they","he","she","them","from","or","not","will","can","should","must","have","has","had","over","across","using","use","used"
    }
    return [t for t in raw if len(t) > 2 and t not in stop]


def compute_ats_score(jd_text: str, resume_text: str, weights_map: Dict[str, float] | None = None, boost: float = 1.0) -> Dict[str, Any]:
    jd_tokens = set(_tokens(jd_text))
    rs_tokens = set(_tokens(resume_text))
    weights_map = weights_map or {}
    # Weighted JD overlap
    total_w = 0.0
    hit_w = 0.0
    for tok in jd_tokens:
        w = float(weights_map.get(tok, 1.0))
        total_w += max(0.0, w)
        if tok in rs_tokens:
            hit_w += max(0.0, w)
    overlap_score = (hit_w / total_w) if total_w > 0 else 0.0
    # Bigram overlap to reward phrase matches (e.g., "data science")
    def bigrams(tokens: List[str]) -> List[str]:
        return [f"{tokens[i]} {tokens[i+1]}" for i in range(len(tokens)-1)]
    jd_bi = set(bigrams(_tokens(jd_text)))
    rs_bi = set(bigrams(_tokens(resume_text)))
    bi_overlap = (len(jd_bi & rs_bi) / max(1, len(jd_bi))) if jd_bi else 0.0
    must_skills = [
        "python","java","c++","javascript","typescript","sql","pandas","numpy","scikit-learn",
        "tensorflow","pytorch","langchain","huggingface","aws","azure","gcp","docker","kubernetes",
        "nlp","llm","ml","deep","cv","opencv","spark","airflow"
    ]
    verbs = ["built","designed","led","delivered","optimized","deployed","created","implemented","scaled","automated","integrated"]
    skill_hits = sum(1 for k in must_skills if k in rs_tokens)
    skill_score = min(1.0, skill_hits / 8.0)  # slightly easier to reach 100
    verb_hits = sum(len(re.findall(rf"\b{re.escape(v)}\b", resume_text, flags=re.I)) for v in verbs)
    verb_score = min(1.0, verb_hits / 8.0)
    jd_senior = bool(re.search(r"\b(senior|lead|staff|principal|manager)\b", jd_text, flags=re.I))
    rs_senior = bool(re.search(r"\b(senior|lead|staff|principal|manager)\b", resume_text, flags=re.I))
    senior_score = 1.0 if jd_senior == rs_senior else 0.6
    sections = ["education","experience","projects","skills"]
    section_hits = sum(1 for s in sections if re.search(rf"\b{s}\b", resume_text, flags=re.I))
    section_score = section_hits / len(sections)
    total = (
        0.40 * overlap_score +
        0.15 * bi_overlap +
        0.25 * skill_score +
        0.10 * verb_score +
        0.05 * senior_score +
        0.05 * section_score
    )
    score = int(round(100 * max(0.0, min(1.0, total * boost))))
    reasons = [
        f"Weighted JD overlap: {int(100*overlap_score)}% (hits {hit_w:.1f}/{total_w:.1f})",
        f"Phrase overlap (bigrams): {int(100*bi_overlap)}%",
        f"Skill matches: {skill_hits}",
        f"Action verbs: {verb_hits}",
        f"Seniority aligned: {'yes' if senior_score==1.0 else 'partial'}",
        f"Sections present: {section_hits}/{len(sections)}",
    ]
    return {"ats_score": score, "ats_reasons": reasons}


def compute_project_portfolio_score(resume_text: str, live_metrics: Dict[str, Dict[str, int]] | None = None, boost: float = 1.0) -> Dict[str, Any]:
    text = resume_text or ""
    links = re.findall(r"https?://\S+", text)
    github_links = [u for u in links if "github.com" in u.lower()]
    frameworks = [
        "tensorflow","pytorch","keras","scikit-learn","xgboost","lightgbm",
        "langchain","llamaindex","transformers","diffusers"
    ]
    fw_hits = sum(1 for k in frameworks if re.search(rf"\b{k}\b", text, flags=re.I))
    project_terms = ["project","capstone","hackathon","competition","kaggle","research","paper","open-source","contributed"]
    proj_hits = sum(len(re.findall(rf"\b{re.escape(t)}\b", text, flags=re.I)) for t in project_terms)
    stars_mentions = len(re.findall(r"\b(star|stars|fork|forks)\b", text, flags=re.I))
    live_stars = 0
    live_forks = 0
    if live_metrics:
        for _, m in (live_metrics or {}).items():
            live_stars += int(m.get("stargazers_count", 0))
            live_forks += int(m.get("forks_count", 0))
    # Normalize live metrics (caps to reduce outlier impact)
    live_component = min(1.0, (live_stars/50.0 + live_forks/20.0))  # caps around 50 stars + 20 forks
    # Detect live demo links
    demo_domains = ["vercel.app","netlify.app","herokuapp.com","render.com","streamlit.app","huggingface.co","gradio.live"]
    demo_links = [u for u in links if any(d in u.lower() for d in demo_domains)]
    score = (
        min(1.0, len(github_links)/2.0) * 0.25 +
        min(1.0, fw_hits/5.0) * 0.30 +
        min(1.0, proj_hits/6.0) * 0.20 +
        min(1.0, stars_mentions/3.0) * 0.05 +
        live_component * 0.10 +
        min(1.0, len(demo_links)) * 0.10
    )
    score = int(round(100 * min(1.0, score * boost)))
    reasons = [
        f"GitHub links: {len(github_links)}",
        f"AI frameworks mentioned: {fw_hits}",
        f"Project indicators: {proj_hits}",
        f"Stars/Forks mentions: {stars_mentions}",
        f"Live stars: {live_stars}, live forks: {live_forks}",
        f"Live demos: {len(demo_links)}",
    ]
    return {"project_score": score, "project_reasons": reasons, "github_links": github_links}


def fetch_github_repo_metrics(links: List[str], token: str | None = None) -> Dict[str, Dict[str, int]]:
    """Fetch stars/forks for GitHub repo links. Returns mapping url -> metrics. Resilient to failures."""
    metrics: Dict[str, Dict[str, int]] = {}
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    for url in links:
        m = re.search(r"github\.com/([^/]+)/([^/#?]+)", url, flags=re.I)
        if not m:
            continue
        owner, repo = m.group(1), m.group(2).rstrip('.git')
        api = f"https://api.github.com/repos/{owner}/{repo}"
        try:
            r = requests.get(api, headers=headers, timeout=10)
            if r.status_code == 200:
                j = r.json()
                metrics[url] = {
                    "stargazers_count": int(j.get("stargazers_count", 0)),
                    "forks_count": int(j.get("forks_count", 0)),
                }
        except Exception:
            pass
    return metrics


def _set_flag(name: str, value: bool = True):
    st.session_state[name] = value


def main():
    st.set_page_config(page_title="HireFlow AI", layout="wide")
    st.title("HireFlow AI — Resume Scanner")

    env = load_env()
    api_key = env["api_key"]

    with st.sidebar:
        st.header("Settings")
        default_model = "gpt-4o-mini"
        model = st.text_input("Model name", value=default_model, help="OpenAI model identifier")
        if not api_key:
            st.info("No OPENAI_API_KEY found. Enter one below to use for this session.")
        entered_key = st.text_input(
            "OpenAI API Key",
            value=st.session_state.get("OPENAI_API_KEY", ""),
            type="password",
            help="Overrides .env/secrets for this session",
        )
        if entered_key:
            st.session_state["OPENAI_API_KEY"] = entered_key.strip()
            api_key = st.session_state["OPENAI_API_KEY"]
        if not api_key:
            st.error("Missing OPENAI_API_KEY. Set it in .env or enter above, then rerun.")

    jd = st.text_area("Job Description", height=200, placeholder="Paste the job description here...")
    st.markdown("**ATS keyword weights (JSON map, optional)**")
    weights_json = st.text_area("e.g. {\"react\": 3, \"html\": 1}", value="", height=100)
    try:
        weights_map = _json.loads(weights_json) if weights_json.strip() else {}
        if not isinstance(weights_map, dict):
            weights_map = {}
    except Exception:
        weights_map = {}

    st.markdown("---")
    use_github_live = st.checkbox("Use GitHub live metrics (stars/forks)", value=False, help="May hit rate limits without token")
    gh_token = st.text_input("GitHub Token (optional)", value=st.secrets.get("GITHUB_TOKEN", "") if hasattr(st, 'secrets') else "", type="password")
    uploads = st.file_uploader(
        "Upload resumes (PDF, DOCX, TXT)", type=["pdf", "docx", "txt"], accept_multiple_files=True
    )
    st.markdown("---")
    use_llm_ats = st.checkbox("Use OpenAI for ATS score", value=True)
    use_llm_project = st.checkbox("Use OpenAI for Project score", value=True)
    st.markdown("---")
    # Initialize and edit HR + Sender forms in sidebar so they persist and never appear to disappear
    for k, v in {
        "hr_date": "",
        "hr_time": "",
        "hr_round": "",
        "hr_mode": "Online",
        "hr_location": "",
        "hr_extra": "",
        "hr_confirmed": False,
        "company_name": "",
        "job_role": "",
        "brevo_api_key": (st.secrets.get("BREVO_API_KEY", "") if hasattr(st,'secrets') else ""),
        "sender_name": (st.secrets.get("SENDER_NAME", "") if hasattr(st,'secrets') else ""),
        "sender_email": (st.secrets.get("SENDER_EMAIL", "") if hasattr(st,'secrets') else ""),
        "sender_confirmed": False,
    }.items():
        if k not in st.session_state:
            st.session_state[k] = v

    with st.expander("HR Interview Details", expanded=True):
        lock_hr = st.checkbox("Lock HR details", key="hr_confirmed")
        disabled = st.session_state.get("hr_confirmed", False)
        st.text_input("Company Name", key="company_name", disabled=disabled, placeholder="e.g., HireFlow AI")
        st.text_input("Job Role / Position", key="job_role", disabled=disabled, placeholder="e.g., ML Engineer")
        st.text_input("Interview Date (e.g., 2025-11-05)", key="hr_date", disabled=disabled)
        st.text_input("Interview Time (e.g., 3:00 PM IST)", key="hr_time", disabled=disabled)
        st.text_input("Round (e.g., Technical/HR/Round 1)", key="hr_round", disabled=disabled)
        st.selectbox("Mode", ["Online","Onsite"], key="hr_mode", disabled=disabled)
        st.text_input("Location / Meeting Link", key="hr_location", disabled=disabled)
        st.text_area("Additional Instructions (optional)", key="hr_extra", height=80, disabled=disabled)
        st.caption(f"Saved HR: {st.session_state.get('job_role','')} @ {st.session_state.get('company_name','')} | {st.session_state.get('hr_round','')} | {st.session_state.get('hr_date','')} {st.session_state.get('hr_time','')} | {st.session_state.get('hr_mode','')} | {st.session_state.get('hr_location','')}")

    with st.expander("Email Sender (Brevo)", expanded=True):
        lock_sender = st.checkbox("Lock sender details", key="sender_confirmed")
        sdisabled = st.session_state.get("sender_confirmed", False)
        st.text_input("Brevo API Key", key="brevo_api_key", type="password", disabled=sdisabled)
        st.text_input("Sender Name", key="sender_name", disabled=sdisabled)
        st.text_input("Sender Email", key="sender_email", disabled=sdisabled)
        st.caption(f"Saved Sender: {st.session_state.get('sender_name','')} <{st.session_state.get('sender_email','')}> (key: {'set' if st.session_state.get('brevo_api_key') else 'missing'})")
    process = st.button("Process")

    if process:
        if not jd or not uploads:
            st.warning("Please add a valid Job Description and upload at least one file.")
            return

        try:
            client = init_client(api_key)
        except Exception as e:
            st.error(f"Client init failed: {e}")
            return

        results: List[Dict[str, Any]] = []
        progress = st.progress(0)
        status = st.empty()

        for i, up in enumerate(uploads, start=1):
            status.info(f"Processing {up.name} ({i}/{len(uploads)})...")
            try:
                text = extract_text_from_upload(up)
                if not text:
                    raise ValueError("Empty text extracted")
                # Extract emails directly from raw text to avoid PDF spacing artifacts
                emails_found = extract_emails_from_text(text)
                data = call_longcat_score(client, model, jd, text)
                # Deterministic ATS + Project Portfolio scores from raw text
                ats = compute_ats_score(jd, text, weights_map=weights_map)
                live_metrics = {}
                if use_github_live:
                    # Compute links first using same logic as project scoring, then fetch
                    links = re.findall(r"https?://\S+", text)
                    gh_links = [u for u in links if "github.com" in u.lower()]
                    if gh_links:
                        live_metrics = fetch_github_repo_metrics(gh_links, token=gh_token or None)
                pps = compute_project_portfolio_score(text, live_metrics=live_metrics)
                if use_llm_ats:
                    llm_ats = call_openai_ats_score(client, model, jd, text)
                    if llm_ats.get("ats_score", 0) > 0:
                        ats = llm_ats
                if use_llm_project:
                    llm_pps = call_openai_project_score(client, model, text)
                    if llm_pps.get("project_score", 0) > 0:
                        # merge links
                        merged_links = list({*(pps.get("github_links", [])), *llm_pps.get("github_links", [])})
                        pps = {**pps, **llm_pps, "github_links": merged_links}
                # Override/augment candidate email with the most confident extracted one
                cand = data.get("candidate", {}) or {}
                best_email = select_best_email(emails_found)
                if best_email:
                    cand["email"] = best_email
                data["candidate"] = cand
                # Compose final aggregate score (average of ATS, LLM, Project)
                llm_score_val = int(data.get("llm_score", 0))
                ats_score_val = int(ats.get("ats_score", 0))
                proj_score_val = int(pps.get("project_score", 0))
                average_score = round((llm_score_val + ats_score_val + proj_score_val) / 3, 2)
                results.append({
                    "file": up.name,
                    "candidate": data.get("candidate", {}),
                    "final_score": average_score,
                    "llm_score": llm_score_val,
                    "ats_score": ats_score_val,
                    "project_score": proj_score_val,
                    "skills": data.get("skills", []),
                    "reasons": data.get("reasons", []),
                    "ats_reasons": ats.get("ats_reasons", []),
                    "project_reasons": pps.get("project_reasons", []),
                    "github_links": pps.get("github_links", []),
                    "emails_found": emails_found,
                    "github_live": live_metrics,
                })
            except Exception as ex:
                results.append({
                    "file": up.name,
                    "candidate": {"name": "", "email": "", "phone": ""},
                    "final_score": 0,
                    "llm_score": 0,
                    "skills": [],
                    "reasons": [f"Error: {ex}"],
                })
            progress.progress(int(i * 100 / len(uploads)))

        status.empty()

        if not results:
            st.warning("No results to display.")
            return

        # Flatten for display
        flat: List[Dict[str, Any]] = []
        for r in results:
            cand = r.get("candidate", {})
            flat.append({
                "name": cand.get("name", ""),
                "email": cand.get("email", ""),
                "phone": cand.get("phone", ""),
                "llm_score": r.get("llm_score", 0),
                "ats_score": r.get("ats_score", 0),
                "project_score": r.get("project_score", 0),
                "final_score": r.get("final_score", 0),
                "emails_found": " | ".join(r.get("emails_found", [])),
                "skills": ", ".join(r.get("skills", [])),
                "reasons": " | ".join(r.get("reasons") or []),
                "ats_reasons": " | ".join(r.get("ats_reasons") or []),
                "project_reasons": " | ".join(r.get("project_reasons") or []),
                "github_links": " | ".join(r.get("github_links") or []),
                "github_live_stars": sum((r.get("github_live") or {}).get(u, {}).get("stargazers_count", 0) for u in (r.get("github_links") or [])),
                "github_live_forks": sum((r.get("github_live") or {}).get(u, {}).get("forks_count", 0) for u in (r.get("github_links") or [])),
                "resume_text": r.get("resume_text", ""),
            })

        df = pd.DataFrame(flat)
        df = df.sort_values(by=["final_score", "llm_score"], ascending=False)
        st.session_state["results_df"] = df
        st.session_state["results_raw"] = flat

    # If we already have results from a previous run, show the UI even if process is not clicked this run
    if "results_df" in st.session_state and isinstance(st.session_state["results_df"], pd.DataFrame):
        df = st.session_state["results_df"].copy()
        st.markdown("---")
        st.subheader("Candidates (Overall)")
        m1, m2, m3 = st.columns(3)
        with m1:
            st.metric("Total", len(df))
        # placeholders; selected/rejected computed below after cutoff input
        with m2:
            st.metric("Selected", 0)
        with m3:
            st.metric("Deselected", 0)
        st.dataframe(df, use_container_width=True)
        csv_bytes_all = df.to_csv(index=False).encode("utf-8")
        st.download_button("Download All (CSV)", data=csv_bytes_all, file_name="all_candidates.csv", mime="text/csv")

        st.markdown("---")
        st.subheader("Selection & Emailing")
        # Inject minimal CSS for attractive email preview cards
        st.markdown(
            """
            <style>
            .hf-card{border:1px solid rgba(255,255,255,0.1);border-radius:12px;padding:16px;margin:10px 0;background:rgba(255,255,255,0.03)}
            .hf-card h4{margin:0 0 8px 0}
            .hf-tag{display:inline-block;padding:2px 8px;border-radius:999px;background:#1f6feb33;color:#9ecbff;font-size:12px;margin-left:8px}
            .hf-meta{color:#9aa4ad;font-size:12px;margin-bottom:8px}
            </style>
            """,
            unsafe_allow_html=True,
        )

        # Cutoff input and split
        cutoff = st.number_input("Enter cutoff score (>= selected)", min_value=0.0, max_value=100.0, value=60.0, step=0.5)
        selected_df = df[df["final_score"] >= cutoff].reset_index(drop=True)
        rejected_df = df[df["final_score"] < cutoff].reset_index(drop=True)
        # Update metrics now that we know cutoff
        m1, m2, m3 = st.columns(3)
        with m1:
            st.metric("Total", len(df))
        with m2:
            st.metric("Selected", len(selected_df))
        with m3:
            st.metric("Deselected", len(rejected_df))

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Selected Candidates**")
            st.dataframe(selected_df[["name","email","final_score","ats_score","project_score","llm_score"]], use_container_width=True)
        with c2:
            st.markdown("**Deselected Candidates**")
            st.dataframe(rejected_df[["name","email","final_score","ats_score","project_score","llm_score"]], use_container_width=True)

        st.markdown("---")
        # Show sticky summaries in main area too
        st.caption(f"Saved HR: {st.session_state.get('hr_round','')} | {st.session_state.get('hr_date','')} {st.session_state.get('hr_time','')} | {st.session_state.get('hr_mode','')} | {st.session_state.get('hr_location','')}")
        st.caption(f"Saved Sender: {st.session_state.get('sender_name','')} <{st.session_state.get('sender_email','')}> (key: {'set' if st.session_state.get('brevo_api_key') else 'missing'})")

        # Email generation helpers using OpenAI
        def gen_email(client: OpenAI, mdl: str, status: str, name: str, email: str, jd_text: str, resume_text: str) -> Dict[str,str]:
            if not email:
                return {"subject":"","html":"","to":""}
            system = (
                "You write concise, professional recruitment emails. Return ONLY strict JSON: {\\n"
                "  subject: string,\\n  html: string\\n}\\n"
                "Constraints: 1) <= 200 words, 2) friendly, professional, 3) short paragraphs and bullets where helpful, 4) no placeholders left blank."
            )
            if status == "selected":
                user = (
                    f"Candidate: {name} <{email}>\\n"
                    f"Status: selected for interview\\n"
                    f"Company: {st.session_state.get('company_name','')}\\n"
                    f"Role: {st.session_state.get('job_role','')}\\n"
                    f"Round: {st.session_state.get('hr_round','')}\\nDate: {st.session_state.get('hr_date','')}\\nTime: {st.session_state.get('hr_time','')}\\nMode: {st.session_state.get('hr_mode','')}\\n"
                    f"Location/Link: {st.session_state.get('hr_location','')}\\n"
                    f"Extra: {st.session_state.get('hr_extra','')}\\n"
                    "Compose an inviting email. Start by congratulating the candidate, explicitly mention the company and role, then clearly list interview details."
                    "Here is the Job Description (summarize relevant parts):\\n" + (jd_text or "")[:2000] + "\\n"
                    "Here is the Candidate Resume text (use to personalize with 1-2 key skills/projects):\\n" + (resume_text or "")[:2000]
                )
            else:
                user = (
                    f"Candidate: {name} <{email}>\\n"
                    f"Status: not selected for next round. Company: {st.session_state.get('company_name','')}, Role: {st.session_state.get('job_role','')}\\n"
                    "Compose a warm appreciation note with encouragement and keep within 150 words. Avoid placeholders."
                    "If relevant, mention 1-2 strengths drawn from resume text.\\n"
                    + (resume_text or "")[:1500]
                )
            resp = client.chat.completions.create(
                model=mdl,
                messages=[{"role":"system","content":system},{"role":"user","content":user}],
                temperature=0.2,
                response_format={"type":"json_object"},
            )
            try:
                dat = json.loads(resp.choices[0].message.content)
                return {"subject": dat.get("subject",""), "html": dat.get("html",""), "to": email}
            except Exception:
                return {"subject":"","html":"","to":email}

        def send_brevo(subject: str, html: str, to_email: str) -> Dict[str,Any]:
            brevo_api_key = st.session_state.get("brevo_api_key","")
            sender_name = st.session_state.get("sender_name","")
            sender_email = st.session_state.get("sender_email","")
            if not (brevo_api_key and sender_email and sender_name and to_email and subject and html):
                return {"ok": False, "error": "Missing sender, recipient or content."}
            url = "https://api.brevo.com/v3/smtp/email"
            payload = {
                "sender": {"name": sender_name, "email": sender_email},
                "to": [{"email": to_email}],
                "subject": subject,
                "htmlContent": html,
            }
            headers = {"accept":"application/json","content-type":"application/json","api-key": brevo_api_key}
            try:
                r = requests.post(url, headers=headers, data=json.dumps(payload), timeout=20)
                if r.status_code in (200,201,202):
                    return {"ok": True, "response": r.json() if r.text else {}}
                return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:200]}"}
            except Exception as ex:
                return {"ok": False, "error": str(ex)}

        # Readiness: generation should NOT be blocked; we will use whatever info is present and avoid placeholders.
        # Sending must have sender/Brevo details.
        sender_ok = all([
            bool(st.session_state.get("brevo_api_key")),
            bool(st.session_state.get("sender_name")),
            bool(st.session_state.get("sender_email")),
        ])

        st.markdown("**Generate Emails**")
        colg1, colg2 = st.columns(2)
        gen_selected = colg1.button("Generate for Selected", key="btn_gen_selected", on_click=_set_flag, args=("flag_gen_selected", True))
        gen_rejected = colg2.button("Generate for Deselected", key="btn_gen_rejected", on_click=_set_flag, args=("flag_gen_rejected", True))

        if st.session_state.get("flag_gen_selected") or st.session_state.get("flag_gen_rejected"):
            try:
                client = init_client(api_key)
            except Exception as e:
                st.error(f"OpenAI init failed: {e}")
                return
            mdl = model
            if st.session_state.get("flag_gen_selected"):
                st.markdown("**Preview: Selected Emails**")
                previews = []
                for _, row in selected_df.iterrows():
                    name = row.get("name","") or "Candidate"
                    email = row.get("email","")
                    msg = gen_email(client, mdl, "selected", name, email, jd, row.get("resume_text",""))
                    st.markdown(f"<div class='hf-card'><h4>{msg['subject']} <span class='hf-tag'>Selected</span></h4><div class='hf-meta'>To: {email}</div>{msg['html']}</div>", unsafe_allow_html=True)
                    previews.append({"to": email, "subject": msg["subject"], "html": msg["html"]})
                st.session_state["previews_selected"] = previews
            if st.session_state.get("flag_gen_rejected"):
                st.markdown("**Preview: Deselected Emails**")
                previews = []
                for _, row in rejected_df.iterrows():
                    name = row.get("name","") or "Candidate"
                    email = row.get("email","")
                    msg = gen_email(client, mdl, "rejected", name, email, jd, row.get("resume_text",""))
                    st.markdown(f"<div class='hf-card'><h4>{msg['subject']} <span class='hf-tag'>Not Selected</span></h4><div class='hf-meta'>To: {email}</div>{msg['html']}</div>", unsafe_allow_html=True)
                    previews.append({"to": email, "subject": msg["subject"], "html": msg["html"]})
                st.session_state["previews_rejected"] = previews

        st.markdown("**Send Emails via Brevo**")
        send_selected = st.button("Send to Selected", key="btn_send_selected", disabled=not sender_ok, on_click=_set_flag, args=("flag_send_selected", True))
        send_rejected = st.button("Send to Deselected", key="btn_send_rejected", disabled=not sender_ok, on_click=_set_flag, args=("flag_send_rejected", True))
        if st.session_state.get("flag_send_selected") or st.session_state.get("flag_send_rejected"):
            try:
                client = init_client(api_key)
            except Exception as e:
                st.error(f"OpenAI init failed: {e}")
                return
            mdl = model
            logs = st.session_state.get("send_logs", [])
            if st.session_state.get("flag_send_selected"):
                for _, row in selected_df.iterrows():
                    name = row.get("name","") or "Candidate"
                    email = row.get("email","")
                    msg = gen_email(client, mdl, "selected", name, email, jd, row.get("resume_text",""))
                    res = send_brevo(msg["subject"], msg["html"], msg["to"]) if msg["to"] else {"ok": False, "error": "Missing recipient"}
                    logs.append({"to": msg["to"], "subject": msg["subject"], "ok": res.get("ok"), "info": res.get("response") or res.get("error")})
                    if res.get("ok"):
                        st.success(f"Sent to {name} <{email}>")
            if st.session_state.get("flag_send_rejected"):
                for _, row in rejected_df.iterrows():
                    name = row.get("name","") or "Candidate"
                    email = row.get("email","")
                    msg = gen_email(client, mdl, "rejected", name, email, jd, row.get("resume_text",""))
                    res = send_brevo(msg["subject"], msg["html"], msg["to"]) if msg["to"] else {"ok": False, "error": "Missing recipient"}
                    logs.append({"to": msg["to"], "subject": msg["subject"], "ok": res.get("ok"), "info": res.get("response") or res.get("error")})
                    if res.get("ok"):
                        st.success(f"Sent to {name} <{email}>")
            st.session_state["send_logs"] = logs
            ok_count = sum(1 for x in logs if x.get("ok"))
            total_count = len(logs)
            if total_count:
                st.success(f"Emails sent: {ok_count}/{total_count}")
            st.subheader("Send Log")
            st.write(pd.DataFrame(logs))

        st.markdown("---")
        st.subheader("Ranked Results")
        st.dataframe(df, use_container_width=True)

        csv_bytes = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Ranked (CSV)",
            data=csv_bytes,
            file_name="ranked_results.csv",
            mime="text/csv",
        )


if __name__ == "__main__":
    main()
