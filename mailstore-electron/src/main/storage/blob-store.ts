import fs from 'fs';
import path from 'path';
import crypto from 'crypto';

const HASH_RE = /^[0-9a-f]{64}$/;

export class BlobStore {
  private readonly root: string;

  constructor(archiveRoot: string) {
    this.root = archiveRoot;
  }

  private validateHash(h: string): void {
    if (!HASH_RE.test(h)) {
      throw new Error(`Invalid SHA256 hash: ${h}`);
    }
  }

  relativePath(h: string): string {
    this.validateHash(h);
    return `blobs/${h.slice(0, 2)}/${h}.eml`;
  }

  absolutePath(h: string): string {
    return path.join(this.root, this.relativePath(h));
  }

  exists(h: string): boolean {
    return fs.existsSync(this.absolutePath(h));
  }

  store(h: string, raw: Buffer): string {
    this.validateHash(h);
    const rel = this.relativePath(h);
    const abs = path.join(this.root, rel);

    if (fs.existsSync(abs)) {
      return rel;
    }

    const dir = path.dirname(abs);
    fs.mkdirSync(dir, { recursive: true });

    // Atomic write: temp file → fsync → rename
    const tmpPath = abs + `.tmp.${crypto.randomBytes(4).toString('hex')}`;
    const fd = fs.openSync(tmpPath, 'w');
    try {
      fs.writeSync(fd, raw);
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
    fs.renameSync(tmpPath, abs);

    return rel;
  }

  read(relativePath: string): Buffer {
    return fs.readFileSync(path.join(this.root, relativePath));
  }

  delete(relativePath: string): void {
    const abs = path.join(this.root, relativePath);
    try {
      fs.unlinkSync(abs);
    } catch (err: unknown) {
      if ((err as NodeJS.ErrnoException).code !== 'ENOENT') {
        console.error(`BlobStore.delete failed for ${relativePath}:`, err);
      }
    }
  }
}
