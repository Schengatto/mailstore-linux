"""Integration test: SyncService must skip tombstoned messages."""

from __future__ import annotations

from mailstore.imap.canonicalize import content_hash
from mailstore.imap.client import ImapClient
from mailstore.search.fts_index import FtsIndex
from mailstore.services.sync_service import SyncService
from tests.conftest import make_eml
from tests.fakes.fake_imap import FakeFolder, FakeImap, FakeMessage


def _fresh_fake_imap() -> FakeImap:
    return FakeImap(
        {
            "INBOX": FakeFolder(
                name="INBOX",
                uidvalidity=11,
                messages=[
                    FakeMessage(uid=1, raw=make_eml("A", "a@x", "body-A", 1)),
                    FakeMessage(uid=2, raw=make_eml("B", "b@x", "body-B", 2)),
                ],
            )
        }
    )


def _build_sync(tmp_archive, fake) -> SyncService:
    aid = tmp_archive.db.insert_account(
        "tiscali", "x", "imap", "h", 993, True, "u"
    )
    client = ImapClient.from_existing(fake)
    fts = FtsIndex(tmp_archive.db.conn)
    return SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u",
        password="p",
    )


def test_sync_skips_tombstoned_message(tmp_archive):
    fake = _fresh_fake_imap()
    # Pre-tombstone message "A" so the sync must skip it
    raw_a = fake.folders["INBOX"].messages[0].raw
    chash_a = content_hash(raw_a)
    tmp_archive.db.delete_message(chash_a)

    svc = _build_sync(tmp_archive, fake)
    svc.run_blocking()

    stored_hashes = {
        r[0]
        for r in tmp_archive.db.conn.execute("SELECT content_hash FROM messages")
    }
    assert chash_a not in stored_hashes  # skipped
    # The other message made it in
    assert len(stored_hashes) == 1
    # And its placement exists
    assert (
        tmp_archive.db.conn.execute(
            "SELECT COUNT(*) FROM message_placements"
        ).fetchone()[0]
        == 1
    )


def test_sync_skip_applies_even_if_server_moves_message_to_new_folder(tmp_archive):
    """A tombstoned message appearing in a brand-new folder must still be skipped."""
    fake = FakeImap(
        {
            "Archive/2024": FakeFolder(
                name="Archive/2024",
                uidvalidity=5,
                messages=[
                    FakeMessage(uid=1, raw=make_eml("C", "c@x", "body-C", 42)),
                ],
            )
        }
    )
    chash_c = content_hash(fake.folders["Archive/2024"].messages[0].raw)
    tmp_archive.db.delete_message(chash_c)

    svc = _build_sync(tmp_archive, fake)
    svc.run_blocking()

    assert tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0] == 0
