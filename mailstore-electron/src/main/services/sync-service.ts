import crypto from 'crypto';
import type { ImapClient, DiscoveredFolder } from '../imap/client';
import { parseMessage } from '../imap/parser';
import { extractAttachmentText } from '../storage/attachment-text';
import type { Database } from '../storage/database';
import type { BlobStore } from '../storage/blob-store';
import type { FtsIndex } from '../storage/fts-index';
import type { SyncStats } from '@shared/types';

const COMMIT_EVERY = 50;

type ProgressCallback = (folderPath: string, current: number, total: number) => void;
type StatusCallback = (message: string) => void;

export class SyncService {
  private readonly db: Database;
  private readonly blobs: BlobStore;
  private readonly fts: FtsIndex;
  private readonly imap: ImapClient;
  private readonly accountId: number;
  private readonly username: string;
  private readonly password: string;
  private readonly onProgress?: ProgressCallback;
  private readonly onStatus?: StatusCallback;
  private shouldStop = false;

  constructor(
    db: Database, blobs: BlobStore, fts: FtsIndex, imap: ImapClient,
    accountId: number, username: string, password: string,
    onProgress?: ProgressCallback,
    onStatus?: StatusCallback,
  ) {
    this.db = db;
    this.blobs = blobs;
    this.fts = fts;
    this.imap = imap;
    this.accountId = accountId;
    this.username = username;
    this.password = password;
    this.onProgress = onProgress;
    this.onStatus = onStatus;
  }

  cancel(): void {
    this.shouldStop = true;
    // Also forcefully abort any in-flight IMAP operation so the awaited
    // promise (connect/login/listFolders/fetchMessage) rejects immediately
    // instead of hanging until a socket timeout fires.
    this.imap.abort();
  }

  async run(): Promise<SyncStats> {
    const stats: SyncStats = {
      messagesAdded: 0,
      placementsAdded: 0,
      foldersProcessed: 0,
      errors: [],
    };

    this.onStatus?.('Connessione al server IMAP...');
    await this.imap.login(this.username, this.password);
    try {
      this.onStatus?.('Lettura elenco cartelle...');
      const folders = await this.imap.listFolders();
      this.onStatus?.(`${folders.length} cartelle trovate`);
      for (const folder of folders) {
        if (this.shouldStop) break;
        try {
          this.onStatus?.(`Sincronizzazione cartella: ${folder.path}`);
          await this.syncFolder(folder, stats);
          stats.foldersProcessed++;
        } catch (err: unknown) {
          stats.errors.push(`Folder ${folder.path}: ${String(err)}`);
        }
      }
      this.db.updateAccountLastSync(this.accountId, Math.floor(Date.now() / 1000));
    } finally {
      await this.imap.logout();
    }

    return stats;
  }

  private async syncFolder(folder: DiscoveredFolder, stats: SyncStats): Promise<void> {
    const folderId = this.db.upsertFolder(this.accountId, folder.path, folder.delimiter);
    const state = await this.imap.examineFolder(folder.path);
    const dbFolder = this.db.getFolder(folderId);

    const prevUidvalidity = dbFolder?.uidvalidity ?? 0;
    const prevUidnext = dbFolder?.uidnext ?? 1;
    const low = prevUidvalidity === state.uidvalidity ? prevUidnext : 1;

    const uids = await this.imap.searchUidsChunked(low, null);

    let pending = 0;
    this.db.begin();
    try {
      for (let i = 0; i < uids.length; i++) {
        if (this.shouldStop) break;
        this.onProgress?.(folder.path, i + 1, uids.length);
        await this.fetchAndStore(folderId, state.uidvalidity, uids[i], stats);
        pending++;
        if (pending >= COMMIT_EVERY) {
          this.db.commit();
          this.db.begin();
          pending = 0;
        }
      }
      this.db.commit();
    } catch (err) {
      this.db.rollback();
      throw err;
    }

    // Only advance the folder's UID watermark when the folder was fully
    // processed. If the sync was cancelled mid-folder, advancing uidnext would
    // permanently skip the UIDs we never fetched on the next incremental sync.
    if (!this.shouldStop) {
      this.db.updateFolderUidState(folderId, state.uidvalidity, state.uidnext);
    }
  }

  private async fetchAndStore(
    folderId: number, uidvalidity: number, uid: number, stats: SyncStats,
  ): Promise<void> {
    const fetched = await this.imap.fetchMessage(uid);
    const contentHash = crypto.createHash('sha256').update(fetched.raw).digest('hex');

    if (this.db.isMessageDeleted(contentHash)) return;

    const existing = this.db.getMessageByHash(contentHash);
    let messageId: number;

    if (existing) {
      messageId = existing.id;
    } else {
      const parsed = await parseMessage(fetched.raw);
      const blobPath = this.blobs.store(contentHash, fetched.raw);

      let attachmentsText = '';
      for (const att of parsed.attachments) {
        const text = await extractAttachmentText(att.filename, att.contentType, att.content);
        if (text) attachmentsText += text + '\n';
      }

      messageId = this.db.insertMessageIfNew(
        contentHash, parsed.messageId, parsed.subject, parsed.fromAddr,
        parsed.toAddrs, parsed.ccAddrs, parsed.dateSent,
        fetched.raw.length, parsed.hasAttachments, blobPath,
      );

      this.fts.index(messageId, parsed.subject, parsed.fromAddr, parsed.bodyText, attachmentsText || null);
      stats.messagesAdded++;
    }

    this.db.insertPlacement(messageId, folderId, uid, uidvalidity, fetched.flags);
    stats.placementsAdded++;
  }
}
