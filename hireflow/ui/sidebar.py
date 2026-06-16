"""
LEFT SIDEBAR of the website — settings panel.

Everything the user configures lives here:
  - Which ChatGPT model to use
  - OpenAI API key
  - HR interview details (company, date, time, location)
  - Email sender settings (Brevo key, sender name/email)

This file ONLY draws the sidebar. It doesn't score resumes.
"""

from __future__ import annotations

import streamlit as st

from hireflow.config import DEFAULT_MODEL, load_openai_api_key


def render_sidebar() -> tuple[str, str]:
    """
    Draw the entire left sidebar and return (api_key, model_name).

    The main app needs these two values to call ChatGPT later.
    """
    st.header("Settings")

    # Which AI model to use (user can change from default gpt-4o-mini)
    model = st.text_input("Model name", value=DEFAULT_MODEL, help="OpenAI model identifier")

    # Try to find API key from all possible sources
    api_key = load_openai_api_key(st.session_state.get("OPENAI_API_KEY", ""))
    if not api_key:
        st.info("No OPENAI_API_KEY found. Enter one below to use for this session.")

    # Password-style input so the key isn't visible on screen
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
        st.error("Missing OPENAI_API_KEY. Set it in .env or enter above.")

    st.markdown("---")  # Horizontal line separator

    # --- HR Interview Details (collapsible section) ---
    with st.expander("HR Interview Details", expanded=True):
        st.checkbox("Lock HR details", key="hr_confirmed")
        disabled = st.session_state.get("hr_confirmed", False)  # Lock = can't edit
        st.text_input("Company Name", key="company_name", disabled=disabled, placeholder="e.g., HireFlow AI")
        st.text_input("Job Role / Position", key="job_role", disabled=disabled, placeholder="e.g., ML Engineer")
        st.text_input("Interview Date (e.g., 2025-11-05)", key="hr_date", disabled=disabled)
        st.text_input("Interview Time (e.g., 3:00 PM IST)", key="hr_time", disabled=disabled)
        st.text_input("Round (e.g., Technical/HR/Round 1)", key="hr_round", disabled=disabled)
        st.selectbox("Mode", ["Online", "Onsite"], key="hr_mode", disabled=disabled)
        st.text_input("Location / Meeting Link", key="hr_location", disabled=disabled)
        st.text_area("Additional Instructions (optional)", key="hr_extra", height=80, disabled=disabled)
        # Show a summary of what's saved
        st.caption(
            f"Saved: {st.session_state.get('job_role', '')} @ {st.session_state.get('company_name', '')} | "
            f"{st.session_state.get('hr_round', '')} | {st.session_state.get('hr_date', '')} "
            f"{st.session_state.get('hr_time', '')} | {st.session_state.get('hr_mode', '')} | "
            f"{st.session_state.get('hr_location', '')}"
        )

    # --- Email Sender Settings (Brevo) ---
    with st.expander("Email Sender (Brevo)", expanded=True):
        st.checkbox("Lock sender details", key="sender_confirmed")
        sender_disabled = st.session_state.get("sender_confirmed", False)
        st.text_input("Brevo API Key", key="brevo_api_key", type="password", disabled=sender_disabled)
        st.text_input("Sender Name", key="sender_name", disabled=sender_disabled)
        st.text_input("Sender Email", key="sender_email", disabled=sender_disabled)
        st.caption(
            f"Sender: {st.session_state.get('sender_name', '')} "
            f"<{st.session_state.get('sender_email', '')}> "
            f"(key: {'set' if st.session_state.get('brevo_api_key') else 'missing'})"
        )

    return api_key, model
