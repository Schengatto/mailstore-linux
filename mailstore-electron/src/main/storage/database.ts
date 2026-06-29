import BetterSqlite3 from 'better-sqlite3';
import type { Database as SqliteDb } from 'better-sqlite3';
import type { FtsIndex } from './fts-index';

const MIGRATIONS: string[] = [
  // Migration 1: base schema
  `CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
  );

  CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    kind TEXT NOT NULL,
    host TEXT NOT NULL,
    port INTEGER NOT NULL,
    use_ssl INTEGER NOT NULL DEFAULT 1,
    username TEXT NOT NULL,
    last_sync_at INTEGER
  );

  CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    delimiter TEXT NOT NULL DEFAULT '',
    uidvalidity INTEGER NOT NULL DEFAULT 0,
    uidnext INTEGER NOT NULL DEFAULT 1,
    UNIQUE(account_id, path)
  );

  CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_hash TEXT NOT NULL UNIQUE,
    message_id TEXT,
    subject TEXT,
    from_addr TEXT,
    to_addrs TEXT NOT NULL DEFAULT '[]',
    cc_addrs TEXT NOT NULL DEFAULT '[]',
    date_sent INTEGER,
    size_bytes INTEGER NOT NULL,
    has_attachments INTEGER NOT NULL DEFAULT 0,
    blob_path TEXT NOT NULL,
    indexed_at INTEGER NOT NULL
  );

  CREATE TABLE IF NOT EXISTS message_placements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    imap_uid INTEGER NOT NULL,
    imap_uidvalidity INTEGER NOT NULL,
    flags TEXT NOT NULL DEFAULT '[]',
    fetched_at INTEGER NOT NULL,
    UNIQUE(message_id, folder_id, imap_uid)
  );

  CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at INTEGER NOT NULL
  );

  INSERT INTO schema_version (version, applied_at) VALUES (1, strftime('%s', 'now'));`,

  // Migration 2: FTS5
  `CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
    subject,
    from_addr,
    body_text,
    attachments_text,
    content='',
    tokenize='unicode61 remove_diacritics 2'
  );

  INSERT INTO schema_version (version, applied_at) VALUES (2, strftime('%s', 'now'));`,

  // Migration 3: deleted messages (tombstones)
  `CREATE TABLE IF NOT EXISTS deleted_messages (
    content_hash TEXT PRIMARY KEY,
    deleted_at INTEGER NOT NULL
  );

  INSERT INTO schema_version (version, applied_at) VALUES (3, strftime('%s', 'now'));`,
];

/**
 * Escape a value for safe use in a SQL `LIKE ... ESCAPE '\'` pattern.
 * IMAP folder paths may legitimately contain `%` or `_`, which are LIKE
 * wildcards; without escaping, a folder named `A_B` would match siblings
 * like `AXB` and corrupt/delete unrelated rows.
 */
function escapeLike(value: string): string {
  return value.replace(/[\\%_]/g, '\\$&');
}

export class Database {
  readonly conn: SqliteDb;
  fts: FtsIndex | null = null;

  private constructor(conn: SqliteDb) {
    this.conn = conn;
  }

  static open(dbPath: string): Database {
    const conn = new BetterSqlite3(dbPath);
    conn.pragma('journal_mode = WAL');
    conn.pragma('synchronous = NORMAL');
    conn.pragma('foreign_keys = ON');
    conn.pragma('temp_store = MEMORY');
    conn.pragma('cache_size = -20000');

    const db = new Database(conn);
    db.migrate();
    return db;
  }

  private migrate(): void {
    this.conn.exec(`
      CREATE TABLE IF NOT EXISTS schema_version (
        version INTEGER PRIMARY KEY,
        applied_at INTEGER NOT NULL
      )
    `);

    const currentVersion = (
      this.conn.prepare('SELECT MAX(version) as v FROM schema_version').get() as { v: number | null }
    ).v ?? 0;

    for (let i = currentVersion; i < MIGRATIONS.length; i++) {
      // Wrap each migration unit in a transaction so a crash mid-migration
      // cannot leave the schema half-applied (partial DDL + missing version row).
      this.conn.transaction(() => this.conn.exec(MIGRATIONS[i]))();
    }
  }

