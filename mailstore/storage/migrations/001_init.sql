-- Schema version 1: initial Phase 1 schema.

CREATE TABLE IF NOT EXISTS schema_version (
    version    INTEGER PRIMARY KEY,
    applied_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id              INTEGER PRIMARY KEY,
    content_hash    TEXT NOT NULL UNIQUE,
    message_id      TEXT,
    subject         TEXT,
    from_addr       TEXT,
    to_addrs        TEXT,
    cc_addrs        TEXT,
    date_sent       INTEGER,
    size_bytes      INTEGER NOT NULL,
    has_attachments INTEGER NOT NULL,
    blob_path       TEXT NOT NULL,
    indexed_at      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_date  ON messages(date_sent DESC);
CREATE INDEX IF NOT EXISTS idx_messages_msgid ON messages(message_id);

CREATE TABLE IF NOT EXISTS accounts (
    id           INTEGER PRIMARY KEY,
    provider_id  TEXT NOT NULL,
    display_name TEXT NOT NULL,
    kind         TEXT NOT NULL,
    host         TEXT NOT NULL,
    port         INTEGER NOT NULL,
    use_ssl      INTEGER NOT NULL,
    username     TEXT NOT NULL,
    last_sync_at INTEGER
);

CREATE TABLE IF NOT EXISTS folders (
    id          INTEGER PRIMARY KEY,
    account_id  INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    path        TEXT NOT NULL,
    delimiter   TEXT NOT NULL,
    uidvalidity INTEGER,
    uidnext     INTEGER,
    UNIQUE(account_id, path)
);

CREATE TABLE IF NOT EXISTS message_placements (
    id               INTEGER PRIMARY KEY,
    message_id       INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    folder_id        INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    imap_uid         INTEGER NOT NULL,
    imap_uidvalidity INTEGER NOT NULL,
    flags            TEXT,
    fetched_at       INTEGER NOT NULL,
    UNIQUE(folder_id, imap_uid, imap_uidvalidity)
);
CREATE INDEX IF NOT EXISTS idx_placements_message ON message_placements(message_id);
CREATE INDEX IF NOT EXISTS idx_placements_folder  ON message_placements(folder_id);

CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
    subject,
    from_addr,
    body_text,
    attachments_text,
    content='',
    contentless_delete=1,
    tokenize = 'unicode61 remove_diacritics 2'
);

INSERT OR IGNORE INTO schema_version(version, applied_at)
VALUES (1, strftime('%s', 'now'));
