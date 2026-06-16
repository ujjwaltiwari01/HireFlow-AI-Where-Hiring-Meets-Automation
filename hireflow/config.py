"""
SETTINGS & SECRETS file.

Like the key ring for a house:
- Where do we find the OpenAI API key? (password to use ChatGPT)
- What AI model do we use by default?

We keep ALL secret-key logic here so other files don't get messy.
"""

from __future__ import annotations

import os  # os = talk to your computer (read environment variables)
from pathlib import Path  # Path = easy way to work with file/folder paths

from dotenv import load_dotenv  # Reads a .env file that stores secret keys
from openai import OpenAI  # The official library to talk to OpenAI (ChatGPT)

# Which ChatGPT model to use if the user doesn't pick one
# "gpt-4o-mini" = cheaper, faster, good enough for our task
DEFAULT_MODEL = "gpt-4o-mini"


def load_openai_api_key(session_key: str = "") -> str:
    """
    Find the OpenAI API key from many possible places.

    Why so many places? Users might store their key differently:
    1. Typed it in the website sidebar (session_key)
    2. Saved it as an environment variable on their computer
    3. Saved it in Streamlit secrets (for cloud deploy)
    4. Saved it in a .env file in the project folder

    We try each place, one by one, until we find a key.
    Like looking for your house key: pocket → bag → drawer → under the mat.
    """
    # Place 1: User typed key in the sidebar this session
    api_key = (session_key or "").strip()  # .strip() removes extra spaces
    if api_key:
        return api_key

    # Place 2: Environment variable (set on the computer)
    api_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    if api_key:
        return api_key

    # Place 3: Streamlit secrets (hidden config file for deployed apps)
    try:
        import streamlit as st

        api_key = (st.secrets.get("OPENAI_API_KEY", "") or "").strip()
        if api_key:
            return api_key
    except Exception:
        pass  # If secrets don't exist, just keep looking

    # Place 4: .env file next to the project
    root = Path(__file__).resolve().parent.parent  # Go up to project folder
    env_path = root / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)
        api_key = (os.getenv("OPENAI_API_KEY") or "").strip()
        if api_key:
            return api_key

    # Last try: default dotenv search
    load_dotenv(override=False)
    return (os.getenv("OPENAI_API_KEY") or "").strip()


def create_openai_client(api_key: str) -> OpenAI:
    """
    Create a connection object to talk to OpenAI.

    Analogy: api_key is your ticket. OpenAI() is the phone you use to call ChatGPT.
    Without a ticket (key), you can't make the call — so we raise an error.
    """
    if not api_key:
        raise ValueError("Missing OPENAI_API_KEY. Set it in .env, Streamlit secrets, or the sidebar.")
    return OpenAI(api_key=api_key)
