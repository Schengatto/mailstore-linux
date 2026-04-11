"""Unit tests for Archive.delete_message_by_id and delete_folder_contents."""

from __future__ import annotations

from pathlib import Path

from mailstore.services.archive_service import Archive
from mailstore.storage.blob_store import BlobStore
from mailstore.storage.database import Database


def _make_archive(tmp_path: Path) -> Archive:
    root = tmp_path / "archive"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    blobs = BlobStore(root)
    return Archive(name="test", root=root, db=db, blobs=blobs)


def _insert_message_with_blob(archive: Archive, chash: str, body: bytes = b"raw") -> tuple[int, str]:
    blob_path = archive.blobs.store(chash, body)
    mid = archive.db.insert_message_if_new(
        content_hash=chash,
        message_id=None,
        subject="s",
        from_addr="a@b",
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=len(body),
        has_attachments=False,
        blob_path=blob_path,
    )
    archive.db.conn.execute(
        "INSERT INTO messages_fts(rowid, subject, from_addr, body_text, attachments_text) "
        "VALUES (?, ?, ?, ?, ?)",
        (mid, "s", "a@b", "", ""),
    )
    return mid, blob_path


def test_delete_message_by_id_removes_row_tombstones_and_blob(tmp_path):
    arch = _make_archive(tmp_path)
    aid = arch.db.insert_account("p", "n", "imap", "h", 993, True, "u")
    fid = arch.db.upsert_folder(aid, "INBOX", "/")
    chash = "a" * 64
    mid, blob_path = _insert_message_with_blob(arch, chash)
    arch.db.insert_placement(mid, fid, imap_uid=1, uidvalidity=1, flags=[])

    arch.delete_message_by_id(mid)

    assert arch.db.get_message(mid) is None
    assert arch.db.is_message_deleted(chash)
    assert not (arch.root / blob_path).is_file()
    arch.close()


def test_delete_message_by_id_tolerates_missing_blob(tmp_path):
    arch = _make_archive(tmp_path)
    aid = arch.db.insert_account("p", "n", "imap", "h", 993, True, "u")
    fid = arch.db.upsert_folder(aid, "INBOX", "/")
    chash = "b" * 64
    mid, blob_path = _insert_message_with_blob(arch, chash)
    arch.db.insert_placement(mid, fid, imap_uid=1, uidvalidity=1, flags=[])
    (arch.root / blob_path).unlink()  # blob already gone

    arch.delete_message_by_id(mid)  # must not raise

    assert arch.db.is_message_deleted(chash)
    arch.close()


def test_delete_message_by_id_noop_for_unknown_id(tmp_path):
    arch = _make_archive(tmp_path)
    arch.delete_message_by_id(9999)  # no raise, no tombstone created
    assert not arch.db.is_message_deleted("z" * 64)
    arch.close()


def test_delete_folder_contents_recursive(tmp_path):
    arch = _make_archive(tmp_path)
    aid = arch.db.insert_account("p", "n", "imap", "h", 993, True, "u")
    f_inbox = arch.db.upsert_folder(aid, "INBOX", "/")
    f_work = arch.db.upsert_folder(aid, "INBOX/Work", "/")

    mid1, bp1 = _insert_message_with_blob(arch, "1" * 64, b"one")
    mid2, bp2 = _insert_message_with_blob(arch, "2" * 64, b"two")
    arch.db.insert_placement(mid1, f_inbox, imap_uid=1, uidvalidity=1, flags=[])
    arch.db.insert_placement(mid2, f_work, imap_uid=1, uidvalidity=1, flags=[])

    count = arch.delete_folder_contents(f_inbox)

    assert count == 2
    assert not (arch.root / bp1).is_file()
    assert not (arch.root / bp2).is_file()
    assert arch.db.get_folder(f_inbox) is not None  # folder preserved
    assert arch.db.get_folder(f_work) is not None
    arch.close()
