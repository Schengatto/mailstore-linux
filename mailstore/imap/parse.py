"""Parse a raw .eml byte stream into a structured ParsedMessage."""

from __future__ import annotations

from dataclasses import dataclass, field
from email import message_from_bytes
from email.header import decode_header, make_header
from email.message import Message
from email.utils import getaddresses, parsedate_to_datetime


@dataclass
class ParsedAttachment:
    filename: str
    content_type: str
    payload: bytes


@dataclass
class ParsedMessage:
    subject: str | None
    from_addr: str | None
    to_addrs: list[str]
    cc_addrs: list[str]
    date_sent: int | None
    message_id: str | None
    body_text: str
    body_html: str | None
    has_attachments: bool
    attachments: list[ParsedAttachment] = field(default_factory=list)
    cid_map: dict[str, tuple[str, bytes]] = field(default_factory=dict)


def _decode_header(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _addr_list(value: str | None) -> list[str]:
    if not value:
        return []
    return [
        addr for _name, addr in getaddresses([value]) if addr
    ]


def _decode_payload(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if not isinstance(payload, bytes):
        return ""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except LookupError:
        return payload.decode("utf-8", errors="replace")


def parse_message(raw: bytes) -> ParsedMessage:
    msg = message_from_bytes(raw)

    body_text_parts: list[str] = []
    body_html: str | None = None
    attachments: list[ParsedAttachment] = []
    cid_map: dict[str, tuple[str, bytes]] = {}

    if msg.is_multipart():
        for part in msg.walk():
            cdisp = (part.get("Content-Disposition") or "").lower()
            ctype = part.get_content_type()
            if part.is_multipart():
                continue

            # Collect inline images referenced by Content-ID.
            content_id = part.get("Content-ID")
            if content_id and ctype.startswith("image/"):
                cid = content_id.strip("<>")
                raw_payload = part.get_payload(decode=True)
                if isinstance(raw_payload, bytes):
                    cid_map[cid] = (ctype, raw_payload)

            if "attachment" in cdisp or part.get_filename():
                fname = _decode_header(part.get_filename()) or "unnamed"
                raw_payload = part.get_payload(decode=True)
                payload = raw_payload if isinstance(raw_payload, bytes) else b""
                attachments.append(
                    ParsedAttachment(filename=fname, content_type=ctype, payload=payload)
                )
                continue
            if ctype == "text/plain":
                body_text_parts.append(_decode_payload(part))
            elif ctype == "text/html" and body_html is None:
                body_html = _decode_payload(part)
    else:
        ctype = msg.get_content_type()
        if ctype == "text/plain":
            body_text_parts.append(_decode_payload(msg))
        elif ctype == "text/html":
            body_html = _decode_payload(msg)

    date_sent: int | None = None
    if msg.get("Date"):
        try:
            dt = parsedate_to_datetime(msg["Date"])
            date_sent = int(dt.timestamp())
        except (TypeError, ValueError):
            date_sent = None

    return ParsedMessage(
        subject=_decode_header(msg.get("Subject")),
        from_addr=_decode_header(msg.get("From")),
        to_addrs=_addr_list(msg.get("To")),
        cc_addrs=_addr_list(msg.get("Cc")),
        date_sent=date_sent,
        message_id=msg.get("Message-ID"),
        body_text="\n".join(body_text_parts),
        body_html=body_html,
        has_attachments=len(attachments) > 0,
        attachments=attachments,
        cid_map=cid_map,
    )
