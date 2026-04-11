# Delete Emails and Folders Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the user hard-delete emails from the local archive — one at a time or a whole folder subtree at once — and prevent the IMAP sync from re-importing them via a global content-hash tombstone.

**Architecture:** A new `deleted_messages` SQLite table holds one tombstone per `content_hash`. DB-layer methods hard-delete the `messages`, `messages_fts`, and `message_placements` rows inside a single transaction, then insert the tombstone. The archive facade also removes the blob file from disk. `SyncService._fetch_and_store` early-returns when the freshly computed `content_hash` is tombstoned. The UI wires a `delete_requested` signal in `MessageListView` (shared by `ArchiveBrowserPage` and `SearchPage`) plus a delete button in `MessagePreview` and a context menu in `FolderTreeView`; all destructive actions go through a simple `QMessageBox` confirmation. Deletion is irreversible via UI; tombstones can only be removed by admin tools.

**Tech Stack:** Python 3, SQLite (WAL, FTS5 contentless), PyQt6, pytest.

**Spec:** [2026-04-09-delete-emails-and-folders-design.md](../specs/2026-04-09-delete-emails-and-folders-design.md)

---

## File Structure

### Files to create
- `mailstore/storage/migrations/003_tombstones.sql` — new table `deleted_messages`
- `tests/integration/test_database_delete.py` — DB-level delete/tombstone tests
- `tests/integration/test_sync_tombstone.py` — sync skip integration test
- `tests/unit/services/__init__.py` — (if missing) package marker
- `tests/unit/services/test_archive_delete.py` — archive facade delete tests
- `tests/unit/ui/test_delete_smoke.py` — UI smoke tests for delete widgets and pages

### Files to modify
- `mailstore/storage/database.py` — add `delete_message`, `is_message_deleted`, `delete_messages_in_folder`, `count_messages_in_folder`
- `mailstore/storage/blob_store.py` — add `delete`
- `mailstore/services/archive_service.py` — add `delete_message_by_id`, `delete_folder_contents` on `Archive`
- `mailstore/services/sync_service.py` — tombstone check in `_fetch_and_store`
- `mailstore/ui/widgets/message_list.py` — `delete_requested` signal, multi-select, `Delete` key, context menu, `clear()` method
- `mailstore/ui/widgets/message_preview.py` — Elimina button + `delete_requested` signal
- `mailstore/ui/widgets/folder_tree.py` — `delete_folder_requested` signal, context menu, `Delete` key
- `mailstore/ui/pages/archive_browser_page.py` — wire delete signals, confirmation handlers, refresh
- `mailstore/ui/pages/search_page.py` — wire delete signal, handler
- `tests/unit/test_blob_store.py` — extend with delete tests

### Notes on existing code to reuse
- `Database.get_folder(folder_id)` already returns the row including `path` — we will **reuse it** in UI code to render the folder path in the confirmation dialog. No `get_folder_path` helper needed.
- `MessagePreview.clear_message()` already exists and handles the reset. We will call it, not invent a new name.
- `FtsIndex.remove(message_id)` exists but `Database.delete_message` will execute the `DELETE FROM messages_fts` directly on its own connection to keep the DB layer self-contained (matches the pattern already used by `FtsIndex.index`).

---

## Task 1: Add tombstones migration

**Files:**
- Create: `mailstore/storage/migrations/003_tombstones.sql`
- Modify: `tests/integration/test_database.py` (extend existing test)

- [ ] **Step 1.1: Write the failing test**

Append to [tests/integration/test_database.py](tests/integration/test_database.py):

```python
def test_deleted_messages_table_exists(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    cur = db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='deleted_messages'"
    )
    assert cur.fetchone() is not None
    cols = {row[1] for row in db.conn.execute("PRAGMA table_info(deleted_messages)")}
    assert cols == {"content_hash", "deleted_at"}
    db.close()


def test_schema_version_bumped_to_3(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    version = db.conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 3
    db.close()
```

Also update the existing `test_open_records_schema_version` assertion from `== 2` to `== 3`, and the same in `test_open_idempotent`.

- [ ] **Step 1.2: Run tests to verify they fail**

Run: `pytest tests/integration/test_database.py -v`
Expected: `test_deleted_messages_table_exists` FAILS (table missing), `test_schema_version_bumped_to_3` FAILS (version still 2).

- [ ] **Step 1.3: Create the migration**

Create [mailstore/storage/migrations/003_tombstones.sql](mailstore/storage/migrations/003_tombstones.sql):

```sql
-- Schema version 3: tombstones for locally deleted messages.
--
-- A row in this table means the user deleted a message from the local
-- archive and the sync pipeline must NOT re-import it even if IMAP still
-- returns it. The key is `content_hash`, the same SHA256-of-canonicalized-eml
-- that drives message dedup in the messages table.

CREATE TABLE IF NOT EXISTS deleted_messages (
    content_hash TEXT PRIMARY KEY,
    deleted_at   TEXT NOT NULL
);

INSERT OR IGNORE INTO schema_version(version, applied_at)
VALUES (3, strftime('%s', 'now'));
```

- [ ] **Step 1.4: Run tests to verify they pass**

Run: `pytest tests/integration/test_database.py -v`
Expected: all DB tests PASS.

- [ ] **Step 1.5: Commit**

```bash
git add mailstore/storage/migrations/003_tombstones.sql tests/integration/test_database.py
git commit -m "feat(db): add deleted_messages tombstones table (migration 003)"
```

---

## Task 2: Database delete + tombstone methods

**Files:**
- Modify: `mailstore/storage/database.py`
- Create: `tests/integration/test_database_delete.py`

- [ ] **Step 2.1: Write the failing tests**

Create [tests/integration/test_database_delete.py](tests/integration/test_database_delete.py):

