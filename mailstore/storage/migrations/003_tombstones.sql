-- Schema version 3: tombstones for locally deleted messages.
--
-- A row in this table means the user deleted a message from the local
-- archive and the sync pipeline must NOT re-import it even if IMAP still
-- returns it. The key is `content_hash`, the same SHA256-of-canonicalized-eml
-- that drives message dedup in the messages table.

CREATE TABLE IF NOT EXISTS deleted_messages (
    content_hash TEXT PRIMARY KEY,
    deleted_at   INTEGER NOT NULL  -- Unix epoch seconds (consistent with other temporal columns)
);

INSERT OR IGNORE INTO schema_version(version, applied_at)
VALUES (3, strftime('%s', 'now'));
