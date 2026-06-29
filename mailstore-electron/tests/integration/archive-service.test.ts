import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { ArchiveService } from '../../src/main/services/archive-service';

describe('ArchiveService', () => {
  let tmpDir: string;
  let svc: ArchiveService;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'archive-test-'));
    svc = new ArchiveService(tmpDir);
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('create initializes archive directory and database', () => {
    const archive = svc.create('default');
    expect(fs.existsSync(path.join(tmpDir, 'archives', 'default', 'catalog.db'))).toBe(true);
    archive.close();
  });

  it('create throws for invalid name', () => {
    expect(() => svc.create('bad name!')).toThrow();
  });

  it('create throws for duplicate name', () => {
    svc.create('test').close();
    expect(() => svc.create('test')).toThrow();
  });

  it('open returns existing archive', () => {
    svc.create('default').close();
    const archive = svc.open('default');
    expect(archive.name).toBe('default');
    archive.close();
  });

  it('open throws for nonexistent archive', () => {
    expect(() => svc.open('nonexistent')).toThrow();
  });

  it('list returns archive descriptors without opening connections', () => {
    svc.create('alpha').close();
    svc.create('beta').close();
    const archives = svc.list();
    expect(archives.map((a) => a.name)).toEqual(['alpha', 'beta']);
    // Descriptors are plain metadata — no live db handle to close.
    expect(archives.every((a) => typeof a.root === 'string' && !('close' in a))).toBe(true);
  });

  it('deleteMessageById removes message and blob', () => {
    const archive = svc.create('default');
    const hash = 'a'.repeat(64);
    archive.blobs.store(hash, Buffer.from('test'));
    archive.db.insertMessageIfNew(hash, null, 'Sub', 'f@t.com', [], [], null, 100, false, archive.blobs.relativePath(hash));
    const msg = archive.db.getMessageByHash(hash);
    archive.deleteMessageById(msg.id);
    expect(archive.db.getMessageByHash(hash)).toBeNull();
    expect(archive.blobs.exists(hash)).toBe(false);
    expect(archive.db.isMessageDeleted(hash)).toBe(true);
    archive.close();
  });
});
