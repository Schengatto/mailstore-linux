import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { Database } from '../../src/main/storage/database';
import { BlobStore } from '../../src/main/storage/blob-store';
import { FtsIndex } from '../../src/main/storage/fts-index';
import { SyncService } from '../../src/main/services/sync-service';
import { FakeImapClient } from './fake-imap';

const makeEmail = (subject: string, body: string): Buffer => {
  return Buffer.from(
    `From: sender@test.com\r\n` +
    `To: receiver@test.com\r\n` +
    `Subject: ${subject}\r\n` +
    `Date: Thu, 10 Apr 2026 12:00:00 +0200\r\n` +
    `Message-ID: <${subject.replace(/\s/g, '')}@test.com>\r\n` +
    `Content-Type: text/plain; charset=utf-8\r\n` +
    `\r\n` +
    `${body}\r\n`
  );
};

describe('SyncService', () => {
  let tmpDir: string;
  let db: Database;
  let blobs: BlobStore;
  let fts: FtsIndex;
  let fakeImap: FakeImapClient;
  let accountId: number;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'sync-test-'));
    db = Database.open(path.join(tmpDir, 'catalog.db'));
    blobs = new BlobStore(tmpDir);
    fts = new FtsIndex(db.conn);
    fakeImap = new FakeImapClient();
    accountId = db.insertAccount('gmail', 'Test', 'gmail', 'imap.gmail.com', 993, true, 'test@gmail.com');
  });

  afterEach(() => {
    db.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('syncs messages from IMAP to local store', async () => {
    fakeImap.addFolder('INBOX', 1, [
      { uid: 1, raw: makeEmail('First', 'Hello') },
      { uid: 2, raw: makeEmail('Second', 'World') },
    ]);
    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    const stats = await svc.run();
    expect(stats.messagesAdded).toBe(2);
    expect(stats.foldersProcessed).toBe(1);
    expect(stats.errors).toHaveLength(0);
  });

  it('deduplicates identical messages', async () => {
    const email = makeEmail('Same', 'Content');
    fakeImap.addFolder('INBOX', 1, [{ uid: 1, raw: email }]);
    fakeImap.addFolder('Sent', 2, [{ uid: 1, raw: email }]);
    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    const stats = await svc.run();
    expect(stats.messagesAdded).toBe(1);
    expect(stats.placementsAdded).toBe(2);
  });

  it('skips tombstoned messages', async () => {
    const email = makeEmail('Deleted', 'Gone');
    const hash = require('crypto').createHash('sha256').update(email).digest('hex');
    db.conn.prepare('INSERT INTO deleted_messages (content_hash, deleted_at) VALUES (?, ?)').run(hash, Math.floor(Date.now() / 1000));
    fakeImap.addFolder('INBOX', 1, [{ uid: 1, raw: email }]);
    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    const stats = await svc.run();
    expect(stats.messagesAdded).toBe(0);
  });

  it('reports progress', async () => {
    fakeImap.addFolder('INBOX', 1, [
      { uid: 1, raw: makeEmail('Msg1', 'Body1') },
    ]);
    const progress: Array<{ path: string; current: number; total: number }> = [];
    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass', (p, c, t) => {
      progress.push({ path: p, current: c, total: t });
    });
    await svc.run();
    expect(progress.length).toBeGreaterThan(0);
    expect(progress[0].path).toBe('INBOX');
  });

  it('cancellation stops sync', async () => {
    fakeImap.addFolder('INBOX', 1, [
      { uid: 1, raw: makeEmail('Msg1', 'Body1') },
      { uid: 2, raw: makeEmail('Msg2', 'Body2') },
      { uid: 3, raw: makeEmail('Msg3', 'Body3') },
    ]);
    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    svc.cancel();
    const stats = await svc.run();
    expect(stats.messagesAdded).toBeLessThan(3);
  });

  it('does not advance the folder UID watermark when cancelled mid-folder', async () => {
    fakeImap.addFolder('INBOX', 1, [
      { uid: 1, raw: makeEmail('Msg1', 'Body1') },
      { uid: 2, raw: makeEmail('Msg2', 'Body2') },
      { uid: 3, raw: makeEmail('Msg3', 'Body3') },
    ]);
    let svc: SyncService | undefined;
    svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass',
      (_path, current) => { if (current === 1) svc?.cancel(); });
    const stats = await svc.run();

    expect(stats.messagesAdded).toBeLessThan(3);
    const folder = db.listFolders(accountId).find((f: any) => f.path === 'INBOX');
    expect(folder).toBeDefined();
    // uidnext must stay at the default (1), NOT jump to the server's uidnext (4),
    // otherwise the UIDs we never fetched would be skipped forever.
    expect(folder.uidnext).toBe(1);
  });

  it('advances the folder UID watermark after a complete folder sync', async () => {
    fakeImap.addFolder('INBOX', 7, [
      { uid: 1, raw: makeEmail('A', 'a') },
      { uid: 2, raw: makeEmail('B', 'b') },
    ]);
    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    await svc.run();
    const folder = db.listFolders(accountId).find((f: any) => f.path === 'INBOX');
    expect(folder.uidvalidity).toBe(7);
    expect(folder.uidnext).toBe(3); // max uid (2) + 1
  });
});
