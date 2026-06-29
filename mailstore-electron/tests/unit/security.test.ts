import { describe, it, expect, vi } from 'vitest';
import {
  escapeRegExp,
  isSafeExternalUrl,
  sanitizeAttachmentFilename,
  areScryptParamsValid,
  hardenWindow,
} from '../../src/main/security';

describe('escapeRegExp', () => {
  it('escapes regex metacharacters', () => {
    expect(escapeRegExp('a+b.(c)')).toBe('a\\+b\\.\\(c\\)');
  });

  it('makes an injected Content-ID match literally', () => {
    const cid = 'a+b';
    const re = new RegExp(`cid:${escapeRegExp(cid)}`, 'gi');
    expect('cid:a+b here'.replace(re, 'X')).toBe('X here');
    expect('cid:aab here'.replace(re, 'X')).toBe('cid:aab here'); // '+' is literal, not a quantifier
  });
});

describe('isSafeExternalUrl', () => {
  it('allows http, https and mailto', () => {
    expect(isSafeExternalUrl('http://example.com')).toBe(true);
    expect(isSafeExternalUrl('https://example.com/x')).toBe(true);
    expect(isSafeExternalUrl('mailto:a@b.com')).toBe(true);
  });

  it('rejects file, smb and OS protocol handlers', () => {
    expect(isSafeExternalUrl('file:///etc/passwd')).toBe(false);
    expect(isSafeExternalUrl('smb://attacker/share')).toBe(false);
    expect(isSafeExternalUrl('ms-word:ofe|u|http://x')).toBe(false);
  });

  it('rejects malformed input', () => {
    expect(isSafeExternalUrl('not a url')).toBe(false);
    expect(isSafeExternalUrl('')).toBe(false);
  });
});

describe('sanitizeAttachmentFilename', () => {
  it('strips POSIX and Windows path components', () => {
    expect(sanitizeAttachmentFilename('../../catalog.db')).toBe('catalog.db');
    expect(sanitizeAttachmentFilename('..\\..\\credentials.json')).toBe('credentials.json');
    expect(sanitizeAttachmentFilename('/etc/passwd')).toBe('passwd');
  });

  it('keeps a plain filename', () => {
    expect(sanitizeAttachmentFilename('report.pdf')).toBe('report.pdf');
  });

  it('falls back for empty or dot-only names', () => {
    expect(sanitizeAttachmentFilename('')).toBe('attachment');
    expect(sanitizeAttachmentFilename('..')).toBe('attachment');
    expect(sanitizeAttachmentFilename('/')).toBe('attachment');
  });
});

describe('areScryptParamsValid', () => {
  it('accepts sane parameters', () => {
    expect(areScryptParamsValid(2 ** 17, 8, 1)).toBe(true);
  });

  it('rejects oversized or malformed work factors', () => {
    expect(areScryptParamsValid(2 ** 31, 8, 1)).toBe(false); // N too large
    expect(areScryptParamsValid(100000, 8, 1)).toBe(false);   // N not a power of two
    expect(areScryptParamsValid(2 ** 17, 0, 1)).toBe(false);  // r too small
    expect(areScryptParamsValid(2 ** 17, 8, 999)).toBe(false); // p too large
  });
});

describe('hardenWindow', () => {
  it('denies popups and blocks external navigation', () => {
    const handlers: Record<string, (...args: any[]) => void> = {};
    const win = {
      webContents: {
        setWindowOpenHandler: vi.fn(),
        getURL: () => 'file:///app/index.html',
        on: (event: string, fn: (...args: any[]) => void) => { handlers[event] = fn; },
      },
    } as any;

    hardenWindow(win);

    // Popups denied.
    const openResult = win.webContents.setWindowOpenHandler.mock.calls[0][0]();
    expect(openResult).toEqual({ action: 'deny' });

    // Navigation to a foreign URL is prevented; same-document navigation is allowed.
    const preventExternal = vi.fn();
    handlers['will-navigate']({ preventDefault: preventExternal }, 'https://evil.example');
    expect(preventExternal).toHaveBeenCalled();

    const preventSame = vi.fn();
    handlers['will-navigate']({ preventDefault: preventSame }, 'file:///app/index.html');
    expect(preventSame).not.toHaveBeenCalled();
  });
});
