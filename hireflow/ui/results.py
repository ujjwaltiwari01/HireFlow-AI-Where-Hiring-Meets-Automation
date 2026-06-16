"""
RESULTS PAGE — show scores, split selected/rejected, send emails.

After resumes are scored, this file handles everything the user sees next:
  1. Table of all candidates with scores
  2. Cutoff slider (e.g. score >= 60 = selected)
  3. Split into Selected vs Rejected tables
  4. Generate preview emails with ChatGPT
  5. Actually send emails through Brevo
  6. Download results as CSV file
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from openai import OpenAI

from hireflow.config import create_openai_client
from hireflow.integrations.brevo import send_email
from hireflow.llm.client import generate_interview_email
from hireflow.ui.state import set_flag


# CSS styling to make email preview cards look nice in the browser
EMAIL_CARD_CSS = """
<style>
.hf-card{border:1px solid rgba(255,255,255,0.1);border-radius:12px;padding:16px;margin:10px 0;background:rgba(255,255,255,0.03)}
.hf-card h4{margin:0 0 8px 0}
.hf-tag{display:inline-block;padding:2px 8px;border-radius:999px;background:#1f6feb33;color:#9ecbff;font-size:12px;margin-left:8px}
.hf-meta{color:#9aa4ad;font-size:12px;margin-bottom:8px}
</style>
"""


def _hr_context() -> dict[str, str]:
    """
    Collect all HR form fields from session memory into one dictionary.

    This dict gets passed to ChatGPT when writing emails, so it knows
    the company name, interview date, location, etc.
    """
    return {
        "company_name": st.session_state.get("company_name", ""),
        "job_role": st.session_state.get("job_role", ""),
        "hr_round": st.session_state.get("hr_round", ""),
        "hr_date": st.session_state.get("hr_date", ""),
        "hr_time": st.session_state.get("hr_time", ""),
        "hr_mode": st.session_state.get("hr_mode", ""),
        "hr_location": st.session_state.get("hr_location", ""),
        "hr_extra": st.session_state.get("hr_extra", ""),
    }


def _sender_ready() -> bool:
    """
    Check if the user filled in all Brevo email sender fields.
    Returns True only if API key + name + email are all set.
    """
    return all([
        bool(st.session_state.get("brevo_api_key")),
        bool(st.session_state.get("sender_name")),
        bool(st.session_state.get("sender_email")),
    ])


def render_results(df: pd.DataFrame, api_key: str, model: str, job_description: str) -> None:
    """
    Main function: display the results table and all email buttons.

    df = pandas table with all scored candidates (one row per person)
    """

    st.markdown("---")
    st.subheader("Candidates (Overall)")

    # User picks a cutoff score — anyone >= cutoff is "Selected"
    cutoff = st.number_input(
        "Cutoff score (>= selected)", min_value=0.0, max_value=100.0, value=60.0, step=0.5
    )

    # Split the table into two: selected and rejected
    selected_df = df[df["final_score"] >= cutoff].reset_index(drop=True)
    rejected_df = df[df["final_score"] < cutoff].reset_index(drop=True)

    # Show three summary numbers at the top
    m1, m2, m3 = st.columns(3)
    m1.metric("Total", len(df))
    m2.metric("Selected", len(selected_df))
    m3.metric("Deselected", len(rejected_df))

    # Full table + CSV download button
    st.dataframe(df, use_container_width=True)
    st.download_button(
        "Download All (CSV)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="all_candidates.csv",
        mime="text/csv",
    )

    # --- Side-by-side: Selected vs Rejected ---
    st.markdown("---")
    st.subheader("Selection Split")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Selected Candidates**")
        cols = ["name", "email", "final_score", "ats_score", "project_score", "llm_score"]
        st.dataframe(selected_df[cols], use_container_width=True)
    with c2:
        st.markdown("**Deselected Candidates**")
        st.dataframe(rejected_df[cols], use_container_width=True)

    # --- Email section ---
    st.markdown("---")
    st.subheader("Email Outreach")
    st.markdown(EMAIL_CARD_CSS, unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    # on_click=set_flag means: when clicked, save a flag in session memory
    col1.button("Generate for Selected", key="btn_gen_selected", on_click=set_flag, args=("flag_gen_selected", True))
    col2.button("Generate for Deselected", key="btn_gen_rejected", on_click=set_flag, args=("flag_gen_rejected", True))

    # If user clicked a Generate button, write preview emails
    if st.session_state.get("flag_gen_selected") or st.session_state.get("flag_gen_rejected"):
        try:
            client = create_openai_client(api_key)
        except Exception as exc:
            st.error(f"OpenAI init failed: {exc}")
            return

        hr = _hr_context()

        if st.session_state.get("flag_gen_selected"):
            st.markdown("**Preview: Selected Emails**")
            for _, row in selected_df.iterrows():  # Loop through each selected candidate
                msg = generate_interview_email(
                    client, model, "selected",
                    row.get("name", "") or "Candidate",
                    row.get("email", ""),
                    job_description,
                    row.get("resume_text", ""),  # Used to personalize the email
                    hr,
                )
                # Show email as a styled card in the browser
                st.markdown(
                    f"<div class='hf-card'><h4>{msg['subject']} "
                    f"<span class='hf-tag'>Selected</span></h4>"
                    f"<div class='hf-meta'>To: {row.get('email', '')}</div>{msg['html']}</div>",
                    unsafe_allow_html=True,
                )

        if st.session_state.get("flag_gen_rejected"):
            st.markdown("**Preview: Deselected Emails**")
            for _, row in rejected_df.iterrows():
                msg = generate_interview_email(
                    client, model, "rejected",
                    row.get("name", "") or "Candidate",
                    row.get("email", ""),
                    job_description,
                    row.get("resume_text", ""),
                    hr,
                )
                st.markdown(
                    f"<div class='hf-card'><h4>{msg['subject']} "
                    f"<span class='hf-tag'>Not Selected</span></h4>"
                    f"<div class='hf-meta'>To: {row.get('email', '')}</div>{msg['html']}</div>",
                    unsafe_allow_html=True,
                )

    # Send buttons (disabled until Brevo credentials are filled in)
    sender_ok = _sender_ready()
    st.button(
        "Send to Selected", key="btn_send_selected",
        disabled=not sender_ok, on_click=set_flag, args=("flag_send_selected", True),
    )
    st.button(
        "Send to Deselected", key="btn_send_rejected",
        disabled=not sender_ok, on_click=set_flag, args=("flag_send_rejected", True),
    )

    if st.session_state.get("flag_send_selected") or st.session_state.get("flag_send_rejected"):
        _send_emails(api_key, model, job_description, selected_df, rejected_df)


def _send_emails(
    api_key: str,
    model: str,
    job_description: str,
    selected_df: pd.DataFrame,
    rejected_df: pd.DataFrame,
) -> None:
    """
    Actually send emails to candidates via Brevo.

    For each person: generate email with ChatGPT → send with Brevo → log result.
    """
    try:
        client = create_openai_client(api_key)
    except Exception as exc:
        st.error(f"OpenAI init failed: {exc}")
        return

    hr = _hr_context()
    brevo_key = st.session_state.get("brevo_api_key", "")
    sender_name = st.session_state.get("sender_name", "")
    sender_email = st.session_state.get("sender_email", "")
    logs: list[dict] = st.session_state.get("send_logs", [])  # Keep history of sends

    # Build list of (status, dataframe) pairs to process
    batches = []
    if st.session_state.get("flag_send_selected"):
        batches.append(("selected", selected_df))
    if st.session_state.get("flag_send_rejected"):
        batches.append(("rejected", rejected_df))

    for status, frame in batches:
        for _, row in frame.iterrows():
            name = row.get("name", "") or "Candidate"
            email = row.get("email", "")

            # Step 1: ChatGPT writes the email
            msg = generate_interview_email(
                client, model, status, name, email, job_description,
                row.get("resume_text", ""), hr,
            )

            # Step 2: Brevo sends it (skip if no email address)
            result = send_email(
                brevo_key, sender_name, sender_email,
                msg["to"], msg["subject"], msg["html"],
            ) if msg["to"] else {"ok": False, "error": "Missing recipient"}

            # Step 3: Log whether it worked
            logs.append({
                "to": msg["to"],
                "subject": msg["subject"],
                "ok": result.get("ok"),
                "info": result.get("response") or result.get("error"),
            })
            if result.get("ok"):
                st.success(f"Sent to {name} <{email}>")

    st.session_state["send_logs"] = logs
    if logs:
        st.success(f"Emails sent: {sum(1 for x in logs if x.get('ok'))}/{len(logs)}")
        st.subheader("Send Log")
        st.write(pd.DataFrame(logs))