  close(): void {
    this.conn.close();
  }

  begin(): void {
    this.conn.exec('BEGIN');
  }

  commit(): void {
    this.conn.exec('COMMIT');
  }

  rollback(): void {
    this.conn.exec('ROLLBACK');
  }

  // ─── Settings ───

  getSetting(key: string, defaultValue?: string): string | null {
    const row = this.conn.prepare('SELECT value FROM settings WHERE key = ?').get(key) as { value: string } | undefined;
    return row?.value ?? defaultValue ?? null;
  }

  setSetting(key: string, value: string): void {
    this.conn.prepare('INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?').run(key, value, value);
  }

  // ─── Accounts ───

  insertAccount(
    providerId: string, displayName: string, kind: string,
    host: string, port: number, useSsl: boolean, username: string,
  ): number {
    const result = this.conn.prepare(
      'INSERT INTO accounts (provider_id, display_name, kind, host, port, use_ssl, username) VALUES (?, ?, ?, ?, ?, ?, ?)',
    ).run(providerId, displayName, kind, host, port, useSsl ? 1 : 0, username);
    return Number(result.lastInsertRowid);
  }

  listAccounts(): any[] {
    return this.conn.prepare('SELECT * FROM accounts ORDER BY id').all();
  }

  getAccount(accountId: number): any | null {
    return this.conn.prepare('SELECT * FROM accounts WHERE id = ?').get(accountId) ?? null;
  }

  updateAccount(
    accountId: number, displayName: string, host: string,
    port: number, useSsl: boolean, username: string,
  ): void {
    this.conn.prepare(
      'UPDATE accounts SET display_name = ?, host = ?, port = ?, use_ssl = ?, username = ? WHERE id = ?',
    ).run(displayName, host, port, useSsl ? 1 : 0, username, accountId);
  }

  updateAccountLastSync(accountId: number, ts: number): void {
    this.conn.prepare('UPDATE accounts SET last_sync_at = ? WHERE id = ?').run(ts, accountId);
  }

  deleteAccount(accountId: number): void {
    this.conn.prepare('DELETE FROM accounts WHERE id = ?').run(accountId);
  }

  // ─── Folders ───

  upsertFolder(accountId: number, folderPath: string, delimiter: string): number {
    const existing = this.conn.prepare(
      'SELECT id FROM folders WHERE account_id = ? AND path = ?',
    ).get(accountId, folderPath) as { id: number } | undefined;

    if (existing) return existing.id;

    const result = this.conn.prepare(
      'INSERT INTO folders (account_id, path, delimiter) VALUES (?, ?, ?)',
    ).run(accountId, folderPath, delimiter);
    return Number(result.lastInsertRowid);
  }

  getFolder(folderId: number): any | null {
    return this.conn.prepare('SELECT * FROM folders WHERE id = ?').get(folderId) ?? null;
  }

  listFolders(accountId: number): any[] {
    return this.conn.prepare('SELECT * FROM folders WHERE account_id = ? ORDER BY path').all(accountId);
  }

  updateFolderUidState(folderId: number, uidvalidity: number, uidnext: number): void {
    this.conn.prepare('UPDATE folders SET uidvalidity = ?, uidnext = ? WHERE id = ?').run(uidvalidity, uidnext, folderId);
  }

  renameFolder(folderId: number, newPath: string): void {
    const folder = this.getFolder(folderId);
    if (!folder) return;
    if (folder.path === newPath) return;
    const conflict = this.conn.prepare(
      'SELECT id FROM folders WHERE account_id = ? AND path = ? AND id != ?',
    ).get(folder.account_id, newPath, folderId);
    if (conflict) throw new Error(`Una cartella con il percorso "${newPath}" esiste già`);
    const descendants = this.conn.prepare(
      "SELECT id, path FROM folders WHERE account_id = ? AND path LIKE ? ESCAPE '\\'",
    ).all(folder.account_id, `${escapeLike(folder.path)}/%`) as Array<{ id: number; path: string }>;
    this.begin();
    try {
      this.conn.prepare('UPDATE folders SET path = ? WHERE id = ?').run(newPath, folderId);
      for (const d of descendants) {
        const rest = d.path.substring(folder.path.length);
        this.conn.prepare('UPDATE folders SET path = ? WHERE id = ?').run(newPath + rest, d.id);
      }
      this.commit();
    } catch (err) {
      this.rollback();
      throw err;
    }
  }

