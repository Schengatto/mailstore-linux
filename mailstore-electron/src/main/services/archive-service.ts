import fs from 'fs';
import path from 'path';
import { Database } from '../storage/database';
import { BlobStore } from '../storage/blob-store';

const NAME_RE = /^[a-zA-Z0-9_-]+$/;

export interface Archive {
  name: string;
  root: string;
  db: Database;
  blobs: BlobStore;
  close(): void;
  deleteMessageById(messageId: number): void;
  deleteFolderContents(folderId: number): number;
}

/** Lightweight archive descriptor that holds no open database handle. */
export interface ArchiveInfo {
  name: string;
  root: string;
}

export class ArchiveService {
  private readonly archivesDir: string;

  constructor(dataDir: string) {
    this.archivesDir = path.join(dataDir, 'archives');
    fs.mkdirSync(this.archivesDir, { recursive: true });
  }

  private validateName(name: string): void {
    if (!name || !NAME_RE.test(name)) {
      throw new Error(`Invalid archive name: ${name}`);
    }
  }

  create(name: string): Archive {
    this.validateName(name);
    const root = path.join(this.archivesDir, name);
    if (fs.existsSync(root)) {
      throw new Error(`Archive already exists: ${name}`);
    }
    fs.mkdirSync(root, { recursive: true });
    const db = Database.open(path.join(root, 'catalog.db'));
    const blobs = new BlobStore(root);
    return this.makeArchive(name, root, db, blobs);
  }

  open(name: string): Archive {
    this.validateName(name);
    const root = path.join(this.archivesDir, name);
    if (!fs.existsSync(root)) {
      throw new Error(`Archive not found: ${name}`);
    }
    const db = Database.open(path.join(root, 'catalog.db'));
    const blobs = new BlobStore(root);
    return this.makeArchive(name, root, db, blobs);
  }

  openOrCreate(name: string): Archive {
    this.validateName(name);
    const root = path.join(this.archivesDir, name);
    const catalogPath = path.join(root, 'catalog.db');
    if (fs.existsSync(catalogPath)) {
      return this.open(name);
    }
    if (!fs.existsSync(root)) {
      fs.mkdirSync(root, { recursive: true });
    }
    const db = Database.open(catalogPath);
    const blobs = new BlobStore(root);
    return this.makeArchive(name, root, db, blobs);
  }

  /**
   * List archives as lightweight descriptors. Does NOT open database
   * connections — callers that need a live handle must call open() explicitly
   * (and close it), so repeated listing can't leak file descriptors.
   */
  list(): ArchiveInfo[] {
    if (!fs.existsSync(this.archivesDir)) return [];
    return fs.readdirSync(this.archivesDir)
      .filter((name) => NAME_RE.test(name))
      .filter((name) => fs.existsSync(path.join(this.archivesDir, name, 'catalog.db')))
      .sort()
      .map((name) => ({ name, root: path.join(this.archivesDir, name) }));
  }

  private makeArchive(name: string, root: string, db: Database, blobs: BlobStore): Archive {
    return {
      name,
      root,
      db,
      blobs,
      close() { db.close(); },
      deleteMessageById(messageId: number) {
        const msg = db.getMessage(messageId);
        if (!msg) return;
        db.deleteMessage(msg.content_hash);
        blobs.delete(msg.blob_path);
      },
      deleteFolderContents(folderId: number) {
        const deleted = db.deleteMessagesInFolder(folderId, true);
        for (const { blobPath } of deleted) {
          blobs.delete(blobPath);
        }
        return deleted.length;
      },
    };
  }
}
