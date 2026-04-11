"""Read-only IMAP client wrapper.

This class is intentionally minimal: it only exposes operations needed by the
sync service, and it has no methods that would modify server state. There is no
delete(), no store(), no expunge(). EXAMINE (read-only SELECT) is used so the
server does not mark messages as seen during the sync.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from typing import Any

from .mutf7 import decode_mutf7


@dataclass
class DiscoveredFolder:
    path: str          # decoded from mutf-7, normalized to '/'
    delimiter: str     # original IMAP delimiter
    raw_name: str      # original encoded name (for re-issuing EXAMINE)


@dataclass
class FolderState:
    uidvalidity: int
    uidnext: int
    exists: int


@dataclass
class FetchedMessage:
    uid: int
    raw: bytes
    flags: list[str]


class ImapClient:
    """Read-only IMAP client. Wraps an imaplib.IMAP4_SSL or a fake."""

    # `_imap` is typed Any because we must accept both imaplib.IMAP4[_SSL] and
    # our in-memory fake (tests/fakes/fake_imap.py). The real imaplib classes
    # have subtly different return types across overloads, so we cast at the
    # call sites where it matters.
    def __init__(self, imap: Any) -> None:
        self._imap: Any = imap

    @classmethod
    def connect(cls, host: str, port: int, use_ssl: bool) -> ImapClient:
        import imaplib

        imap: Any = (
            imaplib.IMAP4_SSL(host, port) if use_ssl else imaplib.IMAP4(host, port)
        )
        return cls(imap)

    @classmethod
    def from_existing(cls, imap: Any) -> ImapClient:
        return cls(imap)

    # ----- session -----

    def login(self, username: str, password: str) -> None:
        status, _ = self._imap.login(username, password)
        if status != "OK":
            raise RuntimeError(f"IMAP login failed: {status}")

    def logout(self) -> None:
        with contextlib.suppress(Exception):
            self._imap.logout()

    # ----- folders -----

    def list_folders(self) -> list[DiscoveredFolder]:
        status, data = self._imap.list()
        if status != "OK":
            raise RuntimeError(f"IMAP LIST failed: {status}")
        out: list[DiscoveredFolder] = []
        for raw_line in data:
            if raw_line is None:
                continue
            line = raw_line.decode("ascii", errors="replace")
            # Format: (flags) "delimiter" "name"
            parts = line.rsplit('"', 4)
            if len(parts) < 5:
                continue
            delimiter = parts[1]
            raw_name = parts[3]
            decoded = decode_mutf7(raw_name).replace(delimiter, "/")
            out.append(
                DiscoveredFolder(path=decoded, delimiter=delimiter, raw_name=raw_name)
            )
        return out

    def examine_folder(self, mailbox: str) -> FolderState:
        status, data = self._imap.examine(mailbox)
        if status != "OK":
            raise RuntimeError(f"IMAP EXAMINE {mailbox} failed: {status}")
        exists = int(data[0]) if data and data[0] else 0
        _, uidv = self._imap.response("UIDVALIDITY")
        _, uidn = self._imap.response("UIDNEXT")
        return FolderState(
            uidvalidity=int(uidv[0]) if uidv and uidv[0] else 0,
            uidnext=int(uidn[0]) if uidn and uidn[0] else 1,
            exists=exists,
        )

    # ----- search + fetch -----

    def search_uids_chunked(
        self,
        low: int,
        high: int | None,
        chunk_size: int = 5000,
    ) -> list[int]:
        """Yield UIDs in [low..high] (inclusive). high=None means open-ended."""
        out: list[int] = []
        cursor = low
        while True:
            stop = cursor + chunk_size - 1
            if high is not None and stop > high:
                stop = high
            spec = f"{cursor}:{stop if high is not None else '*'}"
            status, data = self._imap.uid("SEARCH", "UID", spec)
            if status != "OK":
                raise RuntimeError(f"IMAP UID SEARCH failed: {status}")
            blob = b" ".join(d for d in data if isinstance(d, bytes))
            chunk = [int(t) for t in blob.split() if t.strip().isdigit()]
            if not chunk:
                break
            out.extend(chunk)
            if high is not None and stop >= high:
                break
            new_cursor = max(chunk) + 1
            if new_cursor <= cursor:
                break
            cursor = new_cursor
            if high is None and len(chunk) < chunk_size:
                # Tail reached.
                break
        # Deduplicate while preserving order.
        seen: set[int] = set()
        uniq: list[int] = []
        for u in out:
            if u not in seen:
                seen.add(u)
                uniq.append(u)
        return uniq

    def fetch_message(self, uid: int) -> FetchedMessage:
        status, data = self._imap.uid("FETCH", str(uid), "(UID FLAGS BODY.PEEK[])")
        if status != "OK":
            raise RuntimeError(f"IMAP UID FETCH {uid} failed: {status}")
        # data is a list with alternating (header_bytes, raw_bytes) tuples and b')' markers
        for item in data:
            if isinstance(item, tuple) and len(item) == 2:
                header, raw = item
                flags = self._parse_flags(header)
                return FetchedMessage(uid=uid, raw=raw, flags=flags)
        raise RuntimeError(f"IMAP FETCH returned no body for uid={uid}")

    @staticmethod
    def _parse_flags(header: bytes) -> list[str]:
        text = header.decode("ascii", errors="replace")
        # Format excerpt: "... FLAGS (\Seen \Flagged) BODY[] {NNN}"
        i = text.find("FLAGS (")
        if i == -1:
            return []
        j = text.find(")", i)
        if j == -1:
            return []
        return [tok for tok in text[i + 7 : j].split() if tok]