```python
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
    f_sub, _ = _setup_folder_with_message(db, aid, "INBOX/Work", "2" * 64)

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
```

- [ ] **Step 2.2: Run tests to verify they fail**

Run: `pytest tests/integration/test_database_delete.py -v`
Expected: FAIL with `AttributeError: 'Database' object has no attribute 'delete_message'` (and similar for the others).

- [ ] **Step 2.3: Implement the methods**

Add these imports near the top of [mailstore/storage/database.py](mailstore/storage/database.py) if not already present:

```python
import datetime as _dt
```

(the file already imports `json`/`time` locally inside methods; do the same for the new code, or add at top — follow the file's existing convention by importing inside methods where possible.)

Append the following methods inside the `Database` class in [mailstore/storage/database.py](mailstore/storage/database.py), after `list_placements_for_folder`:

```python
    # ----- delete / tombstones -----

    def delete_message(self, content_hash: str) -> None:
        """Hard-delete a message by content_hash and tombstone it.

        Transactional: removes messages_fts, message_placements, and messages
        rows then inserts the deleted_messages tombstone. Idempotent: if no
        matching message exists the tombstone is still recorded.
        """
        import datetime

        deleted_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self.conn.execute("BEGIN")
        try:
            row = self.conn.execute(
                "SELECT id FROM messages WHERE content_hash = ?", (content_hash,)
            ).fetchone()
            if row is not None:
                message_id = int(row[0])
                self.conn.execute(
                    "DELETE FROM messages_fts WHERE rowid = ?", (message_id,)
                )
                self.conn.execute(
                    "DELETE FROM message_placements WHERE message_id = ?",
                    (message_id,),
                )
                self.conn.execute(
                    "DELETE FROM messages WHERE id = ?", (message_id,)
                )
            self.conn.execute(
                "INSERT OR REPLACE INTO deleted_messages(content_hash, deleted_at) "
                "VALUES (?, ?)",
                (content_hash, deleted_at),
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def is_message_deleted(self, content_hash: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM deleted_messages WHERE content_hash = ?", (content_hash,)
        ).fetchone()
        return row is not None

    def delete_messages_in_folder(
        self, folder_id: int, recursive: bool = True
    ) -> list[tuple[str, str]]:
        """Hard-delete every distinct message placed in folder_id.

        If recursive, also descends into subfolders. Returns a list of
        (content_hash, blob_path) tuples for the messages that were deleted,
        so the caller can remove the corresponding blob files. The folder
        rows themselves are NOT touched.
        """
        import datetime

        deleted_at = datetime.datetime.now(datetime.timezone.utc).isoformat()

        folder_ids = self._collect_folder_ids(folder_id, recursive)
        if not folder_ids:
            return []
        placeholders = ",".join("?" * len(folder_ids))
        rows = self.conn.execute(
            f"""
            SELECT DISTINCT m.id, m.content_hash, m.blob_path
            FROM messages m
            JOIN message_placements mp ON mp.message_id = m.id
            WHERE mp.folder_id IN ({placeholders})
            """,
            folder_ids,
        ).fetchall()
        if not rows:
            return []

        pairs: list[tuple[str, str]] = [(r[1], r[2]) for r in rows]
        ids = [int(r[0]) for r in rows]

        self.conn.execute("BEGIN")
        try:
            id_placeholders = ",".join("?" * len(ids))
            self.conn.execute(
                f"DELETE FROM messages_fts WHERE rowid IN ({id_placeholders})", ids
            )
            self.conn.execute(
                f"DELETE FROM message_placements WHERE message_id IN ({id_placeholders})",
                ids,
            )
            self.conn.execute(
                f"DELETE FROM messages WHERE id IN ({id_placeholders})", ids
            )
            self.conn.executemany(
                "INSERT OR REPLACE INTO deleted_messages(content_hash, deleted_at) "
                "VALUES (?, ?)",
                [(chash, deleted_at) for chash, _ in pairs],
            )
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        return pairs

    def count_messages_in_folder(
        self, folder_id: int, recursive: bool = True
    ) -> int:
        folder_ids = self._collect_folder_ids(folder_id, recursive)
        if not folder_ids:
            return 0
        placeholders = ",".join("?" * len(folder_ids))
        row = self.conn.execute(
            f"""
            SELECT COUNT(DISTINCT mp.message_id)
            FROM message_placements mp
            WHERE mp.folder_id IN ({placeholders})
            """,
            folder_ids,
        ).fetchone()
        return int(row[0])

    def _collect_folder_ids(self, folder_id: int, recursive: bool) -> list[int]:
        """Return [folder_id] or [folder_id, ...descendants] based on path prefix."""
        root = self.conn.execute(
            "SELECT id, account_id, path, delimiter FROM folders WHERE id = ?",
            (folder_id,),
        ).fetchone()
        if root is None:
            return []
        if not recursive:
            return [int(root[0])]
        account_id = int(root[1])
        path = str(root[2])
        delim = str(root[3]) or "/"
        # SQLite LIKE: escape %, _, backslash in the path prefix
        esc = (
            path.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        like_prefix = f"{esc}{delim}%"
        rows = self.conn.execute(
            """
            SELECT id FROM folders
            WHERE account_id = ? AND (id = ? OR path LIKE ? ESCAPE '\\')
            """,
            (account_id, folder_id, like_prefix),
        ).fetchall()
        return [int(r[0]) for r in rows]
```

- [ ] **Step 2.4: Run tests to verify they pass**

Run: `pytest tests/integration/test_database_delete.py -v`
Expected: all 9 tests PASS.

- [ ] **Step 2.5: Run full DB test suite to check for regressions**

Run: `pytest tests/integration/test_database.py tests/integration/test_database_delete.py -v`
Expected: all PASS.

- [ ] **Step 2.6: Commit**

```bash
git add mailstore/storage/database.py tests/integration/test_database_delete.py
git commit -m "feat(db): add delete_message, is_message_deleted, delete_messages_in_folder, count_messages_in_folder"
```

---

## Task 3: BlobStore.delete

**Files:**
- Modify: `mailstore/storage/blob_store.py`
- Modify: `tests/unit/test_blob_store.py`

- [ ] **Step 3.1: Write the failing tests**

Append to [tests/unit/test_blob_store.py](tests/unit/test_blob_store.py):

```python
def test_delete_removes_existing_file(tmp_path):
    bs = BlobStore(tmp_path)
    rel = bs.store("5" * 64, b"data")
    assert (tmp_path / rel).is_file()
    bs.delete(rel)
    assert not (tmp_path / rel).is_file()


def test_delete_missing_file_is_idempotent(tmp_path):
    bs = BlobStore(tmp_path)
    bs.delete("blobs/00/" + "0" * 64 + ".eml")  # never existed, no raise


def test_delete_does_not_prune_shard_directory(tmp_path):
    bs = BlobStore(tmp_path)
    rel = bs.store("6" * 64, b"data")
    shard = (tmp_path / rel).parent
    bs.delete(rel)
    assert shard.is_dir()  # empty but still present
```

- [ ] **Step 3.2: Run tests to verify they fail**

Run: `pytest tests/unit/test_blob_store.py -v`
Expected: 3 new tests FAIL with `AttributeError: 'BlobStore' object has no attribute 'delete'`.

- [ ] **Step 3.3: Implement the method**

Add this method to `BlobStore` in [mailstore/storage/blob_store.py](mailstore/storage/blob_store.py), after `read`:

```python
    def delete(self, relative_path: str) -> None:
        """Remove a blob file. Idempotent: missing file is not an error.

        Does not prune the parent shard directory even if empty.
        Non-ENOENT errors (permissions etc.) are logged and swallowed so the
        caller can keep processing other blobs.
        """
        import logging

        target = self.root / relative_path
        try:
            target.unlink(missing_ok=True)
        except OSError as exc:
            logging.getLogger(__name__).warning(
                "failed to delete blob %s: %s", relative_path, exc
            )
```

- [ ] **Step 3.4: Run tests to verify they pass**

Run: `pytest tests/unit/test_blob_store.py -v`
Expected: all PASS.

- [ ] **Step 3.5: Commit**

```bash
git add mailstore/storage/blob_store.py tests/unit/test_blob_store.py
git commit -m "feat(blob): add BlobStore.delete (idempotent)"
```

---

## Task 4: Archive facade — delete_message_by_id + delete_folder_contents

**Files:**
- Modify: `mailstore/services/archive_service.py`
- Create: `tests/unit/services/__init__.py` (if missing)
- Create: `tests/unit/services/test_archive_delete.py`

- [ ] **Step 4.1: Ensure tests/unit/services package exists**

Run: `ls tests/unit/services 2>/dev/null || mkdir -p tests/unit/services && touch tests/unit/services/__init__.py`

- [ ] **Step 4.2: Write the failing tests**

Create [tests/unit/services/test_archive_delete.py](tests/unit/services/test_archive_delete.py):

```python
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
```

- [ ] **Step 4.3: Run tests to verify they fail**

Run: `pytest tests/unit/services/test_archive_delete.py -v`
Expected: FAIL with `AttributeError: 'Archive' object has no attribute 'delete_message_by_id'`.

- [ ] **Step 4.4: Implement the methods**

Add these methods to the `Archive` dataclass in [mailstore/services/archive_service.py](mailstore/services/archive_service.py), after `close`:

```python
    def delete_message_by_id(self, message_id: int) -> None:
        """Hard-delete a single message + tombstone + blob file.

        If message_id does not exist the call is a no-op (no tombstone
        recorded, since we have no content_hash to tombstone).
        """
        row = self.db.get_message(message_id)
        if row is None:
            return
        content_hash = row["content_hash"]
        blob_path = row["blob_path"]
        self.db.delete_message(content_hash)
        self.blobs.delete(blob_path)

    def delete_folder_contents(self, folder_id: int) -> int:
        """Recursively delete all messages placed in folder_id and subfolders.

        Folder rows are preserved. Returns the count of messages deleted.
        """
        pairs = self.db.delete_messages_in_folder(folder_id, recursive=True)
        for _chash, blob_path in pairs:
            self.blobs.delete(blob_path)
        return len(pairs)
```

- [ ] **Step 4.5: Run tests to verify they pass**

Run: `pytest tests/unit/services/test_archive_delete.py -v`
Expected: all 4 tests PASS.

- [ ] **Step 4.6: Commit**

```bash
git add mailstore/services/archive_service.py tests/unit/services/test_archive_delete.py tests/unit/services/__init__.py
git commit -m "feat(archive): add delete_message_by_id and delete_folder_contents"
```

---

## Task 5: Sync — skip tombstoned messages

**Files:**
- Modify: `mailstore/services/sync_service.py`
- Create: `tests/integration/test_sync_tombstone.py`

- [ ] **Step 5.1: Write the failing test**

Create [tests/integration/test_sync_tombstone.py](tests/integration/test_sync_tombstone.py):

```python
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
```

- [ ] **Step 5.2: Run test to verify it fails**

Run: `pytest tests/integration/test_sync_tombstone.py -v`
Expected: FAIL — currently the sync imports everything and ignores the tombstone; the first test will find `chash_a` present in `messages`.

- [ ] **Step 5.3: Add the tombstone check to sync_service**

Modify `_fetch_and_store` in [mailstore/services/sync_service.py](mailstore/services/sync_service.py). Replace the block:

```python
    def _fetch_and_store(self, folder_id: int, uidvalidity: int, uid: int) -> None:
        msg = self.imap.fetch_message(uid)
        h = content_hash(msg.raw)
        existing = self.db.conn.execute(
```

with:

```python
    def _fetch_and_store(self, folder_id: int, uidvalidity: int, uid: int) -> None:
        msg = self.imap.fetch_message(uid)
        h = content_hash(msg.raw)
        if self.db.is_message_deleted(h):
            _log.debug("skipping tombstoned message %s", h[:8])
            return
        existing = self.db.conn.execute(
```

- [ ] **Step 5.4: Run test to verify it passes**

Run: `pytest tests/integration/test_sync_tombstone.py -v`
Expected: both tests PASS.

- [ ] **Step 5.5: Run existing sync tests to check for regressions**

Run: `pytest tests/integration/test_sync_service.py -v`
Expected: all existing sync tests PASS.

- [ ] **Step 5.6: Commit**

```bash
git add mailstore/services/sync_service.py tests/integration/test_sync_tombstone.py
git commit -m "feat(sync): skip tombstoned messages in _fetch_and_store"
```

---

## Task 6: MessageListView — delete signal, multi-select, keypress, context menu, clear()

**Files:**
- Modify: `mailstore/ui/widgets/message_list.py`
- Create: `tests/unit/ui/test_delete_smoke.py`

- [ ] **Step 6.1: Write the failing UI smoke tests (first batch)**

Create [tests/unit/ui/test_delete_smoke.py](tests/unit/ui/test_delete_smoke.py):

```python
"""UI smoke tests for the delete feature."""

from __future__ import annotations

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from mailstore.ui.widgets.message_list import MessageListView


def _sample_rows():
    return [
        {
            "message_id": 1,
            "from_addr": "a@x",
            "subject": "one",
            "date_sent": 1700000000,
            "size_bytes": 100,
            "has_attachments": 0,
        },
        {
            "message_id": 2,
            "from_addr": "b@x",
            "subject": "two",
            "date_sent": 1700000100,
            "size_bytes": 200,
            "has_attachments": 0,
        },
    ]


def test_message_list_has_delete_requested_signal(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    assert hasattr(view, "delete_requested")


def test_message_list_is_extended_selection(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    from PyQt6.QtWidgets import QAbstractItemView
    assert view.selectionMode() == QAbstractItemView.SelectionMode.ExtendedSelection


def test_message_list_delete_key_emits_selected_ids(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    view.show_placements(_sample_rows())
    view.selectRow(0)
    with qtbot.waitSignal(view.delete_requested, timeout=500) as blocker:
        QTest.keyClick(view, Qt.Key.Key_Delete)
    assert blocker.args == [[1]]


def test_message_list_delete_key_noop_on_empty_selection(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    view.show_placements(_sample_rows())
    view.clearSelection()
    # No signal expected
    signals_fired: list = []
    view.delete_requested.connect(lambda ids: signals_fired.append(ids))
    QTest.keyClick(view, Qt.Key.Key_Delete)
    assert signals_fired == []


def test_message_list_clear_empties_model(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    view.show_placements(_sample_rows())
    assert view.model().rowCount() == 2
    view.clear()
    assert view.model().rowCount() == 0
```

- [ ] **Step 6.2: Run tests to verify they fail**

Run: `pytest tests/unit/ui/test_delete_smoke.py -v`
Expected: tests FAIL (`delete_requested` does not exist, selection mode is `SingleSelection`, `clear` missing).

- [ ] **Step 6.3: Update MessageListView**

Edit [mailstore/ui/widgets/message_list.py](mailstore/ui/widgets/message_list.py).

Add `QKeyEvent` and `QMenu`/`QAction` to the PyQt imports. Replace the top-of-file imports block:

```python
from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    Qt,
    pyqtSignal,
)
from PyQt6.QtWidgets import QTableView
```

with:

```python
from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPoint,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import QAction, QKeyEvent
from PyQt6.QtWidgets import QMenu, QTableView
```

Then replace the `MessageListView` class body. Find the existing class:

```python
class MessageListView(QTableView):
    message_selected = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        self._model = _MessageListModel()
        self.setModel(self._model)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.setSortingEnabled(False)
        header = self.verticalHeader()
        if header is not None:
            header.setVisible(False)
        sel = self.selectionModel()
        if sel is not None:
            sel.currentRowChanged.connect(self._on_current)
```

and replace with:

```python
class MessageListView(QTableView):
    message_selected = pyqtSignal(int)
    delete_requested = pyqtSignal(list)  # list[int] of message_ids

    def __init__(self) -> None:
        super().__init__()
        self._model = _MessageListModel()
        self.setModel(self._model)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableView.SelectionMode.ExtendedSelection)
        self.setSortingEnabled(False)
        header = self.verticalHeader()
        if header is not None:
            header.setVisible(False)
        sel = self.selectionModel()
        if sel is not None:
            sel.currentRowChanged.connect(self._on_current)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)
```

Then append these methods to the class (after `_on_current`):

```python
    def clear(self) -> None:
        """Reset the view to an empty model."""
        self._model.set_rows([])

    def selected_message_ids(self) -> list[int]:
        sel = self.selectionModel()
        if sel is None:
            return []
        ids: list[int] = []
        for idx in sel.selectedRows():
            mid = self._model.data(
                self._model.index(idx.row(), 0), Qt.ItemDataRole.UserRole
            )
            if mid is not None:
                ids.append(int(mid))
        return ids

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Delete:
            ids = self.selected_message_ids()
            if ids:
                self.delete_requested.emit(ids)
                return
        super().keyPressEvent(event)

    def _on_context_menu(self, pos: QPoint) -> None:
        ids = self.selected_message_ids()
        if not ids:
            return
        menu = QMenu(self)
        act_delete = QAction(self.tr("Elimina"), self)
        act_delete.triggered.connect(lambda: self.delete_requested.emit(ids))
        menu.addAction(act_delete)
        viewport = self.viewport()
        global_pos = viewport.mapToGlobal(pos) if viewport is not None else self.mapToGlobal(pos)
        menu.exec(global_pos)
```

- [ ] **Step 6.4: Run tests to verify they pass**

Run: `pytest tests/unit/ui/test_delete_smoke.py -v`
Expected: all 5 tests PASS.

- [ ] **Step 6.5: Run existing UI tests to check for regressions**

Run: `pytest tests/unit/ui/ -v`
Expected: all tests PASS.

- [ ] **Step 6.6: Commit**

```bash
git add mailstore/ui/widgets/message_list.py tests/unit/ui/test_delete_smoke.py
git commit -m "feat(ui): add delete signal, multi-select, and clear() to MessageListView"
```

---

## Task 7: MessagePreview — Elimina button

**Files:**
- Modify: `mailstore/ui/widgets/message_preview.py`
- Modify: `tests/unit/ui/test_delete_smoke.py`

- [ ] **Step 7.1: Write the failing tests**

Append to [tests/unit/ui/test_delete_smoke.py](tests/unit/ui/test_delete_smoke.py):

```python
def test_preview_delete_button_disabled_initially(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview

    pv = MessagePreview()
    qtbot.addWidget(pv)
    assert hasattr(pv, "delete_button")
    assert pv.delete_button.isEnabled() is False


def test_preview_delete_button_enabled_after_show_message(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview
    from tests.conftest import make_eml

    pv = MessagePreview()
    qtbot.addWidget(pv)
    pv.show_message(make_eml("s", "a@x", "body", 1))
    assert pv.delete_button.isEnabled() is True


def test_preview_delete_button_emits_delete_requested(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview
    from tests.conftest import make_eml

    pv = MessagePreview()
    qtbot.addWidget(pv)
    pv.set_current_message_id(77)
    pv.show_message(make_eml("s", "a@x", "body", 1))
    with qtbot.waitSignal(pv.delete_requested, timeout=500) as blocker:
        pv.delete_button.click()
    assert blocker.args == [77]


def test_preview_clear_message_disables_delete_button(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview
    from tests.conftest import make_eml

    pv = MessagePreview()
    qtbot.addWidget(pv)
    pv.show_message(make_eml("s", "a@x", "body", 1))
    pv.clear_message()
    assert pv.delete_button.isEnabled() is False
```

- [ ] **Step 7.2: Run tests to verify they fail**

Run: `pytest tests/unit/ui/test_delete_smoke.py -v`
Expected: new tests FAIL (`delete_button` does not exist, `set_current_message_id` missing, `delete_requested` missing).

- [ ] **Step 7.3: Update MessagePreview**

Edit [mailstore/ui/widgets/message_preview.py](mailstore/ui/widgets/message_preview.py).

Add `delete_requested` signal and a new signal for delete availability alongside the existing `print_available_changed`. Change:

```python
class MessagePreview(QWidget):
    print_available_changed = pyqtSignal(bool)
```

to:

```python
class MessagePreview(QWidget):
    print_available_changed = pyqtSignal(bool)
    delete_available_changed = pyqtSignal(bool)
    delete_requested = pyqtSignal(int)  # emits current message_id
```

In `__init__`, find the toolbar block:

```python
        toolbar = QHBoxLayout()
        self.print_button = QPushButton(self.tr("Stampa"))
        self.print_button.setObjectName("printButton")
        self.print_button.setEnabled(False)
        self.print_button.clicked.connect(self.print_message)
        toolbar.addStretch()
        toolbar.addWidget(self.print_button)
        layout.addLayout(toolbar)
```

and replace with:

```python
        toolbar = QHBoxLayout()
        self.print_button = QPushButton(self.tr("Stampa"))
        self.print_button.setObjectName("printButton")
        self.print_button.setEnabled(False)
        self.print_button.clicked.connect(self.print_message)
        self.delete_button = QPushButton(self.tr("Elimina"))
        self.delete_button.setObjectName("deleteButton")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._on_delete_clicked)
        toolbar.addStretch()
        toolbar.addWidget(self.print_button)
        toolbar.addWidget(self.delete_button)
        layout.addLayout(toolbar)
```

At the end of `__init__` find:

```python
        self.print_available_changed.connect(self.print_button.setEnabled)
```

and append just after it:

```python
        self.delete_available_changed.connect(self.delete_button.setEnabled)
        self._current_message_id: int | None = None
```

In `show_message`, find:

```python
        self._has_message = True
        self.print_available_changed.emit(True)
```

and replace with:

```python
        self._has_message = True
        self.print_available_changed.emit(True)
        self.delete_available_changed.emit(True)
```

In `clear_message`, find:

```python
        self._has_message = False
        self.print_available_changed.emit(False)
```

and replace with:

```python
        self._has_message = False
        self._current_message_id = None
        self.print_available_changed.emit(False)
        self.delete_available_changed.emit(False)
```

Add two new methods at the end of the class:

```python
    def set_current_message_id(self, message_id: int | None) -> None:
        """Record which DB message the currently shown raw blob corresponds to.

        Called by the owning page before/after show_message so that the
        Elimina button knows which id to emit.
        """
        self._current_message_id = message_id

    def _on_delete_clicked(self) -> None:
        if self._current_message_id is None:
            return
        self.delete_requested.emit(self._current_message_id)
```

- [ ] **Step 7.4: Run tests to verify they pass**

Run: `pytest tests/unit/ui/test_delete_smoke.py -v`
Expected: all preview tests PASS.

- [ ] **Step 7.5: Commit**

```bash
git add mailstore/ui/widgets/message_preview.py tests/unit/ui/test_delete_smoke.py
git commit -m "feat(ui): add Elimina button and delete_requested signal to MessagePreview"
```

---

## Task 8: FolderTreeView — delete folder signal + context menu

**Files:**
- Modify: `mailstore/ui/widgets/folder_tree.py`
- Modify: `tests/unit/ui/test_delete_smoke.py`

- [ ] **Step 8.1: Write the failing tests**

Append to [tests/unit/ui/test_delete_smoke.py](tests/unit/ui/test_delete_smoke.py):

```python
def test_folder_tree_has_delete_folder_requested_signal(qtbot, tmp_path):
    from mailstore.services.archive_service import Archive
    from mailstore.storage.blob_store import BlobStore
    from mailstore.storage.database import Database
    from mailstore.ui.widgets.folder_tree import FolderTreeView

    root = tmp_path / "arch"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    bs = BlobStore(root)
    arch = Archive(name="t", root=root, db=db, blobs=bs)

    tree = FolderTreeView()
    qtbot.addWidget(tree)
    tree.load_archive(arch)

    assert hasattr(tree, "delete_folder_requested")
    arch.close()


def test_folder_tree_request_delete_folder_emits_signal(qtbot, tmp_path):
    from mailstore.services.archive_service import Archive
    from mailstore.storage.blob_store import BlobStore
    from mailstore.storage.database import Database
    from mailstore.ui.widgets.folder_tree import FolderTreeView

    root = tmp_path / "arch"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    bs = BlobStore(root)
    arch = Archive(name="t", root=root, db=db, blobs=bs)
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")

    tree = FolderTreeView()
    qtbot.addWidget(tree)
    tree.load_archive(arch)

    with qtbot.waitSignal(tree.delete_folder_requested, timeout=500) as blocker:
        tree.request_delete_folder(aid, fid)
    assert blocker.args == [aid, fid]
    arch.close()
```

Note: we test `request_delete_folder` as a programmatic helper rather than triggering a Qt context menu, which is flaky in headless CI. The context menu itself is wired to call this same helper, so the emit path is exercised.

- [ ] **Step 8.2: Run tests to verify they fail**

Run: `pytest tests/unit/ui/test_delete_smoke.py -v`
Expected: new folder tree tests FAIL (`delete_folder_requested` missing).

- [ ] **Step 8.3: Update FolderTreeView**

Edit [mailstore/ui/widgets/folder_tree.py](mailstore/ui/widgets/folder_tree.py).

Update the imports:

```python
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import QTreeView
```

to:

```python
from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QKeyEvent, QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import QMenu, QTreeView
```

Add the new signal and wire context-menu in `__init__`. Change:

```python
class FolderTreeView(QTreeView):
    folder_selected = pyqtSignal(int, int)  # (account_id, folder_id)
    account_selected = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderHidden(True)
        self._model = QStandardItemModel()
        self.setModel(self._model)
        sel = self.selectionModel()
        if sel is not None:
            sel.currentChanged.connect(self._on_current_changed)
        self._archive: Archive | None = None
```

to:

```python
class FolderTreeView(QTreeView):
    folder_selected = pyqtSignal(int, int)  # (account_id, folder_id)
    account_selected = pyqtSignal(int)
    delete_folder_requested = pyqtSignal(int, int)  # (account_id, folder_id)

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderHidden(True)
        self._model = QStandardItemModel()
        self.setModel(self._model)
        sel = self.selectionModel()
        if sel is not None:
            sel.currentChanged.connect(self._on_current_changed)
        self._archive: Archive | None = None
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)
```

Append new methods at the end of the class:

```python
    def request_delete_folder(self, account_id: int, folder_id: int) -> None:
        """Programmatic entry point: emit delete_folder_requested(account_id, folder_id)."""
        self.delete_folder_requested.emit(account_id, folder_id)

    def _selected_folder_ids(self) -> tuple[int, int] | None:
        """Return (account_id, folder_id) for the currently selected folder node, or None."""
        idx = self.currentIndex()
        if not idx.isValid():
            return None
        item = self._model.itemFromIndex(idx)
        if item is None or item.data(ROLE_KIND) != KIND_FOLDER:
            return None
        folder_id = int(item.data(ROLE_ID) or 0)
        account_item = item.parent()
        while account_item is not None and account_item.data(ROLE_KIND) != KIND_ACCOUNT:
            account_item = account_item.parent()
        if account_item is None:
            return None
        account_id = int(account_item.data(ROLE_ID))
        return account_id, folder_id

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Delete:
            sel = self._selected_folder_ids()
            if sel is not None:
                self.request_delete_folder(*sel)
                return
        super().keyPressEvent(event)

    def _on_context_menu(self, pos: QPoint) -> None:
        sel = self._selected_folder_ids()
        if sel is None:
            return
        account_id, folder_id = sel
        menu = QMenu(self)
        act = QAction(self.tr("Svuota cartella…"), self)
        act.triggered.connect(
            lambda: self.request_delete_folder(account_id, folder_id)
        )
        menu.addAction(act)
        viewport = self.viewport()
        global_pos = viewport.mapToGlobal(pos) if viewport is not None else self.mapToGlobal(pos)
        menu.exec(global_pos)
```

- [ ] **Step 8.4: Run tests to verify they pass**

Run: `pytest tests/unit/ui/test_delete_smoke.py -v`
Expected: all folder tree tests PASS.

- [ ] **Step 8.5: Commit**

```bash
git add mailstore/ui/widgets/folder_tree.py tests/unit/ui/test_delete_smoke.py
git commit -m "feat(ui): add delete_folder_requested signal and context menu to FolderTreeView"
```

---

## Task 9: Wire delete handlers in ArchiveBrowserPage

**Files:**
- Modify: `mailstore/ui/pages/archive_browser_page.py`
- Modify: `tests/unit/ui/test_delete_smoke.py`

- [ ] **Step 9.1: Write the failing tests**

Append to [tests/unit/ui/test_delete_smoke.py](tests/unit/ui/test_delete_smoke.py):

```python
def _make_archive_with_message(tmp_path):
    """Build an Archive containing one account, one folder, and one message."""
    from mailstore.services.archive_service import Archive
    from mailstore.storage.blob_store import BlobStore
    from mailstore.storage.database import Database
    from tests.conftest import make_eml

    root = tmp_path / "arch"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    bs = BlobStore(root)
    arch = Archive(name="t", root=root, db=db, blobs=bs)
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")
    raw = make_eml("s", "a@x", "body", 1)
    chash = "a" * 64
    blob_path = bs.store(chash, raw)
    mid = db.insert_message_if_new(
        content_hash=chash,
        message_id=None,
        subject="s",
        from_addr="a@x",
        to_addrs=[],
        cc_addrs=[],
        date_sent=1_700_000_000,
        size_bytes=len(raw),
        has_attachments=False,
        blob_path=blob_path,
    )
    db.conn.execute(
        "INSERT INTO messages_fts(rowid, subject, from_addr, body_text, attachments_text) "
        "VALUES (?, ?, ?, ?, ?)",
        (mid, "s", "a@x", "", ""),
    )
    db.insert_placement(mid, fid, imap_uid=1, uidvalidity=1, flags=[])
    return arch, aid, fid, mid, chash


def test_archive_browser_delete_messages_yes(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage

    arch, _aid, fid, mid, chash = _make_archive_with_message(tmp_path)
    page = ArchiveBrowserPage(arch)
    qtbot.addWidget(page)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        classmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )

    page.show_folder(0, fid)
    page._on_delete_messages([mid])

    assert arch.db.get_message(mid) is None
    assert arch.db.is_message_deleted(chash)
    arch.close()


def test_archive_browser_delete_messages_no_cancels(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage

    arch, _aid, fid, mid, _chash = _make_archive_with_message(tmp_path)
    page = ArchiveBrowserPage(arch)
    qtbot.addWidget(page)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        classmethod(lambda *a, **k: QMessageBox.StandardButton.No),
    )

    page._on_delete_messages([mid])
    assert arch.db.get_message(mid) is not None  # untouched
    arch.close()


def test_archive_browser_delete_folder_yes(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage

    arch, aid, fid, _mid, chash = _make_archive_with_message(tmp_path)
    page = ArchiveBrowserPage(arch)
    qtbot.addWidget(page)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        classmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )

    page._on_delete_folder(aid, fid)
    assert arch.db.is_message_deleted(chash)
    # folder row preserved
    assert arch.db.get_folder(fid) is not None
    arch.close()
```

- [ ] **Step 9.2: Run tests to verify they fail**

Run: `pytest tests/unit/ui/test_delete_smoke.py -v`
Expected: new page tests FAIL (`_on_delete_messages`/`_on_delete_folder` missing).

- [ ] **Step 9.3: Update ArchiveBrowserPage**

Edit [mailstore/ui/pages/archive_browser_page.py](mailstore/ui/pages/archive_browser_page.py).

Update the imports. Change:

```python
from PyQt6.QtWidgets import QHBoxLayout, QSplitter, QWidget
```

to:

```python
from PyQt6.QtWidgets import QHBoxLayout, QMessageBox, QSplitter, QWidget
```

Replace the `__init__` method body. Find:

```python
        self.tree.folder_selected.connect(self._on_folder_selected)
        self.list.message_selected.connect(self._on_message_selected)

        self.tree.load_archive(archive)
```

and replace with:

```python
        self.tree.folder_selected.connect(self._on_folder_selected)
        self.list.message_selected.connect(self._on_message_selected)
        self.list.delete_requested.connect(self._on_delete_messages)
        self.preview.delete_requested.connect(self._on_delete_single_message)
        self.tree.delete_folder_requested.connect(self._on_delete_folder)

        self._current_folder_id: int | None = None
        self.tree.load_archive(archive)
```

Update `_on_folder_selected` to record the current folder id. Replace:

```python
    def _on_folder_selected(self, _account_id: int, folder_id: int) -> None:
        rows = self._archive.db.list_placements_for_folder(folder_id)
        self.list.show_placements(rows)
```

with:

```python
    def _on_folder_selected(self, _account_id: int, folder_id: int) -> None:
        self._current_folder_id = folder_id
        rows = self._archive.db.list_placements_for_folder(folder_id)
        self.list.show_placements(rows)
```

Update `_on_message_selected` to record the current message id in the preview so its Elimina button can emit it. Replace:

```python
    def _on_message_selected(self, message_id: int) -> None:
        msg = self._archive.db.get_message(message_id)
        if msg is None:
            return
        blob_path = msg["blob_path"]
        raw = self._archive.blobs.read(blob_path)
        self.preview.show_message(raw)
```

with:

```python
    def _on_message_selected(self, message_id: int) -> None:
        msg = self._archive.db.get_message(message_id)
        if msg is None:
            return
        blob_path = msg["blob_path"]
        raw = self._archive.blobs.read(blob_path)
        self.preview.set_current_message_id(message_id)
        self.preview.show_message(raw)
```

Append the new handlers at the end of the class:

```python
    def _on_delete_messages(self, message_ids: list[int]) -> None:
        if not message_ids:
            return
        n = len(message_ids)
        reply = QMessageBox.question(
            self,
            self.tr("Elimina messaggi"),
            self.tr(
                "Eliminare {n} messaggio/i dall'archivio?\n"
                "L'operazione non è reversibile."
            ).format(n=n),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        for mid in message_ids:
            self._archive.delete_message_by_id(mid)
        self.preview.clear_message()
        if self._current_folder_id is not None:
            rows = self._archive.db.list_placements_for_folder(self._current_folder_id)
            self.list.show_placements(rows)

    def _on_delete_single_message(self, message_id: int) -> None:
        self._on_delete_messages([message_id])

    def _on_delete_folder(self, account_id: int, folder_id: int) -> None:
        count = self._archive.db.count_messages_in_folder(folder_id, recursive=True)
        folder_row = self._archive.db.get_folder(folder_id)
        folder_path = folder_row["path"] if folder_row is not None else str(folder_id)
        reply = QMessageBox.question(
            self,
            self.tr("Svuota cartella"),
            self.tr(
                "Svuotare la cartella '{path}' e tutte le sue sottocartelle?\n"
                "Saranno eliminati {n} messaggi.\n"
                "L'operazione non è reversibile."
            ).format(path=folder_path, n=count),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._archive.delete_folder_contents(folder_id)
        self.refresh()
        self.list.clear()
        self.preview.clear_message()
```

- [ ] **Step 9.4: Run tests to verify they pass**

Run: `pytest tests/unit/ui/test_delete_smoke.py -v`
Expected: all ArchiveBrowserPage tests PASS.

- [ ] **Step 9.5: Commit**

```bash
git add mailstore/ui/pages/archive_browser_page.py tests/unit/ui/test_delete_smoke.py
git commit -m "feat(ui): wire delete handlers with confirmation in ArchiveBrowserPage"
```

---

## Task 10: Wire delete handler in SearchPage

**Files:**
- Modify: `mailstore/ui/pages/search_page.py`
- Modify: `tests/unit/ui/test_delete_smoke.py`

- [ ] **Step 10.1: Write the failing test**

Append to [tests/unit/ui/test_delete_smoke.py](tests/unit/ui/test_delete_smoke.py):

```python
def test_search_page_delete_message_yes(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from mailstore.search.fts_index import FtsIndex
    from mailstore.services.search_service import SearchService
    from mailstore.ui.pages.search_page import SearchPage

    arch, _aid, _fid, mid, chash = _make_archive_with_message(tmp_path)
    fts = FtsIndex(arch.db.conn)
    svc = SearchService(arch.db, fts)
    page = SearchPage(arch, svc)
    qtbot.addWidget(page)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        classmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )

    page._on_delete_messages([mid])
    assert arch.db.is_message_deleted(chash)
    arch.close()
```

- [ ] **Step 10.2: Run test to verify it fails**

Run: `pytest tests/unit/ui/test_delete_smoke.py::test_search_page_delete_message_yes -v`
Expected: FAIL (`_on_delete_messages` missing on SearchPage, or similar).

- [ ] **Step 10.3: Update SearchPage**

Edit [mailstore/ui/pages/search_page.py](mailstore/ui/pages/search_page.py).

Update the imports. Find:

```python
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)
```

and add `QMessageBox`:

```python
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)
```

Find:

```python
        # --- Signals ---
        self.results.message_selected.connect(self._on_message_selected)
```

and replace with:

```python
        # --- Signals ---
        self.results.message_selected.connect(self._on_message_selected)
        self.results.delete_requested.connect(self._on_delete_messages)
        self.preview.delete_requested.connect(self._on_delete_single_message)
```

Find `_on_message_selected`:

```python
    def _on_message_selected(self, message_id: int) -> None:
        msg = self._archive.db.get_message(message_id)
        if msg is None:
            return
        blob_path = msg["blob_path"]
        raw = self._archive.blobs.read(blob_path)
        self.preview.show_message(raw)
```

and replace with:

```python
    def _on_message_selected(self, message_id: int) -> None:
        msg = self._archive.db.get_message(message_id)
        if msg is None:
            return
        blob_path = msg["blob_path"]
        raw = self._archive.blobs.read(blob_path)
        self.preview.set_current_message_id(message_id)
        self.preview.show_message(raw)
```

Append at the end of the class:

```python
    def _on_delete_messages(self, message_ids: list[int]) -> None:
        if not message_ids:
            return
        n = len(message_ids)
        reply = QMessageBox.question(
            self,
            self.tr("Elimina messaggi"),
            self.tr(
                "Eliminare {n} messaggio/i dall'archivio?\n"
                "L'operazione non è reversibile."
            ).format(n=n),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        for mid in message_ids:
            self._archive.delete_message_by_id(mid)
        self.preview.clear_message()
        # Re-run the current search (if any) so deleted rows disappear
        if self.query_edit.text().strip():
            self._on_search()
        else:
            self.results.clear()

    def _on_delete_single_message(self, message_id: int) -> None:
        self._on_delete_messages([message_id])
```

- [ ] **Step 10.4: Run test to verify it passes**

Run: `pytest tests/unit/ui/test_delete_smoke.py::test_search_page_delete_message_yes -v`
Expected: PASS.

- [ ] **Step 10.5: Commit**

```bash
git add mailstore/ui/pages/search_page.py tests/unit/ui/test_delete_smoke.py
git commit -m "feat(ui): wire delete handler in SearchPage"
```

---

## Task 11: Full test suite regression check

**Files:** none

- [ ] **Step 11.1: Run the full suite**

Run: `pytest -v`
Expected: all tests PASS, no regressions.

- [ ] **Step 11.2: If any test fails, fix it before proceeding**

Investigate the failure, fix the offending code, and re-run. Do not skip or disable tests. If a pre-existing unrelated test was already failing on master, note it but do not mark it as introduced by this work.

- [ ] **Step 11.3: Manual smoke test (optional but recommended)**

Launch the app: `python -m mailstore` (or the project's standard run command).
- Open an archive with at least one synced account.
- Select a message, press `Delete`, confirm → message disappears.
- Right-click a folder, choose "Svuota cartella…", confirm → folder becomes empty but still visible in the tree.
- Trigger a sync on the account → the deleted messages do NOT come back.

No commit for this task unless a manual fix was needed.
