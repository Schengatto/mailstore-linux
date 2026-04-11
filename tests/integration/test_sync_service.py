"""Integration tests for SyncService using the fake IMAP server."""

from __future__ import annotations

from mailstore.imap.client import ImapClient
from mailstore.search.fts_index import FtsIndex
from mailstore.services.sync_service import SyncService
from tests.conftest import make_eml
from tests.fakes.fake_imap import FakeMessage


def test_initial_sync_inserts_messages_and_blobs(tmp_archive, sample_inbox_fake_imap):
    aid = tmp_archive.db.insert_account(
        "tiscali", "x", "imap", "h", 993, True, "u@tiscali.it"
    )
    client = ImapClient.from_existing(sample_inbox_fake_imap)
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u@tiscali.it",
        password="p",
    )
    svc.run_blocking()

    rows = tmp_archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()
    assert rows[0] == 4  # INBOX 3 + Sent 1
    placements = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM message_placements"
    ).fetchone()
    assert placements[0] == 4
    folders = tmp_archive.db.list_folders(aid)
    assert {f["path"] for f in folders} == {"INBOX", "Sent"}


def test_sync_is_idempotent(tmp_archive, sample_inbox_fake_imap):
    aid = tmp_archive.db.insert_account(
        "tiscali", "x", "imap", "h", 993, True, "u@tiscali.it"
    )
    client = ImapClient.from_existing(sample_inbox_fake_imap)
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u@tiscali.it",
        password="p",
    )
    svc.run_blocking()
    svc.run_blocking()  # second run should add nothing

    count = tmp_archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    assert count == 4


def test_incremental_sync_only_fetches_new(tmp_archive, sample_inbox_fake_imap):
    aid = tmp_archive.db.insert_account("tiscali", "x", "imap", "h", 993, True, "u")
    client = ImapClient.from_existing(sample_inbox_fake_imap)
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u",
        password="p",
    )
    svc.run_blocking()
    initial = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]

    # Add 2 new messages to INBOX
    inbox = sample_inbox_fake_imap.folders["INBOX"]
    inbox.messages.append(FakeMessage(uid=4, raw=make_eml("nuovo1", "x@y", "ciao", 4)))
    inbox.messages.append(FakeMessage(uid=5, raw=make_eml("nuovo2", "x@y", "ciao", 5)))

    svc2 = SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u",
        password="p",
    )
    svc2.run_blocking()
    after = tmp_archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    assert after == initial + 2


def test_uidvalidity_change_refetches_but_dedup_holds(
    tmp_archive, sample_inbox_fake_imap
):
    aid = tmp_archive.db.insert_account("tiscali", "x", "imap", "h", 993, True, "u")
    client = ImapClient.from_existing(sample_inbox_fake_imap)
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u",
        password="p",
    )
    svc.run_blocking()
    initial_msgs = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]

    # Server rotates UIDVALIDITY (e.g. mailbox rebuilt)
    sample_inbox_fake_imap.folders["INBOX"].uidvalidity = 99

    svc2 = SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u",
        password="p",
    )
    svc2.run_blocking()
    final_msgs = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]
    assert final_msgs == initial_msgs  # dedup, no new logical messages
    placements = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM message_placements"
    ).fetchone()[0]
    assert placements > 4
