import type { DiscoveredFolder, FolderState, FetchedMessage } from '../../src/main/imap/client';

export class FakeImapClient {
  private folders: Map<string, { state: FolderState; messages: Map<number, Buffer> }> = new Map();
  private _currentFolder: string | null = null;
  loggedIn = false;

  addFolder(folderPath: string, uidvalidity: number, messages: Array<{ uid: number; raw: Buffer }>): void {
    const msgMap = new Map<number, Buffer>();
    for (const m of messages) {
      msgMap.set(m.uid, m.raw);
    }
    this.folders.set(folderPath, {
      state: { uidvalidity, uidnext: Math.max(0, ...messages.map((m) => m.uid)) + 1, exists: messages.length },
      messages: msgMap,
    });
  }

  async login(_username: string, _password: string): Promise<void> {
    this.loggedIn = true;
  }

  async logout(): Promise<void> {
    this.loggedIn = false;
  }

  abort(): void {
    this.loggedIn = false;
  }

  async listFolders(): Promise<DiscoveredFolder[]> {
    return Array.from(this.folders.keys()).map((p) => ({
      path: p, delimiter: '/', rawName: p,
    }));
  }

  async examineFolder(folderPath: string): Promise<FolderState> {
    const folder = this.folders.get(folderPath);
    if (!folder) throw new Error(`Folder not found: ${folderPath}`);
    this._currentFolder = folderPath;
    return folder.state;
  }

  async searchUidsChunked(low: number, _high: number | null): Promise<number[]> {
    if (!this._currentFolder) return [];
    const folder = this.folders.get(this._currentFolder);
    if (!folder) return [];
    const uids: number[] = [];
    for (const uid of folder.messages.keys()) {
      if (uid >= low) uids.push(uid);
    }
    return uids.sort((a, b) => a - b);
  }

  async fetchMessage(uid: number): Promise<FetchedMessage> {
    for (const folder of this.folders.values()) {
      const raw = folder.messages.get(uid);
      if (raw) return { uid, raw, flags: [] };
    }
    throw new Error(`Message not found: UID ${uid}`);
  }
}
