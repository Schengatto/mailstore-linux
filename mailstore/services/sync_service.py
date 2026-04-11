"""SyncService - orchestrates IMAP fetch -> DB -> blob -> FTS pipeline.

Designed to be testable without Qt: `run_blocking()` runs synchronously and is
the function tests use. The Qt-aware threaded variant is layered on top in
ui/dialogs/sync_progress_dialog.py via QThread + signals.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from mailstore.imap.canonicalize import content_hash
from mailstore.imap.client import ImapClient
from mailstore.imap.parse import parse_message
from mailstore.search.fts_index import FtsIndex
from mailstore.storage.attachment_text import extract_attachment_text
from mailstore.storage.blob_store import BlobStore
from mailstore.storage.database import Database

_log = logging.getLogger(__name__)

COMMIT_EVERY = 50
ATTACHMENT_SIZE_LIMIT = 100 * 1024 * 1024  # 100 MB

ProgressCb = Callable[[str, int, int], None]


@dataclass
class SyncStats:
    messages_added: int = 0
    placements_added: int = 0
    folders_processed: int = 0
    errors: list[str] = field(default_factory=list)


class SyncService:
    def __init__(
        self,
        db: Database,
        blobs: BlobStore,
        fts: FtsIndex,
        imap: ImapClient,
        account_id: int,
        username: str,
        password: str,
        on_progress: ProgressCb | None = None,
    ) -> None:
        self.db = db
        self.blobs = blobs
        self.fts = fts
        self.imap = imap
        self.account_id = account_id
        self.username = username
        self.password = password
        self.on_progress: ProgressCb = on_progress or (lambda _p, _i, _t: None)
        self._should_stop = False
        self.stats = SyncStats()

    def cancel(self) -> None:
        self._should_stop = True

    def run_blocking(self) -> SyncStats:
        self.imap.login(self.username, self.password)
        try:
            for folder in self.imap.list_folders():
                if self._should_stop:
                    break
                self._sync_folder(folder.path, folder.raw_name, folder.delimiter)
                self.stats.folders_processed += 1
            self.db.update_account_last_sync(self.account_id, int(time.time()))
        finally:
            self.imap.logout()
        return self.stats

    def _sync_folder(self, path: str, raw_name: str, delimiter: str) -> None:
        folder_id = self.db.upsert_folder(self.account_id, path, delimiter)
        folder_row = self.db.get_folder(folder_id)
        prev_uidvalidity = folder_row["uidvalidity"] if folder_row else None
        prev_uidnext = folder_row["uidnext"] if folder_row else None

        try:
            state = self.imap.examine_folder(raw_name)
        except Exception as e:
            self.stats.errors.append(f"{path}: examine failed: {e}")
            return

        if prev_uidvalidity is None or prev_uidvalidity != state.uidvalidity:
            uids = self.imap.search_uids_chunked(low=1, high=None)
        else:
            uids = self.imap.search_uids_chunked(low=int(prev_uidnext or 1), high=None)

        total = len(uids)
        for i, uid in enumerate(uids):
            if self._should_stop:
                break
            try:
                self._fetch_and_store(folder_id, state.uidvalidity, uid)
            except Exception as e:
                self.stats.errors.append(f"{path}#{uid}: {e}")
                _log.warning("fetch failed for %s#%d: %s", path, uid, e)
            if (i + 1) % COMMIT_EVERY == 0:
                self.db.conn.commit()
            self.on_progress(path, i + 1, total)

        self.db.conn.commit()
        self.db.update_folder_uid_state(
            folder_id, uidvalidity=state.uidvalidity, uidnext=state.uidnext
        )

    def _fetch_and_store(self, folder_id: int, uidvalidity: int, uid: int) -> None:
        msg = self.imap.fetch_message(uid)
        h = content_hash(msg.raw)
        if self.db.is_message_deleted(h):
            _log.debug("skipping tombstoned message %s", h[:8])
            return
        existing = self.db.conn.execute(
            "SELECT id FROM messages WHERE content_hash = ?", (h,)
        ).fetchone()
        if existing is not None:
            message_id = int(existing[0])
        else:
            blob_rel = self.blobs.store(h, msg.raw)
            parsed = parse_message(msg.raw)
            attachments_text = ""
            for att in parsed.attachments:
                if len(att.payload) > ATTACHMENT_SIZE_LIMIT:
                    self.stats.errors.append(
                        f"attachment {att.filename} too large "
                        f"({len(att.payload)} bytes), skipping text extraction"
                    )
                    continue
                attachments_text += " " + extract_attachment_text(
                    att.filename, att.content_type, att.payload
                )
            message_id = self.db.insert_message_if_new(
                content_hash=h,
                message_id=parsed.message_id,
                subject=parsed.subject,
                from_addr=parsed.from_addr,
                to_addrs=parsed.to_addrs,
                cc_addrs=parsed.cc_addrs,
                date_sent=parsed.date_sent,
                size_bytes=len(msg.raw),
                has_attachments=parsed.has_attachments,
                blob_path=blob_rel,
            )
            self.fts.index(
                message_id,
                parsed.subject,
                parsed.from_addr,
                parsed.body_text,
                attachments_text.strip(),
            )
            self.stats.messages_added += 1
        self.db.insert_placement(
            message_id=message_id,
            folder_id=folder_id,
            imap_uid=uid,
            uidvalidity=uidvalidity,
            flags=msg.flags,
        )
        self.stats.placements_added += 1
