import { app, ipcMain, shell, dialog } from 'electron';
import path from 'path';
import fs from 'fs';
import type { Archive, ArchiveService } from './services/archive-service';
import type { CredentialService } from './services/credential-service';
import { FtsIndex } from './storage/fts-index';
import { ImapClient } from './imap/client';
import { SyncService } from './services/sync-service';
import { parseMessage } from './imap/parser';
import { PROVIDERS, getProvider } from './imap/providers';
import type { BrowserWindow } from 'electron';
import type { PreviewWindowManager } from './windows/preview-window-manager';

let activeSyncService: SyncService | null = null;

export function registerIpcHandlers(
  archive: Archive,
  credentials: CredentialService,
  archiveService: ArchiveService,
  mainWindow: BrowserWindow,
  previewWindows: PreviewWindowManager,
): void {
  const { db, blobs } = archive;
  const fts = new FtsIndex(db.conn);
  db.fts = fts;

  // ─── Providers ───
  ipcMain.handle('providers:list', () => PROVIDERS);
  ipcMain.handle('providers:get', (_e, providerId: string) => {
    try { return getProvider(providerId); } catch { return null; }
  });

  // ─── Accounts ───
  ipcMain.handle('accounts:list', () => db.listAccounts());
  ipcMain.handle('accounts:get', (_e, accountId: number) => db.getAccount(accountId));
  ipcMain.handle('accounts:create', (_e, data: {
    providerId: string; displayName: string; host: string;
    port: number; useSsl: boolean; username: string; password: string;
  }) => {
    const provider = getProvider(data.providerId);
    const id = db.insertAccount(
      data.providerId, data.displayName, provider.id,
      data.host, data.port, data.useSsl, data.username,
    );
    credentials.setPassword(id, data.username, data.password);
    return id;
  });
  ipcMain.handle('accounts:update', (_e, accountId: number, data: {
    displayName: string; host: string; port: number; useSsl: boolean; username: string;
  }) => {
    db.updateAccount(accountId, data.displayName, data.host, data.port, data.useSsl, data.username);
  });
  ipcMain.handle('accounts:delete', (_e, accountId: number) => {
    db.deleteAccount(accountId);
    credentials.removePassword(accountId);
  });

  // ─── Folders ───
  ipcMain.handle('folders:list', (_e, accountId: number) => db.listFolders(accountId));
  ipcMain.handle('folders:count-messages', (_e, folderId: number, recursive: boolean) =>
    db.countMessagesInFolder(folderId, recursive),
  );
  ipcMain.handle('folders:rename', (_e, folderId: number, newPath: string) => {
    db.renameFolder(folderId, newPath);
  });
  ipcMain.handle('folders:delete', (_e, folderId: number) => {
    const deleted = db.deleteFolder(folderId);
    for (const { blobPath } of deleted) { blobs.delete(blobPath); }
    return deleted.length;
  });

  // ─── Messages ───
  ipcMain.handle('messages:list-by-folder', (_e, folderId: number) => db.listPlacementsForFolder(folderId));
  ipcMain.handle('messages:get', (_e, messageId: number) => db.getMessage(messageId));
  ipcMain.handle('messages:get-content', async (_e, messageId: number) => {
    const msg = db.getMessage(messageId);
    if (!msg) return null;
    const raw = blobs.read(msg.blob_path);
    const parsed = await parseMessage(raw);
    let bodyHtml = parsed.bodyHtml;
    if (bodyHtml) {
      for (const [cid, { contentType, data }] of parsed.cidMap) {
        const dataUri = `data:${contentType};base64,${data.toString('base64')}`;
        bodyHtml = bodyHtml.replace(new RegExp(`cid:${cid}`, 'gi'), dataUri);
      }
    }
    return {
      bodyText: parsed.bodyText,
      bodyHtml,
      attachments: parsed.attachments.map((a) => ({ filename: a.filename, contentType: a.contentType })),
    };
  });
  ipcMain.handle('messages:get-attachment', async (_e, messageId: number, filename: string) => {
    const msg = db.getMessage(messageId);
    if (!msg) return null;
    const raw = blobs.read(msg.blob_path);
    const parsed = await parseMessage(raw);
    const att = parsed.attachments.find((a) => a.filename === filename);
    if (!att) return null;
    return { data: Array.from(att.content), contentType: att.contentType };
  });
  ipcMain.handle('messages:delete', (_e, contentHash: string) => {
    const msg = db.getMessageByHash(contentHash);
    if (msg) { db.deleteMessage(contentHash); blobs.delete(msg.blob_path); }
  });
  ipcMain.handle('messages:delete-folder', (_e, folderId: number) => {
    const deleted = db.deleteMessagesInFolder(folderId, true);
    for (const { blobPath } of deleted) { blobs.delete(blobPath); }
    return deleted.length;
  });

  // ─── Search ───
  ipcMain.handle('search:query', (_e, query: string, limit?: number) => {
    const ids = fts.search(query, limit);
    return ids.map((id) => db.getMessage(id)).filter(Boolean);
  });

  // ─── Sync ───
  ipcMain.handle('sync:start', async (_e, accountId: number) => {
    const account = db.getAccount(accountId);
    if (!account) throw new Error(`Account not found: ${accountId}`);
    const provider = getProvider(account.provider_id);
    const host = provider.imapHost ?? account.host;
    const password = credentials.getPassword(accountId);
    const imap = new ImapClient(host, account.port, !!account.use_ssl);
    activeSyncService = new SyncService(
      db, blobs, fts, imap, accountId, account.username, password,
      (folderPath, current, total) => {
        mainWindow.webContents.send('sync:progress', { folderPath, current, total });
      },
      (message) => {
        mainWindow.webContents.send('sync:status', message);
      },
    );
    try {
      const stats = await activeSyncService.run();
      return stats;
    } finally {
      activeSyncService = null;
    }
  });
  ipcMain.handle('sync:cancel', () => { activeSyncService?.cancel(); });

  // ─── Credentials ───
  ipcMain.handle('credentials:is-encrypted', () => credentials.isEncrypted());
  ipcMain.handle('credentials:unlock', (_e, password: string) => credentials.unlock(password));
  ipcMain.handle('credentials:set-master', (_e, password: string) => credentials.setMasterPassword(password));
  ipcMain.handle('credentials:change-master', (_e, oldPw: string, newPw: string) => credentials.changeMasterPassword(oldPw, newPw));
  ipcMain.handle('credentials:remove-master', (_e, password: string) => credentials.removeMasterPassword(password));

  // ─── Archive Maintenance ───
  ipcMain.handle('archive:stats', () => {
    const accounts = db.listAccounts();
    const totalMessages = (db.conn.prepare('SELECT COUNT(*) as cnt FROM messages').get() as { cnt: number }).cnt;
    const totalPlacements = (db.conn.prepare('SELECT COUNT(*) as cnt FROM message_placements').get() as { cnt: number }).cnt;
    const totalFolders = (db.conn.prepare('SELECT COUNT(*) as cnt FROM folders').get() as { cnt: number }).cnt;
    const dbSize = fs.statSync(path.join(archive.root, 'catalog.db')).size;
    let blobsSize = 0;
    const blobsDir = path.join(archive.root, 'blobs');
    if (fs.existsSync(blobsDir)) {
      const walk = (dir: string) => {
        for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
          if (entry.isDirectory()) walk(path.join(dir, entry.name));
          else blobsSize += fs.statSync(path.join(dir, entry.name)).size;
        }
      };
      walk(blobsDir);
    }
    return { totalMessages, totalPlacements, totalFolders, totalAccounts: accounts.length, dbSizeBytes: dbSize, blobsSizeBytes: blobsSize };
  });
  ipcMain.handle('archive:integrity-check', () => {
    const result = db.conn.pragma('integrity_check') as Array<{ integrity_check: string }>;
    return result.map((r) => r.integrity_check);
  });
  ipcMain.handle('archive:vacuum', () => { db.conn.exec('VACUUM'); });
  ipcMain.handle('archive:rebuild-fts', () => {
    db.conn.exec("INSERT INTO messages_fts(messages_fts) VALUES('delete-all')");
    db.conn.exec('DELETE FROM messages_fts_shadow');
    const messages = db.conn.prepare('SELECT id, subject, from_addr FROM messages').all() as Array<{ id: number; subject: string; from_addr: string }>;
    for (const msg of messages) { fts.index(msg.id, msg.subject, msg.from_addr, '', null); }
  });

  // ─── Settings ───
  ipcMain.handle('settings:get', (_e, key: string) => db.getSetting(key));
  ipcMain.handle('settings:set', (_e, key: string, value: string) => db.setSetting(key, value));

  // ─── App lifecycle ───
  ipcMain.handle('app:quit', () => {
    app.quit();
  });

  ipcMain.handle('app:open-external', (_e, url: string) => shell.openExternal(url));
  ipcMain.handle('app:read-guide', () => {
    const guidePath = path.join(app.getAppPath(), 'resources', 'GUIDA.md');
    try {
      return fs.readFileSync(guidePath, 'utf-8');
    } catch {
      return null;
    }
  });
  ipcMain.handle('app:open-attachment', async (_e, messageId: number, filename: string) => {
    const msg = db.getMessage(messageId);
    if (!msg) return;
    const raw = blobs.read(msg.blob_path);
    const parsed = await parseMessage(raw);
    const att = parsed.attachments.find((a) => a.filename === filename);
    if (!att) return;
    const tmpPath = path.join(archive.root, '.tmp', filename);
    fs.mkdirSync(path.dirname(tmpPath), { recursive: true });
    fs.writeFileSync(tmpPath, att.content);
    shell.openPath(tmpPath);
  });
  ipcMain.handle('app:save-attachment', async (_e, messageId: number, filename: string) => {
    const msg = db.getMessage(messageId);
    if (!msg) return { ok: false };
    const raw = blobs.read(msg.blob_path);
    const parsed = await parseMessage(raw);
    const att = parsed.attachments.find((a) => a.filename === filename);
    if (!att) return { ok: false };
    const result = await dialog.showSaveDialog(mainWindow, {
      title: 'Salva allegato',
      defaultPath: filename,
    });
    if (result.canceled || !result.filePath) return { ok: false };
    fs.writeFileSync(result.filePath, att.content);
    return { ok: true, path: result.filePath };
  });

  // ─── Preview Windows ───
  ipcMain.handle('preview:open-window', (_e, messageId: number) => {
    previewWindows.open(messageId);
  });
  ipcMain.handle('preview:close-all-windows', () => {
    previewWindows.closeAll();
  });

  void archiveService;
}
