import type { Database as SqliteDb } from 'better-sqlite3';

/**
 * FtsIndex wraps the messages_fts virtual table (contentless FTS5).
 *
 * Because contentless FTS5 tables do not store original column values,
 * a shadow table `messages_fts_shadow` is used to retain the indexed text
 * so that the FTS5 special "delete" command can be issued with the correct
 * content when a row must be replaced or removed.
 */
export class FtsIndex {
  private readonly conn: SqliteDb;

  constructor(conn: SqliteDb) {
    this.conn = conn;
    this.conn.exec(`
      CREATE TABLE IF NOT EXISTS messages_fts_shadow (
        rowid INTEGER PRIMARY KEY,
        subject TEXT NOT NULL,
        from_addr TEXT NOT NULL,
        body_text TEXT NOT NULL,
        attachments_text TEXT NOT NULL
      )
    `);
  }

  index(
    messageId: number,
    subject: string | null,
    fromAddr: string | null,
    bodyText: string | null,
    attachmentsText: string | null,
  ): void {
    this._delete(messageId);
    const s = subject ?? '';
    const f = fromAddr ?? '';
    const b = bodyText ?? '';
    const a = attachmentsText ?? '';
    this.conn.prepare(
      'INSERT INTO messages_fts (rowid, subject, from_addr, body_text, attachments_text) VALUES (?, ?, ?, ?, ?)',
    ).run(messageId, s, f, b, a);
    this.conn.prepare(
      'INSERT OR REPLACE INTO messages_fts_shadow (rowid, subject, from_addr, body_text, attachments_text) VALUES (?, ?, ?, ?, ?)',
    ).run(messageId, s, f, b, a);
  }

  search(query: string, limit: number = 1000): number[] {
    try {
      const rows = this.conn.prepare(
        'SELECT rowid FROM messages_fts WHERE messages_fts MATCH ? ORDER BY rank LIMIT ?',
      ).all(query, limit) as Array<{ rowid: number }>;
      return rows.map((r) => r.rowid);
    } catch {
      return [];
    }
  }

  remove(messageId: number): void {
    this._delete(messageId);
  }

  private _delete(messageId: number): void {
    const existing = this.conn.prepare(
      'SELECT subject, from_addr, body_text, attachments_text FROM messages_fts_shadow WHERE rowid = ?',
    ).get(messageId) as { subject: string; from_addr: string; body_text: string; attachments_text: string } | undefined;
    if (!existing) return;
    this.conn.prepare(
      "INSERT INTO messages_fts (messages_fts, rowid, subject, from_addr, body_text, attachments_text) VALUES ('delete', ?, ?, ?, ?, ?)",
    ).run(messageId, existing.subject, existing.from_addr, existing.body_text, existing.attachments_text);
    this.conn.prepare('DELETE FROM messages_fts_shadow WHERE rowid = ?').run(messageId);
  }
}
