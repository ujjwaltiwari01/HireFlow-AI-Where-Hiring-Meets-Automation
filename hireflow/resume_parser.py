"""
READ RESUMES — turn files into plain text.

Resumes come as PDF, Word (.docx), or .txt files.
Computers store files as bytes (0s and 1s). Our brain (AI) needs WORDS.

This file is like a translator:
  PDF bytes  →  "John Doe, Python developer..."
  Word bytes →  "John Doe, Python developer..."
  Text bytes →  "John Doe, Python developer..."
"""

from __future__ import annotations

import io  # Lets us treat bytes in memory like a file
import tempfile  # Creates a temporary file on disk (needed for Word files)

import chardet  # Guesses text encoding (UTF-8? Latin-1?) for .txt files
import docx2txt  # Library that reads Word documents
from PyPDF2 import PdfReader  # Basic PDF reader (backup plan)

# PyMuPDF (also called "fitz") is a BETTER PDF reader.
# We try to import it. If it's not installed, fitz = None and we use PyPDF2 only.
try:
    import fitz  # PyMuPDF — optional, better PDF extraction
except ImportError:
    fitz = None


def read_pdf(file_bytes: bytes) -> str:
    """
    Read a PDF file and return all the text inside.

    bytes = raw file data (the actual 0s and 1s from the uploaded file)

    Strategy: try the good reader first (PyMuPDF), then the basic one (PyPDF2).
    Like trying reading glasses first, then a magnifying glass.
    """
    if fitz is not None:
        try:
            pages: list[str] = []
            # Open PDF from memory (no need to save to disk)
            with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                for page in doc:
                    pages.append(page.get_text("text"))  # Grab text from each page
            text = "\n".join(pages).strip()
            if text:
                return text
        except Exception:
            pass  # If PyMuPDF fails, fall through to PyPDF2

    # Backup: PyPDF2
    reader = PdfReader(io.BytesIO(file_bytes))
    return "\n".join(page.extract_text() or "" for page in reader.pages).strip()


def read_docx(file_bytes: bytes) -> str:
    """
    Read a Word (.docx) file.

    docx2txt needs a real file path on disk, so we:
    1. Save bytes to a temp file
    2. Read it
    3. Temp file auto-deletes when we're done
    """
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=True) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        return (docx2txt.process(tmp.name) or "").strip()


def read_txt(file_bytes: bytes) -> str:
    """
    Read a plain .txt file.

    Problem: text files can be saved in different "languages" (encodings).
    chardet detects which encoding, then we decode bytes → string.
    """
    encoding = chardet.detect(file_bytes).get("encoding") or "utf-8"
    try:
        return file_bytes.decode(encoding, errors="ignore").strip()
    except Exception:
        return file_bytes.decode("utf-8", errors="ignore").strip()


def extract_text_from_upload(upload) -> str:
    """
    Main function the UI calls.

    upload = a file the user dragged into Streamlit.
    We look at the filename ending (.pdf, .docx, .txt) and call the right reader.

    Like a mail sorter: "This is a PDF → PDF machine. This is Word → Word machine."
    """
    content = upload.read()  # Read all bytes from uploaded file
    name = upload.name.lower()  # e.g. "resume.PDF" → "resume.pdf"
    if name.endswith(".pdf"):
        return read_pdf(content)
    if name.endswith(".docx"):
        return read_docx(content)
    return read_txt(content)
