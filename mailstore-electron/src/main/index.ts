import { app, BrowserWindow, Menu } from 'electron';
import path from 'path';
import { resolveDataDir } from './paths';
import { ArchiveService } from './services/archive-service';
import { CredentialService } from './services/credential-service';
import { registerIpcHandlers } from './ipc';
import { hardenWindow } from './security';
import { PreviewWindowManager } from './windows/preview-window-manager';

let mainWindow: BrowserWindow | null = null;
let previewWindows: PreviewWindowManager | null = null;

function createWindow(): void {
  const dataDir = resolveDataDir();
  const archiveService = new ArchiveService(dataDir);
  const credentials = new CredentialService(dataDir);

  const archive = archiveService.openOrCreate('default');

  const preloadPath = path.join(__dirname, '../preload/index.js');
  previewWindows = new PreviewWindowManager(preloadPath);

  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      preload: preloadPath,
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  Menu.setApplicationMenu(null);
  hardenWindow(mainWindow);

  registerIpcHandlers(archive, credentials, archiveService, mainWindow, previewWindows);

  if (process.env.NODE_ENV === 'development') {
    void mainWindow.loadURL('http://localhost:5173');
  } else {
    void mainWindow.loadFile(path.join(__dirname, '../../renderer/index.html'));
  }

  mainWindow.on('closed', () => {
    previewWindows?.closeAll();
    archive.close();
    mainWindow = null;
  });
}

function forwardErrorToRenderer(source: string, err: unknown): void {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  mainWindow.webContents.send('error:show', {
    channel: source,
    message: err instanceof Error ? err.message : String(err),
    // Stack traces leak internal file paths; only forward them in development.
    stack: process.env.NODE_ENV === 'development' && err instanceof Error ? err.stack : undefined,
    timestamp: Date.now(),
  });
}

process.on('uncaughtException', (err) => {
  console.error('Uncaught exception:', err);
  forwardErrorToRenderer('uncaughtException', err);
});

process.on('unhandledRejection', (reason) => {
  console.error('Unhandled rejection:', reason);
  forwardErrorToRenderer('unhandledRejection', reason);
});

app.whenReady().then(createWindow).catch((err) => {
  console.error('Failed to create window:', err);
  app.exit(1);
});

app.on('before-quit', () => {
  previewWindows?.closeAll();
});

app.on('window-all-closed', () => {
  app.quit();
});
