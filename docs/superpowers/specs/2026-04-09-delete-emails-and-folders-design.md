# Delete Emails and Folders — Design

**Date:** 2026-04-09
**Status:** Draft
**Author:** Brainstorming session

## Overview

Allow the user to delete emails from the local archive, both individually and at folder level, without touching the remote IMAP server. Deleted messages are tombstoned by their `content_hash` so that subsequent syncs do not re-import them. Folder structure is preserved; only message contents are removed.

## Goals

- User can delete one or more selected messages from the archive.
- User can empty a folder (and recursively its subfolders) in one action.
- Deleted messages do not reappear after a sync.
- The remote IMAP server is never modified.
- Operations are hard deletes: rows, FTS entries, and blob files are removed immediately.

## Non-goals

- Any IMAP-side deletion or move-to-trash.
- Undo/restore UI. (Tombstones are technically removable via admin tools, but there is no user-facing undo.)
- A "Trash" folder model.
- Cleanup of empty shard directories under `blobs/`.
- Garbage collection of orphaned blobs from prior crashes.
- Per-folder tombstones. Tombstoning is **global per content_hash**: deleting a message removes it from every folder it was placed in, and prevents re-import into any folder.

## Design decisions

All decisions below were confirmed during brainstorming:

| # | Question | Decision |
|---|----------|----------|
| 1 | Scope of deletion | Local only — server untouched |
| 2 | Re-import prevention | Tombstone by content_hash |
| 3 | Folder delete semantics | Empty the folder (delete messages, keep folder structure) |
| 4 | Subfolder handling | Recursive empty |
| 5 | Confirmation | Simple `QMessageBox` confirm, no undo, no trash |
| 6 | UI surface | Both `ArchiveBrowserPage` and `SearchPage` |
| 7 | Multi-placement messages | Global delete across all folders + global tombstone |

## Architecture

Five layers are touched, each with a narrow and well-defined responsibility.

### Layer 1 — Database schema

New migration `mailstore/storage/migrations/003_tombstones.sql`:

```sql
CREATE TABLE IF NOT EXISTS deleted_messages (
    content_hash TEXT PRIMARY KEY,
    deleted_at   TEXT NOT NULL  -- ISO8601 UTC
);
```

No existing tables are altered. No data migration needed. The table is intentionally decoupled from `messages` (no FK) because the `messages` row is hard-deleted at the same time as the tombstone is inserted.

### Layer 2 — Database API (`mailstore/storage/database.py`)

New methods:

```python
def delete_message(self, content_hash: str) -> None:
    """Hard-delete a message and tombstone its content_hash.

    Removes: messages_fts row, message_placements rows, messages row.
    Inserts: deleted_messages row.
    All within a single transaction. Idempotent: missing message is not an error.
    """

def is_message_deleted(self, content_hash: str) -> bool:
    """True if content_hash is present in deleted_messages."""

def delete_messages_in_folder(
    self, folder_id: int, recursive: bool = True
) -> list[tuple[str, str]]:
    """Delete all messages placed in folder_id (and descendants if recursive).

    Returns list of (content_hash, blob_path) tuples for the messages that
    were deleted, so the caller can remove the corresponding blob files.
    Single transaction for the whole operation.
    """

def count_messages_in_folder(
    self, folder_id: int, recursive: bool = True
) -> int:
    """Count distinct messages placed in folder_id (and descendants).

    Used by the UI to show how many messages will be affected in the
    confirmation dialog.
    """

def get_folder_path(self, folder_id: int) -> str:
    """Return the IMAP path for a folder (e.g. 'INBOX/Work').

    Added if not already present. Used by the UI to render the folder
    name in the empty-folder confirmation dialog.
    """
```

**Transactionality.** Each public delete method wraps its DELETEs and the tombstone INSERT(s) in a single SQLite transaction. A crash mid-operation leaves the DB in the pre-delete state.

**DELETE ordering inside the transaction:**
1. `DELETE FROM messages_fts WHERE rowid = ?`
2. `DELETE FROM message_placements WHERE message_id = ?`
3. `DELETE FROM messages WHERE id = ?`
4. `INSERT OR REPLACE INTO deleted_messages(content_hash, deleted_at) VALUES (?, ?)`

