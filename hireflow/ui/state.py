"""
STREAMLIT MEMORY — remember things between button clicks.

Streamlit is weird: EVERY time you click a button, the ENTIRE script
runs again from line 1. Without memory, your data would vanish!

st.session_state = Streamlit's notebook where we write down:
  - API keys the user typed
  - HR interview details (date, time, location)
  - Email sender settings
  - Flags like "user clicked Generate Emails"

Like sticky notes on the fridge — survive every page refresh.
"""

from __future__ import annotations

import streamlit as st


def _secret(key: str, default: str = "") -> str:
    """
    Safely read a value from Streamlit secrets (hidden config file).
    Returns default if secrets file doesn't exist or key is missing.
    """
    try:
        return st.secrets.get(key, default) or default
    except Exception:
        return default


def init_session_state() -> None:
    """
    Set default values for everything we want to remember.

    Called once at the start of every page load.
    Only sets a value if it doesn't already exist (won't overwrite user input).
    """
    defaults = {
        "OPENAI_API_KEY": "",
        "hr_date": "",
        "hr_time": "",
        "hr_round": "",
        "hr_mode": "Online",
        "hr_location": "",
        "hr_extra": "",
        "hr_confirmed": False,       # "Lock HR details" checkbox
        "company_name": "",
        "job_role": "",
        "brevo_api_key": _secret("BREVO_API_KEY"),    # Pre-fill from secrets if available
        "sender_name": _secret("SENDER_NAME"),
        "sender_email": _secret("SENDER_EMAIL"),
        "sender_confirmed": False,   # "Lock sender details" checkbox
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def set_flag(name: str, value: bool = True) -> None:
    """
    Set a True/False flag in session memory.

    Used by buttons: when user clicks "Generate Emails",
    we set flag_gen_selected = True so the next rerun knows to generate.
    """
    st.session_state[name] = value
