import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { Database } from '../../src/main/storage/database';
import { FtsIndex } from '../../src/main/storage/fts-index';

describe('FtsIndex', () => {
  let tmpDir: string;
  let db: Database;
  let fts: FtsIndex;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'fts-test-'));
    db = Database.open(path.join(tmpDir, 'catalog.db'));
    fts = new FtsIndex(db.conn);
  });

  afterEach(() => {
    db.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('index and search finds message by subject', () => {
    fts.index(1, 'Riunione di lunedì', 'mario@test.com', 'Ciao, confermiamo la riunione', null);
    const results = fts.search('riunione');
    expect(results).toContain(1);
  });

  it('search is accent-insensitive', () => {
    fts.index(1, 'Perché no', null, '', null);
    expect(fts.search('perche')).toContain(1);
    expect(fts.search('perché')).toContain(1);
  });

  it('search supports boolean AND', () => {
    fts.index(1, 'Riunione importante', null, 'meeting details', null);
    fts.index(2, 'Riunione facoltativa', null, 'optional stuff', null);
    const results = fts.search('riunione AND importante');
    expect(results).toContain(1);
    expect(results).not.toContain(2);
  });

  it('search returns empty for no match', () => {
    fts.index(1, 'Hello', null, 'World', null);
    expect(fts.search('nonexistent')).toEqual([]);
  });

  it('search returns empty for malformed query', () => {
    fts.index(1, 'Test', null, '', null);
    expect(fts.search('AND OR NOT')).toEqual([]);
  });

  it('remove deletes from index', () => {
    fts.index(1, 'Findme', null, '', null);
    expect(fts.search('findme')).toContain(1);
    fts.remove(1);
    expect(fts.search('findme')).toEqual([]);
  });

  it('index replaces existing entry', () => {
    fts.index(1, 'Old subject', null, '', null);
    fts.index(1, 'New subject', null, '', null);
    expect(fts.search('old')).toEqual([]);
    expect(fts.search('new')).toContain(1);
  });

  it('respects limit parameter', () => {
    for (let i = 1; i <= 10; i++) {
      fts.index(i, `Message ${i}`, null, 'common keyword', null);
    }
    const results = fts.search('common', 5);
    expect(results).toHaveLength(5);
  });
});
