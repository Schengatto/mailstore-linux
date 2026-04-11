"""Tests for hard-delete + tombstone behavior on Database."""

from __future__ import annotations

from mailstore.storage.database import Database


def _insert_sample_message(db: Database, chash: str, blob_path: str = "blobs/ab/xyz.eml") -> int:
    return db.insert_message_if_new(
        content_hash=chash,
        message_id=f"<{chash[:8]}@test>",
        subject="subj",
        from_addr="a@b",
        to_addrs=[],
        cc_addrs=[],
        date_sent=1_700_000_000,
        size_bytes=123,
        has_attachments=False,
        blob_path=blob_path,
    )


def _insert_sample_fts(db: Database, message_id: int) -> None:
    db.conn.execute(
        "INSERT INTO messages_fts(rowid, subject, from_addr, body_text, attachments_text) "
        "VALUES (?, ?, ?, ?, ?)",
        (message_id, "subj", "a@b", "body", ""),
    )


def _setup_folder_with_message(db: Database, account_id: int, path: str, chash: str) -> tuple[int, int]:
    fid = db.upsert_folder(account_id, path, "/")
    mid = _insert_sample_message(db, chash)
    _insert_sample_fts(db, mid)
    db.insert_placement(mid, fid, imap_uid=1, uidvalidity=1, flags=[])
    return fid, mid


def test_delete_message_removes_rows_and_inserts_tombstone(tmp_path):
    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    _setup_folder_with_message(db, aid, "INBOX", "a" * 64)

    db.delete_message("a" * 64)

    assert db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM message_placements").fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM messages_fts").fetchone()[0] == 0
    assert db.conn.execute(
        "SELECT COUNT(*) FROM deleted_messages WHERE content_hash = ?", ("a" * 64,)
    ).fetchone()[0] == 1
    db.close()


def test_delete_message_is_idempotent(tmp_path):
    db = Database.open(tmp_path / "c.db")
    db.delete_message("b" * 64)  # nothing exists
    db.delete_message("b" * 64)  # second time is fine
    assert db.conn.execute(
        "SELECT COUNT(*) FROM deleted_messages WHERE content_hash = ?", ("b" * 64,)
    ).fetchone()[0] == 1
    db.close()


def test_delete_message_removes_all_placements_of_same_message(tmp_path):
    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    f1 = db.upsert_folder(aid, "INBOX", "/")
    f2 = db.upsert_folder(aid, "Archive", "/")
    mid = _insert_sample_message(db, "c" * 64)
    _insert_sample_fts(db, mid)
    db.insert_placement(mid, f1, imap_uid=1, uidvalidity=1, flags=[])
    db.insert_placement(mid, f2, imap_uid=2, uidvalidity=1, flags=[])

    db.delete_message("c" * 64)

    assert db.conn.execute("SELECT COUNT(*) FROM message_placements").fetchone()[0] == 0
    assert db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
    db.close()


def test_is_message_deleted(tmp_path):
    db = Database.open(tmp_path / "c.db")
    assert db.is_message_deleted("d" * 64) is False
    db.delete_message("d" * 64)
    assert db.is_message_deleted("d" * 64) is True
    db.close()


def test_delete_messages_in_folder_non_recursive(tmp_path):
    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    f_inbox, _ = _setup_folder_with_message(db, aid, "INBOX", "1" * 64)
    _setup_folder_with_message(db, aid, "INBOX/Work", "2" * 64)

    pairs = db.delete_messages_in_folder(f_inbox, recursive=False)

    assert len(pairs) == 1
    assert pairs[0][0] == "1" * 64
    assert pairs[0][1].endswith(".eml")
    # Sub-folder's message is untouched
    assert db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1
    db.close()


def test_delete_messages_in_folder_recursive(tmp_path):
    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    f_inbox, _ = _setup_folder_with_message(db, aid, "INBOX", "1" * 64)
    _setup_folder_with_message(db, aid, "INBOX/Work", "2" * 64)
    _setup_folder_with_message(db, aid, "INBOX/Work/2024", "3" * 64)
    _setup_folder_with_message(db, aid, "Sent", "4" * 64)  # unrelated

    pairs = db.delete_messages_in_folder(f_inbox, recursive=True)

    hashes = sorted(p[0] for p in pairs)
    assert hashes == ["1" * 64, "2" * 64, "3" * 64]
    assert db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1
    # Sent folder and its message are still there
    sent_id = db.conn.execute(
        "SELECT id FROM folders WHERE path = 'Sent'"
    ).fetchone()[0]
    assert db.conn.execute(
        "SELECT COUNT(*) FROM message_placements WHERE folder_id = ?", (sent_id,)
    ).fetchone()[0] == 1
    db.close()


