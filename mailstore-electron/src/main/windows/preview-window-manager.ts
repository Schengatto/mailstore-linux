import { BrowserWindow } from 'electron';
import path from 'path';
import { hardenWindow } from '../security';

export class PreviewWindowManager {
  private windows = new Map<number, BrowserWindow>();

  constructor(private preloadPath: string) {}

  open(messageId: number): void {
    const existing = this.windows.get(messageId);
    if (existing && !existing.isDestroyed()) {
      existing.show();
      existing.focus();
      return;
    }

    const win = new BrowserWindow({
      width: 900,
      height: 700,
      title: 'Anteprima messaggio',
      webPreferences: {
        preload: this.preloadPath,
        contextIsolation: true,
        nodeIntegration: false,
      },
    });

    hardenWindow(win);
    win.on('closed', () => { this.windows.delete(messageId); });

    if (process.env.NODE_ENV === 'development') {
      void win.loadURL(`http://localhost:5173/?mode=preview&messageId=${messageId}`);
    } else {
      // This file compiles to dist/main/main/windows/, so we need three
      // levels up to reach dist/renderer/. (The main window's index.ts
      // compiles to dist/main/main/, one level shallower, which is why
      // it uses only two `..`.)
      void win.loadFile(
        path.join(__dirname, '../../../renderer/index.html'),
        { search: `mode=preview&messageId=${messageId}` },
      );
    }

    this.windows.set(messageId, win);
  }

  closeAll(): void {
    for (const win of this.windows.values()) {
      if (!win.isDestroyed()) win.close();
    }
    this.windows.clear();
  }

  count(): number {
    return this.windows.size;
  }
}
