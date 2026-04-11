"""SQLite database wrapper: open, migrate, expose connection."""

from __future__ import annotations

import sqlite3
from importlib import resources
from pathlib import Path


class Database:
    """A single archive's catalog.db connection."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    @classmethod
    def open(cls, path: Path) -> Database:
        path.parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False: the sync worker runs on a QThread but
        # reuses the archive's connection opened on the main UI thread.
        # SQLite itself is thread-safe in serialized mode (the default build
        # on Linux) and we are already in WAL mode, so the Python-level
        # guard is both redundant and actively in the way.
        conn = sqlite3.connect(
            str(path),
            isolation_level=None,  # autocommit; we manage tx
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        cls._apply_pragmas(conn)
        cls._apply_migrations(conn)
        return cls(conn)

    @staticmethod
    def _apply_pragmas(conn: sqlite3.Connection) -> None:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -20000")  # 20 MB

    @staticmethod
    def _apply_migrations(conn: sqlite3.Connection) -> None:
        migrations = resources.files("mailstore.storage.migrations")
        for entry in sorted(migrations.iterdir(), key=lambda e: e.name):
            if entry.name.endswith(".sql"):
                sql = entry.read_text(encoding="utf-8")
                conn.executescript(sql)

    def close(self) -> None:
        self.conn.close()

    # ----- settings -----

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        """Return a setting value, or *default* if the key doesn't exist."""
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row is not None else default

    def set_setting(self, key: str, value: str) -> None:
        """Insert or update a setting."""
        self.conn.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    def begin(self) -> None:
        self.conn.execute("BEGIN")

    def commit(self) -> None:
        self.conn.execute("COMMIT")

    def rollback(self) -> None:
        self.conn.execute("ROLLBACK")

    # ----- accounts -----

    def insert_account(
        self,
        provider_id: str,
        display_name: str,
        kind: str,
        host: str,
        port: int,
        use_ssl: bool,
        username: str,
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO accounts(provider_id, display_name, kind, host, port, use_ssl, username)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (provider_id, display_name, kind, host, port, int(use_ssl), username),
        )
        assert cur.lastrowid is not None
        return cur.lastrowid

    def list_accounts(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM accounts ORDER BY id"))

    def get_account(self, account_id: int) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self.conn.execute(
            "SELECT * FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
        return row

    def update_account_last_sync(self, account_id: int, ts: int) -> None:
        self.conn.execute(
            "UPDATE accounts SET last_sync_at = ? WHERE id = ?", (ts, account_id)
        )

    def update_account(
        self,
        account_id: int,
        display_name: str,
        host: str,
        port: int,
        use_ssl: bool,
        username: str,
    ) -> None:
        self.conn.execute(
            """
            UPDATE accounts
            SET display_name = ?, host = ?, port = ?, use_ssl = ?, username = ?
            WHERE id = ?
            """,
            (display_name, host, port, int(use_ssl), username, account_id),
        )

    def delete_account(self, account_id: int) -> None:
        self.conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))

    # ----- folders -----

    def upsert_folder(self, account_id: int, path: str, delimiter: str) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO folders(account_id, path, delimiter)
            VALUES (?, ?, ?)
            ON CONFLICT(account_id, path) DO UPDATE SET delimiter = excluded.delimiter
            RETURNING id
            """,
            (account_id, path, delimiter),
        )
        row = cur.fetchone()
        return int(row[0])

    def get_folder(self, folder_id: int) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self.conn.execute(
            "SELECT * FROM folders WHERE id = ?", (folder_id,)
        ).fetchone()
        return row

    def list_folders(self, account_id: int) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM folders WHERE account_id = ? ORDER BY path",
                (account_id,),
            )
        )

    def update_folder_uid_state(
        self, folder_id: int, uidvalidity: int, uidnext: int
    ) -> None:
        self.conn.execute(
            "UPDATE folders SET uidvalidity = ?, uidnext = ? WHERE id = ?",
            (uidvalidity, uidnext, folder_id),
        )

    # ----- messages -----

    def insert_message_if_new(
        self,
        content_hash: str,
        message_id: str | None,
        subject: str | None,
        from_addr: str | None,
        to_addrs: list[str],
        cc_addrs: list[str],
        date_sent: int | None,
        size_bytes: int,
        has_attachments: bool,
        blob_path: str,
    ) -> int:
        import json
        import time

        existing = self.conn.execute(
            "SELECT id FROM messages WHERE content_hash = ?", (content_hash,)
        ).fetchone()
        if existing is not None:
            return int(existing[0])
        cur = self.conn.execute(
            """
            INSERT INTO messages(
                content_hash, message_id, subject, from_addr,
                to_addrs, cc_addrs, date_sent, size_bytes,
                has_attachments, blob_path, indexed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                content_hash,
                message_id,
                subject,
                from_addr,
                json.dumps(to_addrs),
                json.dumps(cc_addrs),
                date_sent,
                size_bytes,
                int(has_attachments),
                blob_path,
                int(time.time()),
            ),
        )
        assert cur.lastrowid is not None
        return cur.lastrowid

    def get_message(self, message_id: int) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self.conn.execute(
            "SELECT * FROM messages WHERE id = ?", (message_id,)
        ).fetchone()
        return row

    # ----- placements -----

    def insert_placement(
        self,
        message_id: int,
        folder_id: int,
        imap_uid: int,
        uidvalidity: int,
        flags: list[str],
    ) -> None:
        import json
        import time

        self.conn.execute(
            """
            INSERT OR IGNORE INTO message_placements(
                message_id, folder_id, imap_uid, imap_uidvalidity, flags, fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                folder_id,
                imap_uid,
                uidvalidity,
                json.dumps(flags),
                int(time.time()),
            ),
        )

    def list_placements_for_folder(self, folder_id: int) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                """
                SELECT mp.*, m.content_hash, m.subject, m.from_addr, m.date_sent,
                       m.size_bytes, m.has_attachments, m.blob_path
                FROM message_placements mp
                JOIN messages m ON m.id = mp.message_id
                WHERE mp.folder_id = ?
                ORDER BY m.date_sent DESC
                """,
                (folder_id,),
            )
        )

    # ----- delete / tombstones -----

    def delete_message(self, content_hash: str) -> None:
        """Hard-delete a message by content_hash and tombstone it.

        Transactional: removes messages_fts, message_placements, and messages
        rows then inserts the deleted_messages tombstone. Idempotent: if no
        matching message exists the tombstone is still recorded.
        """
        import time

        deleted_at = int(time.time())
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
        import time

        deleted_at = int(time.time())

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
            "SELECT id, account_id, path FROM folders WHERE id = ?",
            (folder_id,),
        ).fetchone()
        if root is None:
            return []
        if not recursive:
            return [int(root[0])]
        account_id = int(root[1])
        path = str(root[2])
        # folders.path is normalized to "/" by imap/client.py regardless of the
        # original IMAP delimiter, so we always match children with "/" here.
        # SQLite LIKE: escape %, _, backslash in the path prefix
        esc = (
            path.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        like_prefix = f"{esc}/%"
        rows = self.conn.execute(
            """
            SELECT id FROM folders
            WHERE account_id = ? AND (id = ? OR path LIKE ? ESCAPE '\\')
            """,
            (account_id, folder_id, like_prefix),
        ).fetchall()
        return [int(r[0]) for r in rows]
