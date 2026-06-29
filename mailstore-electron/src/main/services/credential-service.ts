import fs from 'fs';
import path from 'path';
import crypto from 'crypto';
import { areScryptParamsValid } from '../security';

const MAGIC = Buffer.from('MSELCR02');
const SCRYPT_N = 2 ** 17;
const SCRYPT_R = 8;
const SCRYPT_P = 1;
const KEY_LEN = 32;
const SALT_LEN = 32;
const IV_LEN = 12;

interface CredentialEntry {
  account_id: number;
  username: string;
  password: string;
}

interface CredentialPayload {
  version: 1;
  credentials: CredentialEntry[];
}

export class CredentialService {
  private readonly dataDir: string;
  private credentials: CredentialEntry[] = [];
  private encryptionKey: Buffer | null = null;
  private _salt: Buffer | null = null;
  private _isEncrypted: boolean;

  constructor(dataDir: string) {
    this.dataDir = dataDir;
    this._isEncrypted = fs.existsSync(this.encPath());
    if (!this._isEncrypted) {
      this.load();
    }
  }

  private jsonPath(): string {
    return path.join(this.dataDir, 'credentials.json');
  }

  private encPath(): string {
    return path.join(this.dataDir, 'credentials.enc');
  }

  isEncrypted(): boolean {
    return this._isEncrypted;
  }

  exists(): boolean {
    return fs.existsSync(this.jsonPath()) || fs.existsSync(this.encPath());
  }

  isUnlocked(): boolean {
    return !this._isEncrypted || this.encryptionKey !== null;
  }

  load(): void {
    if (this._isEncrypted) return;
    if (!fs.existsSync(this.jsonPath())) return;
    const data = JSON.parse(fs.readFileSync(this.jsonPath(), 'utf-8')) as CredentialPayload;
    this.credentials = data.credentials;
  }

  lock(): void {
    this.encryptionKey = null;
    this._salt = null;
    this.credentials = [];
  }

  getPassword(accountId: number): string {
    const entry = this.credentials.find((c) => c.account_id === accountId);
    if (!entry) throw new Error(`No credentials for account ${accountId}`);
    return entry.password;
  }

  setPassword(accountId: number, username: string, password: string): void {
    const idx = this.credentials.findIndex((c) => c.account_id === accountId);
    if (idx >= 0) {
      this.credentials[idx] = { account_id: accountId, username, password };
    } else {
      this.credentials.push({ account_id: accountId, username, password });
    }
    this.save();
  }

  removePassword(accountId: number): void {
    this.credentials = this.credentials.filter((c) => c.account_id !== accountId);
    this.save();
  }

  unlock(masterPassword: string): boolean {
    if (!fs.existsSync(this.encPath())) return false;

    const fileData = fs.readFileSync(this.encPath());
    const magic = fileData.subarray(0, 8);
    if (!magic.equals(MAGIC)) return false;

    const salt = fileData.subarray(8, 8 + SALT_LEN);
    const n = fileData.readUInt32LE(8 + SALT_LEN);
    const r = fileData.readUInt32LE(8 + SALT_LEN + 4);
    const p = fileData.readUInt32LE(8 + SALT_LEN + 8);
    // Reject tampered work factors before handing them to scrypt (DoS guard).
    if (!areScryptParamsValid(n, r, p)) return false;
    const iv = fileData.subarray(8 + SALT_LEN + 12, 8 + SALT_LEN + 12 + IV_LEN);
    const ciphertext = fileData.subarray(8 + SALT_LEN + 12 + IV_LEN);

    try {
      const key = crypto.scryptSync(masterPassword, salt, KEY_LEN, { N: n, r, p, maxmem: 256 * 1024 * 1024 });
      const authTagLen = 16;
      const encData = ciphertext.subarray(0, ciphertext.length - authTagLen);
      const authTag = ciphertext.subarray(ciphertext.length - authTagLen);

      const decipher = crypto.createDecipheriv('aes-256-gcm', key, iv);
      decipher.setAuthTag(authTag);
      const decrypted = Buffer.concat([decipher.update(encData), decipher.final()]);

      const payload = JSON.parse(decrypted.toString('utf-8')) as CredentialPayload;
      this.credentials = payload.credentials;
      this.encryptionKey = key;
      this._salt = salt;
      return true;
    } catch {
      return false;
    }
  }

  setMasterPassword(masterPassword: string): void {
    if (this._isEncrypted) throw new Error('Vault is already encrypted');

    this._salt = crypto.randomBytes(SALT_LEN);
    this.encryptionKey = crypto.scryptSync(masterPassword, this._salt, KEY_LEN, { N: SCRYPT_N, r: SCRYPT_R, p: SCRYPT_P, maxmem: 256 * 1024 * 1024 });
    this._isEncrypted = true;
    this.save();

    if (fs.existsSync(this.jsonPath())) {
      fs.unlinkSync(this.jsonPath());
    }
  }

  changeMasterPassword(oldPassword: string, newPassword: string): void {
    if (!this.unlock(oldPassword)) {
      throw new Error('Invalid master password');
    }
    this._salt = crypto.randomBytes(SALT_LEN);
    this.encryptionKey = crypto.scryptSync(newPassword, this._salt, KEY_LEN, { N: SCRYPT_N, r: SCRYPT_R, p: SCRYPT_P, maxmem: 256 * 1024 * 1024 });
    this.save();
  }

  removeMasterPassword(masterPassword: string): void {
    if (!this.unlock(masterPassword)) {
      throw new Error('Invalid master password');
    }
    this._isEncrypted = false;
    this.encryptionKey = null;
    this._salt = null;
    this.save();

    if (fs.existsSync(this.encPath())) {
      fs.unlinkSync(this.encPath());
    }
  }

  private save(): void {
    const payload: CredentialPayload = { version: 1, credentials: this.credentials };
    if (this._isEncrypted && this.encryptionKey && this._salt) {
      this.saveEncrypted(payload);
    } else {
      this.savePlaintext(payload);
    }
  }

  private savePlaintext(payload: CredentialPayload): void {
    const json = JSON.stringify(payload, null, 2);
    atomicWrite(this.jsonPath(), Buffer.from(json, 'utf-8'));
  }

  private saveEncrypted(payload: CredentialPayload): void {
    const iv = crypto.randomBytes(IV_LEN);
    const cipher = crypto.createCipheriv('aes-256-gcm', this.encryptionKey!, iv);
    const plaintext = Buffer.from(JSON.stringify(payload), 'utf-8');
    const encrypted = Buffer.concat([cipher.update(plaintext), cipher.final()]);
    const authTag = cipher.getAuthTag();

    const header = Buffer.alloc(8 + SALT_LEN + 12 + IV_LEN);
    MAGIC.copy(header, 0);
    this._salt!.copy(header, 8);
    header.writeUInt32LE(SCRYPT_N, 8 + SALT_LEN);
    header.writeUInt32LE(SCRYPT_R, 8 + SALT_LEN + 4);
    header.writeUInt32LE(SCRYPT_P, 8 + SALT_LEN + 8);
    iv.copy(header, 8 + SALT_LEN + 12);

    const fileData = Buffer.concat([header, encrypted, authTag]);
    atomicWrite(this.encPath(), fileData);
  }
}

function atomicWrite(filePath: string, data: Buffer): void {
  const tmpPath = filePath + `.tmp.${crypto.randomBytes(4).toString('hex')}`;
  const fd = fs.openSync(tmpPath, 'w');
  try {
    fs.writeSync(fd, data);
    fs.fsyncSync(fd);
  } finally {
    fs.closeSync(fd);
  }
  fs.renameSync(tmpPath, filePath);
}
