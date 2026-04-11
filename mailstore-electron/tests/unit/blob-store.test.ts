import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { BlobStore } from '../../src/main/storage/blob-store';
import crypto from 'crypto';

describe('BlobStore', () => {
  let tmpDir: string;
  let store: BlobStore;

  const sampleContent = Buffer.from('Subject: Test\r\n\r\nHello');
  const sampleHash = crypto.createHash('sha256').update(sampleContent).digest('hex');

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'blobstore-test-'));
    store = new BlobStore(tmpDir);
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('relativePath uses first 2 hex chars for sharding', () => {
    const rel = store.relativePath(sampleHash);
    expect(rel).toBe(`blobs/${sampleHash.slice(0, 2)}/${sampleHash}.eml`);
  });

  it('store writes file and returns relative path', () => {
    const rel = store.store(sampleHash, sampleContent);
    expect(rel).toBe(`blobs/${sampleHash.slice(0, 2)}/${sampleHash}.eml`);
    const abs = path.join(tmpDir, rel);
    expect(fs.existsSync(abs)).toBe(true);
    expect(fs.readFileSync(abs)).toEqual(sampleContent);
  });

  it('store is idempotent', () => {
    const rel1 = store.store(sampleHash, sampleContent);
    const rel2 = store.store(sampleHash, sampleContent);
    expect(rel1).toBe(rel2);
  });

  it('exists returns false for missing blob', () => {
    expect(store.exists(sampleHash)).toBe(false);
  });

  it('exists returns true after store', () => {
    store.store(sampleHash, sampleContent);
    expect(store.exists(sampleHash)).toBe(true);
  });

  it('read returns stored content', () => {
    const rel = store.store(sampleHash, sampleContent);
    expect(store.read(rel)).toEqual(sampleContent);
  });

  it('delete removes blob file', () => {
    const rel = store.store(sampleHash, sampleContent);
    store.delete(rel);
    expect(store.exists(sampleHash)).toBe(false);
  });

  it('delete is idempotent for missing files', () => {
    expect(() => store.delete('blobs/aa/nonexistent.eml')).not.toThrow();
  });

  it('validateHash rejects invalid hashes', () => {
    expect(() => store.relativePath('not-a-hash')).toThrow();
    expect(() => store.relativePath('ABCD'.repeat(16))).toThrow();
    expect(() => store.relativePath('abcd'.repeat(15))).toThrow();
  });
});
