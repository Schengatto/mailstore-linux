"""SearchService - facade combining FTS hits with message metadata for the UI."""

from __future__ import annotations

from dataclasses import dataclass

from mailstore.search.fts_index import FtsIndex
from mailstore.storage.database import Database


@dataclass
class SearchHit:
    message_id: int
    subject: str | None
    from_addr: str | None
    date_sent: int | None
    size_bytes: int
    has_attachments: bool


class SearchService:
    def __init__(self, db: Database, fts: FtsIndex) -> None:
        self.db = db
        self.fts = fts

    def search(self, query: str, limit: int = 1000) -> list[SearchHit]:
        ids = self.fts.search(query, limit=limit)
        if not ids:
            return []
        placeholders = ",".join("?" * len(ids))
        rows = self.db.conn.execute(
            f"""
            SELECT id, subject, from_addr, date_sent, size_bytes, has_attachments
            FROM messages WHERE id IN ({placeholders})
            ORDER BY date_sent DESC
            """,
            ids,
        ).fetchall()
        return [
            SearchHit(
                message_id=int(r["id"]),
                subject=r["subject"],
                from_addr=r["from_addr"],
                date_sent=r["date_sent"],
                size_bytes=int(r["size_bytes"]),
                has_attachments=bool(r["has_attachments"]),
            )
            for r in rows
        ]
