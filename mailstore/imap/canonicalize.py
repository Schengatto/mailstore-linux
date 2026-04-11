"""Canonicalize an .eml byte stream so equal-content messages produce equal hashes.

The original bytes are preserved on disk; canonicalization is used ONLY to compute
the deduplication hash. We strip headers that vary between deliveries (Received,
Return-Path, etc.) and normalize line endings to CRLF.
"""

from __future__ import annotations

import hashlib
import re

# Headers that vary between deliveries / forwards / mail-server hops.
_VOLATILE_HEADERS = {
    "received",
    "return-path",
    "delivered-to",
    "x-received",
    "x-original-to",
    "arc-authentication-results",
    "arc-message-signature",
    "arc-seal",
    "authentication-results",
    "x-spam-status",
    "x-spam-score",
    "x-spam-checker-version",
    "dkim-signature",  # body-bound but recomputed by relays
}

_HEADER_LINE_RE = re.compile(rb"^([!-9;-~]+):", re.MULTILINE)


def _split_headers_body(raw: bytes) -> tuple[bytes, bytes]:
    """Split raw message at the first blank line."""
    # Normalize CRLF first to make searching easier.
    norm = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    sep = norm.find(b"\n\n")
    if sep == -1:
        return norm, b""
    return norm[:sep], norm[sep + 2:]


def _parse_header_blocks(headers_blob: bytes) -> list[tuple[bytes, bytes]]:
    """Parse RFC 5322 headers, preserving folded continuation lines."""
    lines = headers_blob.split(b"\n")
    blocks: list[tuple[bytes, bytes]] = []
    current_name: bytes | None = None
    current_value: list[bytes] = []
    for line in lines:
        if line and line[:1] in (b" ", b"\t"):
            current_value.append(line)
        else:
            if current_name is not None:
                blocks.append((current_name, b"\n".join(current_value)))
            if b":" in line:
                name, _, rest = line.partition(b":")
                current_name = name
                current_value = [rest]
            else:
                current_name = None
                current_value = []
    if current_name is not None:
        blocks.append((current_name, b"\n".join(current_value)))
    return blocks


def canonicalize_eml(raw: bytes) -> bytes:
    """Return a canonical form of the email used only for hashing.

    Operations:
      1. Normalize line endings to CRLF.
      2. Drop volatile headers (Received:, Return-Path:, …).
      3. Sort remaining headers by lowercased name (stable for equal names).
      4. Trim trailing whitespace from header values.
      5. Preserve body bytes verbatim.
    """
    headers_blob, body = _split_headers_body(raw)
    blocks = _parse_header_blocks(headers_blob)

    kept: list[tuple[bytes, bytes]] = []
    for name, value in blocks:
        if name.strip().lower().decode("ascii", errors="replace") in _VOLATILE_HEADERS:
            continue
        kept.append((name.strip(), value.strip()))

    kept.sort(key=lambda nv: nv[0].lower())

    out = bytearray()
    for name, value in kept:
        out += name + b": " + value + b"\r\n"
    out += b"\r\n"
    out += body.replace(b"\n", b"\r\n")
    return bytes(out)


def content_hash(raw: bytes) -> str:
    """Return the sha256 hex of the canonicalized email."""
    return hashlib.sha256(canonicalize_eml(raw)).hexdigest()
