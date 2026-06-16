"""
FIND EMAIL ADDRESSES in resume text.

Why do we need a whole file for this?

When you read a PDF, emails often get BROKEN:
  Real email:     john@gmail.com
  PDF extraction: j ohn @ g mail . com   ← spaces everywhere!

ChatGPT might also miss emails. So we use REGEX (pattern matching)
to find and fix emails ourselves. Free, fast, reliable.

Regex = a recipe for finding text patterns.
Like telling a robot: "Find anything that looks like name@something.com"
"""

from __future__ import annotations

import re  # Python's built-in "regular expression" (pattern matching) library

# Pattern that matches most email addresses
EMAIL_PATTERN = r"[a-z0-9._%+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)+"

# Characters allowed BEFORE the @ sign in an email
VALID_LOCAL_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._%+-")


def _normalize_for_email(text: str) -> str:
    """
    Clean up messy PDF text BEFORE we search for emails.

    The underscore _ at the start means "private helper" — only used inside this file.

    Fixes:
    - Removes invisible weird characters PDFs sometimes insert
    - Removes spaces around @ and .
    - Fixes ".co m" → ".com", ".ac in" → ".ac.in"
    """
    text = (
        text.replace("\u200b", "")  # Zero-width space (invisible!)
        .replace("\u200c", "")
        .replace("\u200d", "")
        .replace("\ufeff", "")
        .replace("\u00ad", "")  # Soft hyphen
    )
    text = re.sub(r"[\r\n]+", " ", text)       # Newlines → space
    text = re.sub(r"\s*@\s*", "@", text)       # " @ " → "@"
    text = re.sub(r"\s*\.\s*", ".", text)     # " . " → "."
    text = re.sub(r"(\.co)\s+(m)\b", r"\1\2", text, flags=re.I)      # .co m → .com
    text = re.sub(r"(\.ac)\s+(\.in|in)\b", r"\1\2", text, flags=re.I)  # .ac in → .ac.in
    return text


def extract_emails(text: str) -> list[str]:
    """
    Find ALL email addresses in the text.

    Returns a list like: ["john@gmail.com", "john.doe@company.com"]
    """
    if not text:
        return []

    norm = _normalize_for_email(text)
    emails: list[str] = []
    base = re.compile(EMAIL_PATTERN, re.I)  # re.I = ignore uppercase/lowercase

    # Pass 1: strict pattern matching
    for match in base.finditer(norm):
        start, end = match.span()
        # Sometimes PDF cuts off the START of an email. Try expanding left up to 12 chars.
        i, expanded = start - 1, 0
        while i >= 0 and norm[i] in VALID_LOCAL_CHARS and expanded < 12:
            i -= 1
            expanded += 1
        candidate = norm[i + 1 : end]
        emails.append(candidate if re.fullmatch(EMAIL_PATTERN, candidate, re.I) else match.group(0))

    # Pass 2: relaxed pattern — allows spaces INSIDE the email, then removes them
    relaxed = re.compile(
        r"([a-z0-9._%+\-](?:\s?[a-z0-9._%+\-]){2,})\s*@\s*"
        r"([a-z0-9\-](?:\s?[a-z0-9\-])*(?:\s*\.\s*[a-z0-9\-]+)+)",
        re.I,
    )
    for match in relaxed.finditer(norm):
        local = re.sub(r"\s+", "", match.group(1))   # Remove spaces from part before @
        domain = re.sub(r"\s+", "", match.group(2))  # Remove spaces from part after @
        candidate = f"{local}@{domain}"
        if re.fullmatch(EMAIL_PATTERN, candidate, re.I):
            emails.append(candidate)

    # Remove duplicates where one email is a broken suffix of another
    # e.g. keep "john@gmail.com", drop "ail.com"
    kept: list[str] = []
    for i, email in enumerate(emails):
        lower = email.lower()
        if any(
            j != i and emails[j].lower().endswith(lower) and 1 <= len(emails[j]) - len(email) <= 3
            for j in range(len(emails))
        ):
            continue
        kept.append(email)

    # Remove exact duplicates, keep first occurrence
    seen: set[str] = set()
    ordered: list[str] = []
    for email in kept:
        key = email.lower()
        if key not in seen:
            seen.add(key)
            ordered.append(email)
    return ordered


def select_best_email(emails: list[str]) -> str:
    """
    If we found multiple emails, pick the BEST one.

    Rules:
    1. Prefer college emails (.ac.in, .edu) — usually the real personal email
    2. Prefer longer emails — short ones might be truncated/broken
    """
    if not emails:
        return ""

    domain_priority = [".ac.in", ".edu", ".edu.in"]

    def rank(email: str) -> tuple[int, int]:
        lower = email.lower()
        priority = 10  # 10 = worst priority
        for idx, domain in enumerate(domain_priority):
            if lower.endswith(domain):
                priority = idx  # 0 = best
                break
        return priority, -len(email)  # -len = longer email ranks higher

    return sorted(emails, key=rank)[0]