**Recursive folder walk.** `delete_messages_in_folder` must find descendant folders via the `folders.path` + `folders.delimiter` columns. Given a parent path `P`, descendants match `path = P OR path LIKE P || delimiter || '%'` (escaping `%`/`_`/backslash as needed).

**Distinct messages.** When a single message has placements in multiple folders inside the target subtree, the DELETE cascade must not process it twice. The implementation collects distinct `message_id` via a `SELECT DISTINCT` before deleting.

### Layer 3 — BlobStore (`mailstore/storage/blob_store.py`)

New method:

```python
def delete(self, relative_path: str) -> None:
    """Remove a blob file. Idempotent: missing file is not an error.

    Does not prune the parent shard directory, even if empty.
    Logs a warning on non-ENOENT errors (permissions, disk) but does not raise.
    """
```

Implementation uses `Path.unlink(missing_ok=True)` for the happy path and wraps it in `try/except OSError` for the warning case.

### Layer 4 — Archive facade (`mailstore/services/archive_service.py`)

New methods on the `Archive` dataclass:

```python
def delete_message_by_id(self, message_id: int) -> None:
    """Hard-delete a single message from the archive.

    1. Fetch content_hash and blob_path for message_id.
    2. db.delete_message(content_hash)
    3. blobs.delete(blob_path)
    Tolerates a missing blob on disk (logs warning).
    If message_id does not exist, this is a no-op.
    """

def delete_folder_contents(self, folder_id: int) -> int:
    """Recursively delete all messages in a folder and its subfolders.

    1. rows = db.delete_messages_in_folder(folder_id, recursive=True)
    2. For each (content_hash, blob_path) in rows: blobs.delete(blob_path)
    3. Returns len(rows).
    Folder structure is preserved.
    """
```

**Order of operations: DB first, blobs second.** If the process crashes between DB commit and blob unlink, the blob becomes orphaned but the archive remains coherent (no dangling row referencing a missing file). The reverse ordering would produce visible breakage in the UI, which is worse.

### Layer 5 — Sync skip for tombstoned messages

**File:** `mailstore/services/sync_service.py`, method `_fetch_and_store`.

Immediately after `content_hash` is computed and before any DB lookup or insert:

```python
chash = content_hash(msg.raw)

if self._archive.db.is_message_deleted(chash):
    logger.debug("skipping tombstoned message %s", chash[:8])
    return

# ... existing logic continues
```

**Why here.** The hash is already computed (zero extra cost), and the early return prevents creation of any `messages` row, blob file, FTS entry, or `message_placements` row for the tombstoned message. IMAP watermark updates (`uidnext`, `uidvalidity`) are unaffected because the outer sync loop handles them independently of individual message outcomes.

**Performance.** `is_message_deleted` is an O(1) primary-key lookup. No secondary index needed. Pre-loading the tombstone set at sync start is a possible optimization but deferred until `deleted_messages` proves large in practice.

**Edge case — tombstoned message reappearing in a new folder.** Correctly handled: the global tombstone makes the sync skip it regardless of which folder IMAP reports it in. This matches decision #7.

### Layer 6 — UI

#### `MessageListView` (used by both browse and search pages)

Both `ArchiveBrowserPage` (as `self.list`) and `SearchPage` (as `self.results`) instantiate a `MessageListView`. Changes to the widget apply to both call sites automatically.

File: `mailstore/ui/widgets/message_list.py`.

- New signal: `delete_requested = pyqtSignal(list)` — carries the list of selected `message_id`s.
- Key handling: override `keyPressEvent`; on `Qt.Key.Key_Delete`, collect selected rows and emit.
- Context menu: add right-click menu with an "Elimina" entry that emits the same signal.
- Selection mode: ensure `ExtendedSelection` is enabled so the user can multi-select with Ctrl/Shift.

The widget does **not** talk to the archive directly. It only reports intent via the signal.

#### `MessagePreview` toolbar

File: `mailstore/ui/widgets/message_preview.py`.

- Add an "Elimina" toolbar button (trash icon) next to the existing "Stampa" button.
- Enabled only when a message is loaded (mirror the pattern used for the print button).
- Emits a new signal `delete_requested = pyqtSignal(int)` with the currently displayed `message_id`.

#### `FolderTreeView`

File: `mailstore/ui/widgets/folder_tree.py`.