  /** Resolve the target folder plus, when recursive, all its descendants. */
  private resolveFolderIds(
    folder: { account_id: number; path: string }, folderId: number, recursive: boolean,
  ): number[] {
    if (!recursive) return [folderId];
    const rows = this.conn.prepare(
      "SELECT id FROM folders WHERE account_id = ? AND (id = ? OR path LIKE ? ESCAPE '\\')",
    ).all(folder.account_id, folderId, `${escapeLike(folder.path)}/%`) as Array<{ id: number }>;
    return rows.map((r) => r.id);
  }

  /**
   * Remove the placements of the given folders, then delete and tombstone only
   * the messages that are left with no placement in ANY folder. Messages shared
   * with other folders (deduplication) are preserved. Must run inside a
   * transaction. Returns the messages that were fully removed (for blob cleanup).
   */
  private purgeFolderPlacements(folderIds: number[]): Array<{ contentHash: string; blobPath: string }> {
    if (folderIds.length === 0) return [];
    const placeholders = folderIds.map(() => '?').join(', ');

    const candidates = this.conn.prepare(
      `SELECT DISTINCT m.id, m.content_hash, m.blob_path
         FROM messages m
         JOIN message_placements mp ON mp.message_id = m.id
        WHERE mp.folder_id IN (${placeholders})`,
    ).all(...folderIds) as Array<{ id: number; content_hash: string; blob_path: string }>;

    this.conn.prepare(
      `DELETE FROM message_placements WHERE folder_id IN (${placeholders})`,
    ).run(...folderIds);

    const stillPlaced = this.conn.prepare('SELECT 1 FROM message_placements WHERE message_id = ? LIMIT 1');
    const deleteMsg = this.conn.prepare('DELETE FROM messages WHERE id = ?');
    const tombstone = this.conn.prepare(
      'INSERT OR IGNORE INTO deleted_messages (content_hash, deleted_at) VALUES (?, ?)',
    );
    const now = Math.floor(Date.now() / 1000);
    const removed: Array<{ contentHash: string; blobPath: string }> = [];
    for (const msg of candidates) {
      if (stillPlaced.get(msg.id)) continue; // still referenced by another folder
      this.fts?.remove(msg.id);
      deleteMsg.run(msg.id);
      tombstone.run(msg.content_hash, now);
      removed.push({ contentHash: msg.content_hash, blobPath: msg.blob_path });
    }
    return removed;
  }

  deleteFolder(folderId: number): Array<{ contentHash: string; blobPath: string }> {
    const folder = this.getFolder(folderId);
    if (!folder) return [];
    const folderIds = this.resolveFolderIds(folder, folderId, true);
    return this.conn.transaction(() => {
      const removed = this.purgeFolderPlacements(folderIds);
      const placeholders = folderIds.map(() => '?').join(', ');
      this.conn.prepare(`DELETE FROM folders WHERE id IN (${placeholders})`).run(...folderIds);
      return removed;
    })();
  }

  // ─── Messages ───

