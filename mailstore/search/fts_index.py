"""FTS5 index wrapper around the messages_fts virtual table.

The table itself is declared in migration 001_init.sql with
`tokenize = 'unicode61 remove_diacritics 2'`, which gives us
case- and accent-insensitive search for free.
"""

from __future__ import annotations

import sqlite3


class FtsIndex:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def index(
        self,
        message_id: int,
        subject: str | None,
        from_addr: str | None,
        body_text: str | None,
        attachments_text: str | None,
    ) -> None:
        # Delete any prior row for this id, then insert. Using DELETE+INSERT
        # rather than UPDATE because messages_fts is a contentless FTS5 table
        # (content=''), which does not support UPDATE on content columns.
        self.conn.execute("DELETE FROM messages_fts WHERE rowid = ?", (message_id,))
        self.conn.execute(
            """
            INSERT INTO messages_fts(rowid, subject, from_addr, body_text, attachments_text)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                message_id,
                subject or "",
                from_addr or "",
                body_text or "",
                attachments_text or "",
            ),
        )

    def search(self, query: str, limit: int = 1000) -> list[int]:
        if not query.strip():
            return []
        try:
            rows = self.conn.execute(
                """
                SELECT rowid FROM messages_fts
                WHERE messages_fts MATCH ?
                ORDER BY rank
                LIMIT ?
                """,
                (query, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            # Malformed FTS5 query (e.g. unbalanced quote) → no results.
            return []
        return [int(r[0]) for r in rows]

    def remove(self, message_id: int) -> None:
        self.conn.execute("DELETE FROM messages_fts WHERE rowid = ?", (message_id,))
