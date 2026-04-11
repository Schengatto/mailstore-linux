"""In-memory fake IMAP server backing the test suite.

We do NOT spin up a real socket. Instead we provide a class that implements the
same interface our ImapClient consumes from imaplib.IMAP4_SSL: connect/login,
LIST, EXAMINE, UID SEARCH, UID FETCH, LOGOUT.

Tests instantiate FakeImap(folders={...}) and inject it into ImapClient via a
factory hook.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FakeMessage:
    uid: int
    raw: bytes
    flags: list[str] = field(default_factory=list)


@dataclass
class FakeFolder:
    name: str
    delimiter: str = "/"
    uidvalidity: int = 1
    messages: list[FakeMessage] = field(default_factory=list)
    # If True, LIST emits this name as an unquoted atom (Courier-IMAP style,
    # used by Tiscali). Otherwise it is emitted as a quoted string.
    quote_name: bool = True

    @property
    def uidnext(self) -> int:
        return (max((m.uid for m in self.messages), default=0)) + 1


class FakeImap:
    """Implements the subset of imaplib.IMAP4 our ImapClient relies on."""

    def __init__(self, folders: dict[str, FakeFolder]) -> None:
        self.folders = folders
        self._selected: FakeFolder | None = None
        self.logged_in = False
        self.commands: list[str] = []  # log for assertions

    # ----- connection lifecycle -----

    def login(self, user: str, password: str) -> tuple[str, list[bytes]]:
        self.commands.append(f"LOGIN {user}")
        if password == "wrong":
            raise RuntimeError("LOGIN failed")
        self.logged_in = True
        return "OK", [b"LOGIN completed"]

    def logout(self) -> tuple[str, list[bytes]]:
        self.commands.append("LOGOUT")
        self.logged_in = False
        return "BYE", [b"LOGOUT"]

    # ----- folder discovery -----

    def list(self, directory: str = '""', pattern: str = "*") -> tuple[str, list[bytes]]:
        self.commands.append(f"LIST {directory} {pattern}")
        out: list[bytes] = []
        for name, f in self.folders.items():
            rendered_name = f'"{name}"' if f.quote_name else name
            out.append(
                f'(\\HasNoChildren) "{f.delimiter}" {rendered_name}'.encode("ascii")
            )
        return "OK", out

    # ----- folder selection (read-only) -----

    def select(
        self, mailbox: str = "INBOX", readonly: bool = False
    ) -> tuple[str, list[bytes]]:
        # Mirrors imaplib.IMAP4.select: when readonly=True it issues EXAMINE,
        # otherwise SELECT. Our production client always passes readonly=True
        # (we never mutate the server), and we assert that here so a future
        # regression that tries to open a folder writable fails loudly in
        # tests instead of silently being accepted.
        assert readonly, "MailStore only opens mailboxes read-only"
        self.commands.append(f"EXAMINE {mailbox}")
        if mailbox not in self.folders:
            return "NO", [f"{mailbox} not found".encode("ascii")]
        self._selected = self.folders[mailbox]
        return "OK", [str(len(self._selected.messages)).encode("ascii")]

    def response(self, name: str) -> tuple[str, list[bytes | None]]:
        if self._selected is None:
            return "NO", [None]
        if name == "UIDVALIDITY":
            return "OK", [str(self._selected.uidvalidity).encode("ascii")]
        if name == "UIDNEXT":
            return "OK", [str(self._selected.uidnext).encode("ascii")]
        return "NO", [None]

    # ----- search + fetch -----

    def uid(self, command: str, *args: str) -> tuple[str, list[bytes | tuple[bytes, bytes]]]:
        self.commands.append(f"UID {command} {' '.join(args)}")
        if self._selected is None:
            return "NO", [b"no folder selected"]
        if command.upper() == "SEARCH":
            spec = args[-1] if args else "ALL"
            uids = self._search_uids(spec)
            return "OK", [" ".join(str(u) for u in uids).encode("ascii")]
        if command.upper() == "FETCH":
            uid_arg = args[0]
            return "OK", self._fetch(uid_arg)
        return "NO", [b"unknown UID command"]

    def _search_uids(self, spec: str) -> list[int]:
        assert self._selected is not None
        if spec.upper() == "ALL":
            return [m.uid for m in self._selected.messages]
        # Range like "5:*" or "1:100"
        if ":" in spec:
            lo, hi = spec.split(":", 1)
            lo_i = int(lo)
            hi_i = (
                max((m.uid for m in self._selected.messages), default=0)
                if hi == "*"
                else int(hi)
            )
            return [m.uid for m in self._selected.messages if lo_i <= m.uid <= hi_i]
        return [int(spec)]

    def _fetch(self, uid_arg: str) -> list[bytes | tuple[bytes, bytes]]:
        assert self._selected is not None
        uids = []
        for part in uid_arg.split(","):
            if ":" in part:
                lo, hi = part.split(":")
                lo_i = int(lo)
                hi_i = (
                    max((m.uid for m in self._selected.messages), default=0)
                    if hi == "*"
                    else int(hi)
                )
                uids.extend(range(lo_i, hi_i + 1))
            else:
                uids.append(int(part))
        out: list[bytes | tuple[bytes, bytes]] = []
        for m in self._selected.messages:
            if m.uid not in uids:
                continue
            header = (
                f"{m.uid} (UID {m.uid} FLAGS ({' '.join(m.flags)}) BODY[] "
                f"{{{len(m.raw)}}}"
            ).encode("ascii")
            out.append((header, m.raw))
            out.append(b")")
        return out