  insertMessageIfNew(
    contentHash: string, messageId: string | null, subject: string | null,
    fromAddr: string | null, toAddrs: string[], ccAddrs: string[],
    dateSent: number | null, sizeBytes: number, hasAttachments: boolean,
    blobPath: string,
  ): number {
    const existing = this.conn.prepare(
      'SELECT id FROM messages WHERE content_hash = ?',
    ).get(contentHash) as { id: number } | undefined;

    if (existing) return existing.id;

    const now = Math.floor(Date.now() / 1000);
    const result = this.conn.prepare(
      `INSERT INTO messages
        (content_hash, message_id, subject, from_addr, to_addrs, cc_addrs, date_sent, size_bytes, has_attachments, blob_path, indexed_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    ).run(
      contentHash, messageId, subject, fromAddr,
      JSON.stringify(toAddrs), JSON.stringify(ccAddrs),
      dateSent, sizeBytes, hasAttachments ? 1 : 0, blobPath, now,
    );
    return Number(result.lastInsertRowid);
  }

  getMessage(messageId: number): any | null {
    return this.conn.prepare('SELECT * FROM messages WHERE id = ?').get(messageId) ?? null;
  }

  getMessageByHash(contentHash: string): any | null {
    return this.conn.prepare('SELECT * FROM messages WHERE content_hash = ?').get(contentHash) ?? null;
  }

  // ─── Placements ───

  insertPlacement(
    messageId: number, folderId: number, imapUid: number,
    uidvalidity: number, flags: string[],
  ): void {
    const now = Math.floor(Date.now() / 1000);
    this.conn.prepare(
      `INSERT INTO message_placements
        (message_id, folder_id, imap_uid, imap_uidvalidity, flags, fetched_at)
       VALUES (?, ?, ?, ?, ?, ?)
       ON CONFLICT(message_id, folder_id, imap_uid) DO UPDATE SET
         flags = excluded.flags,
         imap_uidvalidity = excluded.imap_uidvalidity,
         fetched_at = excluded.fetched_at`,
    ).run(messageId, folderId, imapUid, uidvalidity, JSON.stringify(flags), now);
  }

  listPlacementsForFolder(folderId: number): any[] {
    return this.conn.prepare(
      `SELECT mp.*, m.content_hash, m.subject, m.from_addr, m.date_sent, m.size_bytes, m.has_attachments, m.blob_path
       FROM message_placements mp
       JOIN messages m ON m.id = mp.message_id
       WHERE mp.folder_id = ?
       ORDER BY m.date_sent DESC`,
    ).all(folderId);
  }

  // ─── Deletion ───

  deleteMessage(contentHash: string): void {
    const msg = this.getMessageByHash(contentHash);
    if (!msg) return;

    this.begin();
    try {
      this.fts?.remove(msg.id);
      this.conn.prepare('DELETE FROM message_placements WHERE message_id = ?').run(msg.id);
      this.conn.prepare('DELETE FROM messages WHERE id = ?').run(msg.id);
      const now = Math.floor(Date.now() / 1000);
      this.conn.prepare(
        'INSERT OR IGNORE INTO deleted_messages (content_hash, deleted_at) VALUES (?, ?)',
      ).run(contentHash, now);
      this.commit();
    } catch (err) {
      this.rollback();
      throw err;
    }
  }

  isMessageDeleted(contentHash: string): boolean {
    const row = this.conn.prepare('SELECT 1 FROM deleted_messages WHERE content_hash = ?').get(contentHash);
    return row !== undefined;
  }

  deleteMessagesInFolder(folderId: number, recursive: boolean): Array<{ contentHash: string; blobPath: string }> {
    const folder = this.getFolder(folderId);
    if (!folder) return [];
    const folderIds = this.resolveFolderIds(folder, folderId, recursive);
    return this.conn.transaction(() => this.purgeFolderPlacements(folderIds))();
  }

  countMessagesInFolder(folderId: number, recursive: boolean): number {
    const folder = this.getFolder(folderId);
    if (!folder) return 0;

    if (recursive) {
      const row = this.conn.prepare(
        `SELECT COUNT(DISTINCT mp.message_id) as cnt
         FROM message_placements mp
         JOIN folders f ON f.id = mp.folder_id
         WHERE f.id = ? OR f.path LIKE ? ESCAPE '\\'`,
      ).get(folderId, `${escapeLike(folder.path)}/%`) as { cnt: number };
      return row.cnt;
    }

    const row = this.conn.prepare(
      'SELECT COUNT(DISTINCT message_id) as cnt FROM message_placements WHERE folder_id = ?',
    ).get(folderId) as { cnt: number };
    return row.cnt;
  }
}
