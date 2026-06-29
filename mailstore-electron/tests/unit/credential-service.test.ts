import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { CredentialService } from '../../src/main/services/credential-service';

describe('CredentialService', () => {
  let tmpDir: string;
  let svc: CredentialService;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'cred-test-'));
    svc = new CredentialService(tmpDir);
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  describe('plaintext mode', () => {
    it('starts with no credentials', () => {
      expect(svc.isEncrypted()).toBe(false);
      expect(svc.exists()).toBe(false);
    });

    it('set and get password', () => {
      svc.setPassword(1, 'user@test.com', 'secret123');
      expect(svc.getPassword(1)).toBe('secret123');
    });

    it('overwrite existing password', () => {
      svc.setPassword(1, 'user@test.com', 'old');
      svc.setPassword(1, 'user@test.com', 'new');
      expect(svc.getPassword(1)).toBe('new');
    });

    it('removePassword removes credential', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.removePassword(1);
      expect(() => svc.getPassword(1)).toThrow();
    });

    it('persists to disk', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      const svc2 = new CredentialService(tmpDir);
      svc2.load();
      expect(svc2.getPassword(1)).toBe('secret');
    });
  });

  describe('encrypted mode', () => {
    it('setMasterPassword encrypts vault', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master123');
      expect(svc.isEncrypted()).toBe(true);
      expect(fs.existsSync(path.join(tmpDir, 'credentials.json'))).toBe(false);
    });

    it('unlock decrypts vault', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master123');
      svc.lock();
      const ok = svc.unlock('master123');
      expect(ok).toBe(true);
      expect(svc.getPassword(1)).toBe('secret');
    });

    it('unlock fails with wrong password', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master123');
      svc.lock();
      const ok = svc.unlock('wrong');
      expect(ok).toBe(false);
    });

    it('changeMasterPassword re-encrypts vault', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('old');
      svc.changeMasterPassword('old', 'new');
      svc.lock();
      expect(svc.unlock('old')).toBe(false);
      expect(svc.unlock('new')).toBe(true);
      expect(svc.getPassword(1)).toBe('secret');
    });

    it('rejects a credential file with tampered scrypt parameters', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master123');
      const encPath = path.join(tmpDir, 'credentials.enc');
      const data = fs.readFileSync(encPath);
      // N is stored at offset 8 (magic) + 32 (salt) = 40. Overwrite it with an
      // oversized value (DoS attempt); unlock must reject it rather than run scrypt.
      data.writeUInt32LE(2 ** 31, 40);
      fs.writeFileSync(encPath, data);
      const svc2 = new CredentialService(tmpDir);
      expect(svc2.unlock('master123')).toBe(false);
    });

    it('removeMasterPassword decrypts to plaintext', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master');
      svc.removeMasterPassword('master');
      expect(svc.isEncrypted()).toBe(false);
      expect(svc.getPassword(1)).toBe('secret');
    });
  });
});
