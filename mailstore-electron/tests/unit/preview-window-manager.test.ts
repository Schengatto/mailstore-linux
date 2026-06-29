import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

const { created, FakeBrowserWindow } = vi.hoisted(() => {
  const created: any[] = [];
  class FakeBrowserWindow {
    public isDestroyedFlag = false;
    public shownTimes = 0;
    public focusedTimes = 0;
    public closedTimes = 0;
    public listeners: Record<string, Array<() => void>> = {};
    public webContents = { on: vi.fn(), setWindowOpenHandler: vi.fn(), getURL: vi.fn(() => '') };
    constructor(public opts: any) { created.push(this); }
    loadURL = vi.fn(async () => {});
    loadFile = vi.fn(async () => {});
    show() { this.shownTimes++; }
    focus() { this.focusedTimes++; }
    isDestroyed() { return this.isDestroyedFlag; }
    close() {
      this.closedTimes++;
      this.isDestroyedFlag = true;
      (this.listeners['closed'] ?? []).forEach((fn) => fn());
    }
    on(event: string, fn: () => void) { (this.listeners[event] ??= []).push(fn); }
  }
  return { created, FakeBrowserWindow };
});

vi.mock('electron', () => ({
  BrowserWindow: FakeBrowserWindow,
  app: { getAppPath: () => '/app' },
}));

import { PreviewWindowManager } from '../../src/main/windows/preview-window-manager';

describe('PreviewWindowManager', () => {
  const originalNodeEnv = process.env.NODE_ENV;

  beforeEach(() => {
    created.length = 0;
    process.env.NODE_ENV = 'test';
  });

  afterEach(() => {
    process.env.NODE_ENV = originalNodeEnv;
  });

  it('open() creates a new window for a new messageId', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    expect(created).toHaveLength(1);
    expect(created[0].loadFile).toHaveBeenCalled();
  });

  it('open() hardens the window against popups and navigation', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    expect(created[0].webContents.setWindowOpenHandler).toHaveBeenCalled();
    expect(created[0].webContents.on).toHaveBeenCalledWith('will-navigate', expect.any(Function));
  });

  it('open() focuses existing window when called twice with same messageId', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    mgr.open(42);
    expect(created).toHaveLength(1);
    expect(created[0].focusedTimes).toBe(1);
    expect(created[0].shownTimes).toBe(1);
  });

  it('open() creates separate windows for different messageIds', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(1);
    mgr.open(2);
    expect(created).toHaveLength(2);
  });

  it('closeAll() closes every window and empties the map', () => {
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(1);
    mgr.open(2);
    mgr.closeAll();
    expect(created[0].closedTimes).toBe(1);
    expect(created[1].closedTimes).toBe(1);
    expect(mgr.count()).toBe(0);
  });

  it('uses dev URL when NODE_ENV is development', () => {
    process.env.NODE_ENV = 'development';
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    expect(created[0].loadURL).toHaveBeenCalledWith(
      expect.stringContaining('http://localhost:5173/?mode=preview&messageId=42'),
    );
    expect(created[0].loadFile).not.toHaveBeenCalled();
  });

  it('uses loadFile when NODE_ENV is not development', () => {
    process.env.NODE_ENV = 'production';
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    expect(created[0].loadFile).toHaveBeenCalledTimes(1);
    const [filePath, opts] = created[0].loadFile.mock.calls[0];
    // Normalize separators so the assertion holds on both Windows and POSIX.
    expect(filePath.replace(/\\/g, '/')).toContain('renderer/index.html');
    expect(opts).toEqual(expect.objectContaining({ search: 'mode=preview&messageId=42' }));
    expect(created[0].loadURL).not.toHaveBeenCalled();
  });

  it('loadFile path climbs three levels up to reach the renderer folder', () => {
    // Regression: preview-window-manager.js compiles to
    // dist/main/main/windows/, so the relative path to the renderer
    // index needs three `..` segments to reach dist/. The main window's
    // index.ts compiles one level shallower (dist/main/main/) and
    // correctly uses two. Using two here resolves to
    // dist/main/renderer/index.html (nonexistent) → blank pop-out.
    process.env.NODE_ENV = 'production';
    const mgr = new PreviewWindowManager('/preload.js');
    mgr.open(42);
    const [filePath] = created[0].loadFile.mock.calls[0];
    const path = require('path') as typeof import('path');
    const moduleDir = path.resolve(__dirname, '..', '..', 'src', 'main', 'windows');
    const expected = path.join(moduleDir, '..', '..', '..', 'renderer', 'index.html');
    expect(filePath).toBe(expected);
  });
});
