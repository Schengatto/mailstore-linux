"""IMAP modified UTF-7 (RFC 3501 §5.1.3) encode/decode for folder names."""

from __future__ import annotations

import base64


def encode_mutf7(s: str) -> str:
    """Encode a Python str to IMAP modified-UTF-7."""
    out: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            joined = "".join(buf)
            encoded = base64.b64encode(joined.encode("utf-16-be")).decode("ascii")
            encoded = encoded.rstrip("=").replace("/", ",")
            out.append("&" + encoded + "-")
            buf.clear()

    for ch in s:
        code = ord(ch)
        if 0x20 <= code <= 0x7E:
            flush()
            if ch == "&":
                out.append("&-")
            else:
                out.append(ch)
        else:
            buf.append(ch)
    flush()
    return "".join(out)


def decode_mutf7(s: str) -> str:
    """Decode an IMAP modified-UTF-7 string to Python str."""
    out: list[str] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "&":
            j = s.find("-", i + 1)
            if j == -1:
                # Malformed; treat the rest as literal
                out.append(s[i:])
                break
            chunk = s[i + 1 : j]
            if chunk == "":
                out.append("&")
            else:
                padded = chunk.replace(",", "/")
                padded += "=" * (-len(padded) % 4)
                decoded = base64.b64decode(padded).decode("utf-16-be")
                out.append(decoded)
            i = j + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)