- New signal: `delete_folder_requested = pyqtSignal(int, int)` — `(account_id, folder_id)`.
- Context menu on folder items with an entry "Svuota cartella…" (trailing ellipsis: confirms the destructive nature).
- Key handling: `Qt.Key.Key_Delete` on a selected folder emits the same signal.

#### `ArchiveBrowserPage`

File: `mailstore/ui/pages/archive_browser_page.py`.

- Wire `self.list.delete_requested → self._on_delete_messages`
- Wire `self.preview.delete_requested → self._on_delete_single_message`
- Wire `self.tree.delete_folder_requested → self._on_delete_folder`

Handlers:

```python
def _on_delete_messages(self, message_ids: list[int]) -> None:
    if not message_ids:
        return
    n = len(message_ids)
    reply = QMessageBox.question(
        self,
        "Elimina messaggi",
        f"Eliminare {n} messaggio/i dall'archivio?\n"
        f"L'operazione non è reversibile.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    if reply != QMessageBox.StandardButton.Yes:
        return
    for mid in message_ids:
        self._archive.delete_message_by_id(mid)
    self._refresh_current_folder()

def _on_delete_single_message(self, message_id: int) -> None:
    self._on_delete_messages([message_id])

def _on_delete_folder(self, account_id: int, folder_id: int) -> None:
    count = self._archive.db.count_messages_in_folder(folder_id, recursive=True)
    folder_path = self._archive.db.get_folder_path(folder_id)
    reply = QMessageBox.question(
        self,
        "Svuota cartella",
        f"Svuotare la cartella '{folder_path}' e tutte le sue sottocartelle?\n"
        f"Saranno eliminati {count} messaggi.\n"
        f"L'operazione non è reversibile.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    if reply != QMessageBox.StandardButton.Yes:
        return
    self._archive.delete_folder_contents(folder_id)
    self.refresh()
    # Reset right-hand panels. If MessageListView / MessagePreview do not
    # already expose a clear() helper, one will be added as part of the
    # implementation (trivial: reset the internal model / clear the preview).
    self.list.clear()
    self.preview.clear()
```

`_refresh_current_folder` re-runs the folder-selected handler to reload the current placements.

#### `SearchPage`

File: `mailstore/ui/pages/search_page.py`.

- Wire the same `delete_requested` signal on its results widget to a handler that calls `self._archive.delete_message_by_id` and re-runs the last query.
- No folder-level delete on SearchPage (folders are not part of search results).

## Data flow — single message delete from browse

1. User selects row(s) in `MessageListView` and presses `Delete`.
2. `MessageListView` emits `delete_requested([42, 43])`.
3. `ArchiveBrowserPage._on_delete_messages` shows confirmation.
4. For each id: `Archive.delete_message_by_id(id)`:
   - `db.get_message(id)` → content_hash, blob_path
   - `db.delete_message(content_hash)` (transaction: fts, placements, messages, tombstone)
   - `blobs.delete(blob_path)`
5. `_refresh_current_folder()` reloads `list_placements_for_folder` — deleted rows are gone.

## Data flow — folder empty

1. User right-clicks a folder in `FolderTreeView`, selects "Svuota cartella…".
2. `FolderTreeView` emits `delete_folder_requested(account_id, folder_id)`.
3. `ArchiveBrowserPage._on_delete_folder` counts messages, shows confirmation with count and folder path.
4. `Archive.delete_folder_contents(folder_id)`:
   - `db.delete_messages_in_folder(folder_id, recursive=True)` → list of (content_hash, blob_path)
   - For each row: `blobs.delete(blob_path)`
5. `refresh()` reloads the full tree; `list.clear()` and `preview.clear()` reset the right panels.

## Data flow — sync after deletion

1. Next sync runs `_fetch_and_store` for each candidate UID.
2. Raw message is fetched from IMAP.
3. `chash = content_hash(msg.raw)` is computed.
4. `db.is_message_deleted(chash)` → True → early return.
5. No blob written, no placement inserted, no FTS entry.
6. Sync continues with the next UID.

## Error handling

| Failure | Behavior |
|---|---|
| Blob file missing on delete | Log warning, continue |
| Blob delete raises `OSError` (permissions, disk) | Log warning, continue; DB already consistent |
| DB transaction fails mid-delete | SQLite rolls back; nothing is deleted; error propagates to UI |
| `delete_message_by_id(nonexistent_id)` | No-op, no error |
| Sync runs while user is deleting | Each operation uses its own DB connection/transaction; at worst, a concurrent sync may insert a placement for a message the user is about to delete — the delete will include that placement because the transaction runs after the insert commits |
| User cancels confirmation dialog | No DB or filesystem changes |

