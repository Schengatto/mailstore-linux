import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { resolveDataDir } from '../../src/main/paths';

describe('resolveDataDir', () => {
  let tmpDir: string;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'mailstore-test-'));
    delete process.env.MAILSTORE_DATA_DIR;
    delete process.env.APPIMAGE;
    delete process.env.PORTABLE_EXECUTABLE_DIR;
    delete process.env.XDG_DATA_HOME;
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('uses MAILSTORE_DATA_DIR when set', () => {
    const dataDir = path.join(tmpDir, 'custom-data');
    process.env.MAILSTORE_DATA_DIR = dataDir;
    const result = resolveDataDir();
    expect(result).toBe(dataDir);
    expect(fs.existsSync(path.join(result, 'archives'))).toBe(true);
  });

  it('uses AppImage directory when APPIMAGE is set', () => {
    const appImagePath = path.join(tmpDir, 'MailStore.AppImage');
    fs.writeFileSync(appImagePath, '');
    process.env.APPIMAGE = appImagePath;
    const result = resolveDataDir();
    expect(result).toBe(path.join(tmpDir, 'data'));
  });

  it('uses PORTABLE_EXECUTABLE_DIR (Windows portable) when set', () => {
    const portableDir = path.join(tmpDir, 'usb', 'MailStore');
    fs.mkdirSync(portableDir, { recursive: true });
    process.env.PORTABLE_EXECUTABLE_DIR = portableDir;
    const result = resolveDataDir();
    expect(result).toBe(path.join(portableDir, 'data'));
  });

  it('uses XDG_DATA_HOME fallback', () => {
    process.env.XDG_DATA_HOME = path.join(tmpDir, '.local', 'share');
    const result = resolveDataDir(path.join('/usr', 'bin'));
    expect(result).toBe(path.join(tmpDir, '.local', 'share', 'mailstore'));
  });

  it('creates archives subdirectory', () => {
    const dataDir = path.join(tmpDir, 'data');
    process.env.MAILSTORE_DATA_DIR = dataDir;
    resolveDataDir();
    expect(fs.existsSync(path.join(dataDir, 'archives'))).toBe(true);
  });
});
