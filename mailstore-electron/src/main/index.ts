import { app, BrowserWindow, Menu } from 'electron';
import path from 'path';
import { resolveDataDir } from './paths';
import { ArchiveService } from './services/archive-service';
import { CredentialService } from './services/credential-service';
import { registerIpcHandlers } from './ipc';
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
