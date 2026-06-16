"""
BREVO EMAIL SENDER — actually sends emails to candidates.

Brevo (used to be called Sendinblue) is an email service.
You give it: who sends, who receives, subject, HTML body.
It delivers the email to the candidate's inbox.

We use requests to POST (send) data to Brevo's API over the internet.
Like putting a letter in a mailbox, but digital.
"""

from __future__ import annotations

import json
from typing import Any

import requests


def send_email(
    api_key: str,
    sender_name: str,
    sender_email: str,
    to_email: str,
    subject: str,
    html: str,
) -> dict[str, Any]:
    """
    Send one email through Brevo.

    Returns {"ok": True, "response": {...}} if success
    Returns {"ok": False, "error": "..."} if something missing or failed
    """
    # Check we have everything we need before trying to send
    if not all([api_key, sender_name, sender_email, to_email, subject, html]):
        return {"ok": False, "error": "Missing sender, recipient, or content."}

    # The "envelope" — what Brevo expects
    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html,  # Email body in HTML format (supports bold, links, etc.)
    }
    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "api-key": api_key,  # Brevo password
    }
    try:
        response = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers=headers,
            data=json.dumps(payload),  # Convert Python dict to JSON string
            timeout=20,
        )
        if response.status_code in (200, 201, 202):  # Any of these = email accepted
            return {"ok": True, "response": response.json() if response.text else {}}
        return {"ok": False, "error": f"HTTP {response.status_code}: {response.text[:200]}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
