import type { BrowserWindow } from 'electron';

/** Escape a string so it can be embedded literally in a RegExp. */
export function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/**
 * Whether a URL is safe to hand to shell.openExternal. Email bodies are
 * untrusted, so we only allow web and mail links and reject file://, smb://,
 * and OS protocol handlers (ms-word:, etc.).
 */
export function isSafeExternalUrl(url: string): boolean {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return false;
  }
  return parsed.protocol === 'http:' || parsed.protocol === 'https:' || parsed.protocol === 'mailto:';
}

/**
 * Reduce an attachment filename (attacker-controlled) to a bare basename,
 * stripping any directory components so it cannot escape its target folder
 * via path traversal (e.g. "../../catalog.db").
 */
export function sanitizeAttachmentFilename(filename: string): string {
  const base = (filename.split(/[\\/]/).pop() ?? '').trim();
  if (!base || base === '.' || base === '..') return 'attachment';
  return base;
}

/**
 * Validate scrypt work factors read from an on-disk credential file. Bounds
 * prevent a tampered file from triggering excessive CPU/memory use (DoS).
 */
export function areScryptParamsValid(n: number, r: number, p: number): boolean {
  const isPow2 = (x: number) => Number.isInteger(x) && x > 1 && (x & (x - 1)) === 0;
  return isPow2(n) && n <= 2 ** 20 && r >= 1 && r <= 32 && p >= 1 && p <= 16;
}

/**
 * Apply Electron's standard navigation hardening to a window: deny all popups
 * and block navigation away from the loaded document.
 */
export function hardenWindow(win: BrowserWindow): void {
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  win.webContents.on('will-navigate', (event, url) => {
    if (url !== win.webContents.getURL()) event.preventDefault();
  });
}
