"""Extract searchable plain text from common attachment types.

Failure-safe: any extractor that throws returns empty string and logs a warning.
"""

from __future__ import annotations

import io
import logging
import re

import chardet

_log = logging.getLogger(__name__)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _extract_txt(payload: bytes) -> str:
    detection = chardet.detect(payload)
    encoding = detection.get("encoding") or "utf-8"
    try:
        return payload.decode(encoding, errors="replace")
    except LookupError:
        return payload.decode("utf-8", errors="replace")


def _extract_html(payload: bytes) -> str:
    text = _extract_txt(payload)
    text = _HTML_TAG_RE.sub(" ", text)
    return _WS_RE.sub(" ", text).strip()


def _extract_pdf(payload: bytes) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(payload))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as e:
        _log.warning("pdf extraction failed: %s", e)
        return ""


def _extract_docx(payload: bytes) -> str:
    try:
        import docx

        d = docx.Document(io.BytesIO(payload))
        return "\n".join(p.text for p in d.paragraphs)
    except Exception as e:
        _log.warning("docx extraction failed: %s", e)
        return ""


def extract_attachment_text(filename: str, content_type: str, payload: bytes) -> str:
    """Return plain searchable text from an attachment, or '' on failure."""
    ct = (content_type or "").lower()
    fname = (filename or "").lower()
    if ct.startswith("text/plain") or fname.endswith(".txt"):
        return _extract_txt(payload)
    if ct.startswith("text/html") or fname.endswith(".html") or fname.endswith(".htm"):
        return _extract_html(payload)
    if ct == "application/pdf" or fname.endswith(".pdf"):
        return _extract_pdf(payload)
    if (
        ct == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        or fname.endswith(".docx")
    ):
        return _extract_docx(payload)
    return ""