def test_delete_messages_in_folder_handles_multi_placement(tmp_path):
    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    f1 = db.upsert_folder(aid, "INBOX", "/")
    f2 = db.upsert_folder(aid, "INBOX/Archive", "/")
    mid = _insert_sample_message(db, "e" * 64)
    _insert_sample_fts(db, mid)
    db.insert_placement(mid, f1, imap_uid=1, uidvalidity=1, flags=[])
    db.insert_placement(mid, f2, imap_uid=2, uidvalidity=1, flags=[])

    pairs = db.delete_messages_in_folder(f1, recursive=True)

    assert len(pairs) == 1  # message returned only once
    assert db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
    db.close()


def test_delete_messages_in_folder_preserves_folder_rows(tmp_path):
    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    fid, _ = _setup_folder_with_message(db, aid, "INBOX", "f" * 64)
    db.delete_messages_in_folder(fid, recursive=True)
    assert db.get_folder(fid) is not None
    db.close()


def test_count_messages_in_folder_recursive(tmp_path):
    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    f_inbox, _ = _setup_folder_with_message(db, aid, "INBOX", "1" * 64)
    _setup_folder_with_message(db, aid, "INBOX/Work", "2" * 64)
    _setup_folder_with_message(db, aid, "Sent", "3" * 64)

    assert db.count_messages_in_folder(f_inbox, recursive=True) == 2
    assert db.count_messages_in_folder(f_inbox, recursive=False) == 1
    db.close()


def test_delete_messages_in_folder_recursive_with_non_slash_imap_delimiter(tmp_path):
    """Regression: folders.path is always "/" in the DB even when IMAP uses a
    different delimiter (e.g. "."). Recursive matching must use "/" and must
    not consult the stored delimiter column."""
    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    # Store with a non-"/" delimiter but normalized paths (like the real
    # IMAP client would do after replacing the server delimiter with "/").
    f_inbox = db.upsert_folder(aid, "INBOX", ".")
    f_sub = db.upsert_folder(aid, "INBOX/Work", ".")
    _insert_sample_message(db, "1" * 64, "blobs/11/one.eml")
    _insert_sample_fts(db, 1)
    db.insert_placement(1, f_inbox, imap_uid=1, uidvalidity=1, flags=[])
    _insert_sample_message(db, "2" * 64, "blobs/22/two.eml")
    _insert_sample_fts(db, 2)
    db.insert_placement(2, f_sub, imap_uid=1, uidvalidity=1, flags=[])

    pairs = db.delete_messages_in_folder(f_inbox, recursive=True)

    hashes = sorted(p[0] for p in pairs)
    assert hashes == ["1" * 64, "2" * 64]
    db.close()


def test_delete_message_rollback_on_failure(tmp_path):
    """If an exception is raised mid-transaction, delete_message rolls back
    and leaves no tombstone and no partial row deletion."""
    import sqlite3

    db = Database.open(tmp_path / "c.db")
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    _setup_folder_with_message(db, aid, "INBOX", "9" * 64)

    # Baseline
    assert db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1

    # Wrap the real connection in a proxy that raises on the
    # message_placements DELETE, simulating a mid-transaction failure.
    real_conn = db.conn

    class FlakyConnection:
        """Proxy that delegates everything to real_conn but raises when
        DELETE FROM message_placements is attempted."""

        def __getattr__(self, name):
            return getattr(real_conn, name)

        def execute(self, sql, *args, **kwargs):
            if "DELETE FROM message_placements" in sql:
                raise RuntimeError("simulated mid-transaction failure")
            return real_conn.execute(sql, *args, **kwargs)

    db.conn = FlakyConnection()
    try:
        db.delete_message("9" * 64)
    except RuntimeError:
        pass  # expected
    finally:
        db.conn = real_conn  # restore before any assertions

    # Nothing should have been deleted, no tombstone recorded
    assert db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1
    assert db.conn.execute("SELECT COUNT(*) FROM message_placements").fetchone()[0] == 1
    assert db.conn.execute(
        "SELECT COUNT(*) FROM deleted_messages WHERE content_hash = ?", ("9" * 64,)
    ).fetchone()[0] == 0
    db.close()
