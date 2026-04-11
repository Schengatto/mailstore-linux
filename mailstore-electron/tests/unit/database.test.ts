import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { Database } from '../../src/main/storage/database';

describe('Database', () => {
  let tmpDir: string;
  let db: Database;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'db-test-'));
    db = Database.open(path.join(tmpDir, 'catalog.db'));
  });

  afterEach(() => {
    db.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  describe('migrations', () => {
    it('creates schema_version table', () => {
      const row = db.conn.prepare('SELECT MAX(version) as v FROM schema_version').get() as { v: number };
      expect(row.v).toBeGreaterThanOrEqual(3);
    });

    it('creates all required tables', () => {
      const tables = db.conn
        .prepare("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        .all()
        .map((r: any) => r.name);
      expect(tables).toContain('settings');
      expect(tables).toContain('accounts');
      expect(tables).toContain('folders');
      expect(tables).toContain('messages');
      expect(tables).toContain('message_placements');
      expect(tables).toContain('deleted_messages');
    });

    it('creates FTS5 virtual table', () => {
      const tables = db.conn
        .prepare("SELECT name FROM sqlite_master WHERE type='table' AND name='messages_fts'")
        .all();
      expect(tables).toHaveLength(1);
    });
  });

  describe('settings', () => {
    it('getSetting returns null for missing key', () => {
      expect(db.getSetting('nonexistent')).toBeNull();
    });

    it('getSetting returns default for missing key', () => {
      expect(db.getSetting('nonexistent', 'fallback')).toBe('fallback');
    });

    it('setSetting and getSetting roundtrip', () => {
      db.setSetting('theme', 'dark');
      expect(db.getSetting('theme')).toBe('dark');
    });

    it('setSetting overwrites existing value', () => {
      db.setSetting('theme', 'dark');
      db.setSetting('theme', 'light');
      expect(db.getSetting('theme')).toBe('light');
    });
  });

  describe('accounts', () => {
    it('insertAccount returns id', () => {
      const id = db.insertAccount('gmail', 'My Gmail', 'gmail', 'imap.gmail.com', 993, true, 'user@gmail.com');
      expect(id).toBeGreaterThan(0);
    });

    it('listAccounts returns all accounts', () => {
      db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'a@gmail.com');
      db.insertAccount('tiscali', 'Tiscali', 'tiscali', 'imapmail.tiscali.it', 993, true, 'b@tiscali.it');
      expect(db.listAccounts()).toHaveLength(2);
    });

    it('getAccount returns account by id', () => {
      const id = db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'user@gmail.com');
      const account = db.getAccount(id);
      expect(account).not.toBeNull();
      expect(account!.username).toBe('user@gmail.com');
      expect(account!.provider_id).toBe('gmail');
    });

    it('deleteAccount removes account', () => {
      const id = db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'user@gmail.com');
      db.deleteAccount(id);
      expect(db.getAccount(id)).toBeNull();
    });
  });

  describe('folders', () => {
    let accountId: number;

    beforeEach(() => {
      accountId = db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'user@gmail.com');
    });

    it('upsertFolder returns folder id', () => {
      const id = db.upsertFolder(accountId, 'INBOX', '/');
      expect(id).toBeGreaterThan(0);
    });

    it('upsertFolder is idempotent', () => {
      const id1 = db.upsertFolder(accountId, 'INBOX', '/');
      const id2 = db.upsertFolder(accountId, 'INBOX', '/');
      expect(id1).toBe(id2);
    });

    it('listFolders returns folders for account', () => {
      db.upsertFolder(accountId, 'INBOX', '/');
      db.upsertFolder(accountId, 'Sent', '/');
      expect(db.listFolders(accountId)).toHaveLength(2);
    });
  });

  describe('messages', () => {
    it('insertMessageIfNew returns message id', () => {
      const id = db.insertMessageIfNew(
        'a'.repeat(64), null, 'Test', 'from@test.com',
        ['to@test.com'], [], Math.floor(Date.now() / 1000),
        1024, false, 'blobs/aa/aaa...eml',
      );
      expect(id).toBeGreaterThan(0);
    });

    it('insertMessageIfNew deduplicates by content_hash', () => {
      const hash = 'b'.repeat(64);
      const id1 = db.insertMessageIfNew(hash, null, 'Test', 'from@test.com', [], [], null, 1024, false, 'blobs/bb/bbb.eml');
      const id2 = db.insertMessageIfNew(hash, null, 'Test2', 'other@test.com', [], [], null, 2048, false, 'blobs/bb/bbb.eml');
      expect(id1).toBe(id2);
    });
  });

  describe('placements', () => {
    let accountId: number;
    let folderId: number;
    let messageId: number;

    beforeEach(() => {
      accountId = db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'u@g.com');
      folderId = db.upsertFolder(accountId, 'INBOX', '/');
      messageId = db.insertMessageIfNew('c'.repeat(64), null, 'Subj', 'f@t.com', [], [], null, 100, false, 'blobs/cc/ccc.eml');
    });

    it('insertPlacement creates placement', () => {
      db.insertPlacement(messageId, folderId, 1, 12345, ['\\Seen']);
      const placements = db.listPlacementsForFolder(folderId);
      expect(placements).toHaveLength(1);
      expect(placements[0].imap_uid).toBe(1);
    });

    it('insertPlacement is idempotent', () => {
      db.insertPlacement(messageId, folderId, 1, 12345, []);
      db.insertPlacement(messageId, folderId, 1, 12345, []);
      expect(db.listPlacementsForFolder(folderId)).toHaveLength(1);
    });
  });

  describe('deletion', () => {
    it('deleteMessage creates tombstone', () => {
      const hash = 'd'.repeat(64);
      db.insertMessageIfNew(hash, null, 'Sub', 'f@t.com', [], [], null, 100, false, 'blobs/dd/ddd.eml');
      db.deleteMessage(hash);
      expect(db.isMessageDeleted(hash)).toBe(true);
    });

    it('isMessageDeleted returns false for unknown hash', () => {
      expect(db.isMessageDeleted('e'.repeat(64))).toBe(false);
    });
  });

  describe('transactions', () => {
    it('rollback reverts changes', () => {
      db.begin();
      db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'u@g.com');
      db.rollback();
      expect(db.listAccounts()).toHaveLength(0);
    });
  });
});
