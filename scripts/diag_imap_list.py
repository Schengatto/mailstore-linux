"""One-shot diagnostic: dump raw IMAP LIST response from a server.

Usage:
    .venv/bin/python scripts/diag_imap_list.py HOST PORT USER

The password is read interactively via getpass so it does not end up in the
shell history or the process list.

Prints, for each untagged LIST response line, both the Python repr (so escapes
and non-ASCII bytes are visible) and the result of feeding that line through
our own ImapClient parser. The goal is to see exactly what bytes Tiscali (or
any other server) emits so we can fix the parser if it still drops them.
"""

from __future__ import annotations

import getpass
import imaplib
import sys

from mailstore.imap.client import ImapClient, _parse_list_line
from mailstore.imap.mutf7 import decode_mutf7


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    host, port_s, user = argv[1], argv[2], argv[3]
    port = int(port_s)
    pwd = getpass.getpass(f"Password for {user}@{host}: ")

    print(f"Connecting to {host}:{port} ...")
    imap = imaplib.IMAP4_SSL(host, port)
    print("LOGIN ...")
    typ, _ = imap.login(user, pwd)
    print(f"  login -> {typ}")

    print("\n=== raw LIST response ===")
    typ, data = imap.list()
    print(f"LIST status: {typ!r}")
    print(f"LIST line count: {len(data)}")
    for i, line in enumerate(data):
        print(f"  [{i}] type={type(line).__name__}  repr={line!r}")

    print("\n=== parser results ===")
    parsed_any = False
    for i, raw_line in enumerate(data):
        if raw_line is None:
            print(f"  [{i}] -> skipped (None)")
            continue
        if isinstance(raw_line, tuple):
            # imaplib returns a tuple when the line contains an IMAP literal.
            # Reassemble header + literal for inspection.
            print(f"  [{i}] -> TUPLE (has literal): {raw_line!r}")
            continue
        text = raw_line.decode("ascii", errors="replace")
        parsed = _parse_list_line(text)
        if parsed is None:
            print(f"  [{i}] -> DROPPED by parser. text={text!r}")
        else:
            delim, raw_name = parsed
            decoded = decode_mutf7(raw_name)
            if delim:
                decoded = decoded.replace(delim, "/")
            print(f"  [{i}] -> delim={delim!r} raw_name={raw_name!r} path={decoded!r}")
            parsed_any = True

    print()
    print("=== via ImapClient.list_folders() ===")
    client = ImapClient.from_existing(imap)
    folders = client.list_folders()
    print(f"folders discovered: {len(folders)}")
    for f in folders:
        print(f"  - path={f.path!r} delim={f.delimiter!r} raw={f.raw_name!r}")

    print()
    print("=== full sync-pipeline simulation ===")
    # Mirrors what SyncService._sync_folder does, without touching any DB.
    for f in folders:
        print(f"\n-- folder {f.path!r} (raw={f.raw_name!r}) --")
        try:
            state = client.examine_folder(f.raw_name)
        except Exception as e:
            print(f"  EXAMINE failed: {type(e).__name__}: {e}")
            continue
        print(
            f"  examine OK: exists={state.exists}"
            f" uidvalidity={state.uidvalidity} uidnext={state.uidnext}"
        )
        try:
            uids = client.search_uids_chunked(low=1, high=None)
        except Exception as e:
            print(f"  UID SEARCH failed: {type(e).__name__}: {e}")
            continue
        print(f"  UID SEARCH returned {len(uids)} uid(s)")
        if uids:
            print(f"    first 5: {uids[:5]}  last 5: {uids[-5:]}")

    imap.logout()
    print()
    print("OK" if parsed_any else "PROBLEM: no LIST lines parsed")
    return 0 if parsed_any else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
