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
import { escapeRegExp, isSafeExternalUrl, sanitizeAttachmentFilename } from './security';
import type { BrowserWindow } from 'electron';
import type { PreviewWindowManager } from './windows/preview-window-manager';

let activeSyncService: SyncService | null = null;

function sendError(win: BrowserWindow, channel: string, err: unknown): void {
  if (win.isDestroyed()) return;
  win.webContents.send('error:show', {
    channel,
    message: err instanceof Error ? err.message : String(err),
    // Stack traces leak internal file paths; only forward them in development.
    stack: process.env.NODE_ENV === 'development' && err instanceof Error ? err.stack : undefined,
    timestamp: Date.now(),
  });
}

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

  const _origHandle = ipcMain.handle.bind(ipcMain);
  const handle: typeof ipcMain.handle = (channel, listener) => {
    _origHandle(channel, async (event, ...args) => {
      try {
        return await listener(event, ...args);
      } catch (err) {
        sendError(mainWindow, channel, err);
        throw err;
      }
    });
  };

  // ─── Providers ───
  handle('providers:list', () => PROVIDERS);
  handle('providers:get', (_e, providerId: string) => {
    try { return getProvider(providerId); } catch { return null; }
  });

  // ─── Accounts ───
  handle('accounts:list', () => db.listAccounts());
  handle('accounts:get', (_e, accountId: number) => db.getAccount(accountId));
  handle('accounts:create', (_e, data: {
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
  handle('accounts:update', (_e, accountId: number, data: {
    displayName: string; host: string; port: number; useSsl: boolean; username: string;
  }) => {
    db.updateAccount(accountId, data.displayName, data.host, data.port, data.useSsl, data.username);
  });
  handle('accounts:delete', (_e, accountId: number) => {
    db.deleteAccount(accountId);
    credentials.removePassword(accountId);
  });

  // ─── Folders ───
  handle('folders:list', (_e, accountId: number) => db.listFolders(accountId));
  handle('folders:count-messages', (_e, folderId: number, recursive: boolean) =>
    db.countMessagesInFolder(folderId, recursive),
  );
  handle('folders:rename', (_e, folderId: number, newPath: string) => {
    db.renameFolder(folderId, newPath);
  });
  handle('folders:delete', (_e, folderId: number) => {
    const deleted = db.deleteFolder(folderId);
    for (const { blobPath } of deleted) { blobs.delete(blobPath); }
    return deleted.length;
  });

  // ─── Messages ───
  handle('messages:list-by-folder', (_e, folderId: number) => db.listPlacementsForFolder(folderId));
  handle('messages:get', (_e, messageId: number) => db.getMessage(messageId));
  handle('messages:get-content', async (_e, messageId: number) => {
    const msg = db.getMessage(messageId);
    if (!msg) return null;
    const raw = blobs.read(msg.blob_path);
    const parsed = await parseMessage(raw);
    let bodyHtml = parsed.bodyHtml;
    if (bodyHtml) {
      for (const [cid, { contentType, data }] of parsed.cidMap) {
        const dataUri = `data:${contentType};base64,${data.toString('base64')}`;
        bodyHtml = bodyHtml.replace(new RegExp(`cid:${escapeRegExp(cid)}`, 'gi'), dataUri);
      }
    }
    return {
      bodyText: parsed.bodyText,
      bodyHtml,
      attachments: parsed.attachments.map((a) => ({ filename: a.filename, contentType: a.contentType })),
    };
  });
  handle('messages:get-attachment', async (_e, messageId: number, filename: string) => {
    const msg = db.getMessage(messageId);
    if (!msg) return null;
    const raw = blobs.read(msg.blob_path);
    const parsed = await parseMessage(raw);
    const att = parsed.attachments.find((a) => a.filename === filename);
    if (!att) return null;
    return { data: Array.from(att.content), contentType: att.contentType };
  });
  handle('messages:delete', (_e, contentHash: string) => {
    const msg = db.getMessageByHash(contentHash);
    if (msg) { db.deleteMessage(contentHash); blobs.delete(msg.blob_path); }
  });
  handle('messages:delete-folder', (_e, folderId: number) => {
    const deleted = db.deleteMessagesInFolder(folderId, true);
    for (const { blobPath } of deleted) { blobs.delete(blobPath); }
    return deleted.length;
  });

  // ─── Search ───
  handle('search:query', (_e, query: string, limit?: number) => {
    const ids = fts.search(query, limit);
    return ids.map((id) => db.getMessage(id)).filter(Boolean);
  });

  // ─── Sync ───
  handle('sync:start', async (_e, accountId: number) => {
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
  handle('sync:cancel', () => { activeSyncService?.cancel(); });

  // ─── Credentials ───
  handle('credentials:is-encrypted', () => credentials.isEncrypted());
  handle('credentials:unlock', (_e, password: string) => credentials.unlock(password));
  handle('credentials:set-master', (_e, password: string) => credentials.setMasterPassword(password));
  handle('credentials:change-master', (_e, oldPw: string, newPw: string) => credentials.changeMasterPassword(oldPw, newPw));
  handle('credentials:remove-master', (_e, password: string) => credentials.removeMasterPassword(password));

  // ─── Archive Maintenance ───
  handle('archive:stats', () => {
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
  handle('archive:integrity-check', () => {
    const result = db.conn.pragma('integrity_check') as Array<{ integrity_check: string }>;
    return result.map((r) => r.integrity_check);
  });
  handle('archive:vacuum', () => { db.conn.exec('VACUUM'); });
  handle('archive:rebuild-fts', () => {
    db.conn.exec("INSERT INTO messages_fts(messages_fts) VALUES('delete-all')");
    db.conn.exec('DELETE FROM messages_fts_shadow');
    const messages = db.conn.prepare('SELECT id, subject, from_addr FROM messages').all() as Array<{ id: number; subject: string; from_addr: string }>;
    for (const msg of messages) { fts.index(msg.id, msg.subject, msg.from_addr, '', null); }
  });

  // ─── Settings ───
  handle('settings:get', (_e, key: string) => db.getSetting(key));
  handle('settings:set', (_e, key: string, value: string) => db.setSetting(key, value));

  // ─── App lifecycle ───
  handle('app:quit', () => {
    app.quit();
  });

  handle('app:open-external', (_e, url: string) => {
    if (!isSafeExternalUrl(url)) return;
    return shell.openExternal(url);
  });
  handle('app:read-guide', () => {
    const guidePath = path.join(app.getAppPath(), 'resources', 'GUIDA.md');
    try {
      return fs.readFileSync(guidePath, 'utf-8');
    } catch {
      return null;
    }
  });
  handle('app:open-attachment', async (_e, messageId: number, filename: string) => {
    const msg = db.getMessage(messageId);
    if (!msg) return;
    const raw = blobs.read(msg.blob_path);
    const parsed = await parseMessage(raw);
    const att = parsed.attachments.find((a) => a.filename === filename);
    if (!att) return;
    const tmpPath = path.join(archive.root, '.tmp', sanitizeAttachmentFilename(filename));
    fs.mkdirSync(path.dirname(tmpPath), { recursive: true });
    fs.writeFileSync(tmpPath, att.content);
    shell.openPath(tmpPath);
  });
  handle('app:save-attachment', async (_e, messageId: number, filename: string) => {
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
  handle('preview:open-window', (_e, messageId: number) => {
    previewWindows.open(messageId);
  });
  handle('preview:close-all-windows', () => {
    previewWindows.closeAll();
  });

  void archiveService;
}
