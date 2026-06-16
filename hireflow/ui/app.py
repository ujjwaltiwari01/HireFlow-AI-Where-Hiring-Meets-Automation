"""
MAIN WEBSITE PAGE — what the user sees and clicks.

This is the "front counter" of our restaurant.
It collects inputs, calls the pipeline (kitchen), and shows results.

Streamlit basics:
  st.title()        → big heading
  st.text_area()    → big text box
  st.file_uploader()→ drag-and-drop file upload
  st.button()       → clickable button
  st.dataframe()    → show a table
  st.session_state  → memory that survives page refreshes
"""

from __future__ import annotations

import json

import pandas as pd  # pandas = Excel-like tables in Python
import streamlit as st

from hireflow.config import create_openai_client
from hireflow.models import ProcessingOptions
from hireflow.pipeline import score_single_resume_safe
from hireflow.resume_parser import extract_text_from_upload
from hireflow.ui.results import render_results
from hireflow.ui.sidebar import render_sidebar
from hireflow.ui.state import init_session_state


def _parse_weights(raw: str) -> dict[str, float]:
    """
    User types JSON like: {"python": 3, "pytorch": 2}
    We convert that text string into a Python dictionary.

    If the JSON is broken, return empty dict (don't crash).
    """
    if not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _secret(key: str, default: str = "") -> str:
    """Read a hidden config value from Streamlit secrets, safely."""
    try:
        return st.secrets.get(key, default) or default
    except Exception:
        return default


def main() -> None:
    """
    Build the entire webpage. Streamlit calls this every time the page loads/refreshes.
    """

    # --- Page setup ---
    st.set_page_config(page_title="HireFlow AI", layout="wide")  # Wide = use full screen width
    st.title("HireFlow AI — Resume Scanner")
    st.caption("Hybrid scoring: rule-based ATS + LLM semantic fit + project portfolio")

    init_session_state()  # Load sticky notes (session memory)

    # --- Left sidebar (settings) ---
    with st.sidebar:
        api_key, model = render_sidebar()  # Returns API key and model name

    # --- Main area: inputs ---

    # Big text box for the job posting
    job_description = st.text_area(
        "Job Description", height=200, placeholder="Paste the job description here..."
    )

    # Optional: make certain keywords count more in ATS scoring
    st.markdown("**ATS keyword weights (JSON map, optional)**")
    weights_raw = st.text_area('e.g. {"python": 3, "pytorch": 2}', value="", height=100)

    # Three checkboxes in a row
    col1, col2, col3 = st.columns(3)
    use_github_live = col1.checkbox("GitHub live metrics (stars/forks)", value=False)
    use_llm_ats = col2.checkbox("Use OpenAI for ATS score", value=True)
    use_llm_project = col3.checkbox("Use OpenAI for Project score", value=True)

    gh_token = st.text_input("GitHub Token (optional)", value=_secret("GITHUB_TOKEN"), type="password")

    # Drag-and-drop area for resume files (can upload many at once)
    uploads = st.file_uploader(
        "Upload resumes (PDF, DOCX, TXT)",
        type=["pdf", "docx", "txt"],
        accept_multiple_files=True,
    )

    process = st.button("Process Resumes", type="primary")  # The big action button

    # --- When user clicks "Process Resumes" ---
    if process:
        # Validation: need both job description and at least one file
        if not job_description or not uploads:
            st.warning("Please add a Job Description and upload at least one resume.")
            return
        if not api_key:
            st.error("OpenAI API key is required.")
            return

        # Connect to OpenAI
        try:
            client = create_openai_client(api_key)
        except Exception as exc:
            st.error(f"Client init failed: {exc}")
            return

        # Bundle all checkbox settings into one object
        options = ProcessingOptions(
            use_llm_ats=use_llm_ats,
            use_llm_project=use_llm_project,
            use_github_live=use_github_live,
            github_token=gh_token,
            keyword_weights=_parse_weights(weights_raw),
        )

        results = []
        progress = st.progress(0)   # Progress bar (starts at 0%)
        status = st.empty()         # Empty box we'll fill with status text

        # Loop through each uploaded resume one by one
        for i, upload in enumerate(uploads, start=1):
            status.info(f"Processing {upload.name} ({i}/{len(uploads)})...")

            # Step A: Read the file → plain text
            text = extract_text_from_upload(upload)

            # Step B: Score it through the full pipeline
            breakdown = score_single_resume_safe(
                client, model, job_description, text, upload.name, options
            )

            # Step C: Convert report card → table row
            results.append(breakdown.to_display_row())

            # Update progress bar
            progress.progress(int(i * 100 / len(uploads)))

        status.empty()  # Clear the "Processing..." message

        # Turn list of rows into a sortable table, best candidates first
        df = pd.DataFrame(results).sort_values(by=["final_score", "llm_score"], ascending=False)

        # Save to session memory so results survive the next page refresh
        st.session_state["results_df"] = df
        st.session_state["job_description"] = job_description

    # --- Show results if we have them from this run OR a previous run ---
    if "results_df" in st.session_state and isinstance(st.session_state["results_df"], pd.DataFrame):
        jd = st.session_state.get("job_description", job_description)
        render_results(st.session_state["results_df"], api_key, model, jd)


if __name__ == "__main__":
    main()