## Testing strategy

**Unit — database (`tests/unit/storage/test_database_delete.py`)**
- `delete_message` removes fts, placements, messages rows for a target message
- `delete_message` inserts tombstone
- `delete_message` is transactional (simulate failure → rollback)
- `delete_message` idempotent on missing message
- `is_message_deleted` returns correct true/false
- `delete_messages_in_folder` non-recursive: affects only direct placements
- `delete_messages_in_folder` recursive: affects all descendants
- `delete_messages_in_folder` returns content_hash/blob_path pairs
- `delete_messages_in_folder` handles a message placed in multiple descendant folders exactly once
- `count_messages_in_folder` matches reality including/excluding recursion

**Unit — blob store (`tests/unit/storage/test_blob_store.py`)**
- `delete` removes existing file
- `delete` is idempotent on missing file
- `delete` logs warning on permission error, does not raise

**Unit — archive facade (`tests/unit/services/test_archive_delete.py`)**
- `delete_message_by_id` calls db.delete_message then blobs.delete in order
- `delete_message_by_id` tolerates missing blob
- `delete_folder_contents` returns correct count
- `delete_folder_contents` calls blobs.delete for every returned row

**Integration — sync (`tests/integration/test_sync_tombstone.py`)**
- Given a fake IMAP server offering message M, and a DB with M tombstoned, sync skips M
- Same scenario with M placed in a new folder on the server — sync still skips

**UI smoke (`tests/unit/ui/test_delete_smoke.py`)**
- `MessageListView` emits `delete_requested` on Delete keypress with selected ids
- `MessagePreview` has a working Elimina button that emits with the loaded message_id
- `FolderTreeView` emits `delete_folder_requested` on context menu action
- `ArchiveBrowserPage` with a mocked archive: confirm Yes → archive.delete_message_by_id called; confirm No → not called
- `SearchPage` with a mocked archive: same

**Regression**
- Full existing test suite passes unchanged.

## Open questions and deferred work

- **Undo.** Not in scope. If introduced later, add an "Annulla" button to the confirmation dialog that keeps a short-lived recent-deletes buffer.
- **Blob GC for orphans.** A future admin tool can walk `messages.blob_path` vs. disk and delete orphaned files. Out of scope here.
- **Compacting `deleted_messages`.** Under normal use this table stays tiny. If it grows (e.g., user empties a 100k-message archive), lookup cost is still O(1). No compaction planned.
- **Deleted-messages audit log.** `deleted_at` is present; `deleted_by_account_id` and `reason` are not. Can be added later if audit becomes a requirement.

## Summary of changed files

| File | Change |
|---|---|
| `mailstore/storage/migrations/003_tombstones.sql` | NEW — tombstones table |
| `mailstore/storage/database.py` | NEW methods: `delete_message`, `is_message_deleted`, `delete_messages_in_folder`, `count_messages_in_folder`, `get_folder_path` (if not already present) |
| `mailstore/storage/blob_store.py` | NEW method: `delete` |
| `mailstore/services/archive_service.py` | NEW methods: `delete_message_by_id`, `delete_folder_contents` |
| `mailstore/services/sync_service.py` | Tombstone check in `_fetch_and_store` |
| `mailstore/ui/widgets/message_list.py` | Delete signal, keypress, context menu, multi-select |
| `mailstore/ui/widgets/message_preview.py` | Elimina toolbar button + signal |
| `mailstore/ui/widgets/folder_tree.py` | Delete-folder signal, context menu, keypress |
| `mailstore/ui/pages/archive_browser_page.py` | Wire delete signals + confirmation handlers + refresh |
| `mailstore/ui/pages/search_page.py` | Wire delete signal + handler |
| `tests/unit/storage/test_database_delete.py` | NEW |
| `tests/unit/storage/test_blob_store.py` | Extended |
| `tests/unit/services/test_archive_delete.py` | NEW |
| `tests/integration/test_sync_tombstone.py` | NEW |
| `tests/unit/ui/test_delete_smoke.py` | NEW |
