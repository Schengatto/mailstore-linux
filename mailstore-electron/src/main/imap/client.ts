import { ImapFlow } from 'imapflow';

export interface DiscoveredFolder {
  path: string;
  delimiter: string;
  rawName: string;
}

export interface FolderState {
  uidvalidity: number;
  uidnext: number;
  exists: number;
}

export interface FetchedMessage {
  uid: number;
  raw: Buffer;
  flags: string[];
}

export class ImapClient {
  private client: ImapFlow;
  private host: string;
  private port: number;
  private useSsl: boolean;

  constructor(host: string, port: number, useSsl: boolean) {
    this.host = host;
    this.port = port;
    this.useSsl = useSsl;
    this.client = null!;
  }

  async login(username: string, password: string): Promise<void> {
    this.client = new ImapFlow({
      host: this.host,
      port: this.port,
      secure: this.useSsl,
      auth: { user: username, pass: password },
      logger: false,
      greetingTimeout: 15_000,
      socketTimeout: 30_000,
    });
    await this.client.connect();
  }

  async logout(): Promise<void> {
    try {
      await this.client.logout();
    } catch {
      // Swallow logout errors
    }
  }

  /**
   * Abort any in-flight IMAP operation immediately by destroying the socket.
   * Used to implement sync cancellation during connect/login/listFolders/fetch.
   */
  abort(): void {
    try {
      this.client?.close();
    } catch {
      // ignore
    }
  }

  async listFolders(): Promise<DiscoveredFolder[]> {
    const tree = await this.client.listTree();
    const folders: DiscoveredFolder[] = [];
    collectFolders(tree, folders);
    return folders;
  }

  async examineFolder(folderPath: string): Promise<FolderState> {
    const lock = await this.client.getMailboxLock(folderPath, { readOnly: true });
    try {
      const mailbox = this.client.mailbox;
      if (!mailbox) throw new Error(`Failed to examine folder: ${folderPath}`);
      return {
        uidvalidity: Number(mailbox.uidValidity),
        uidnext: mailbox.uidNext,
        exists: mailbox.exists,
      };
    } finally {
      lock.release();
    }
  }

  async searchUidsChunked(low: number, high: number | null, chunkSize: number = 5000): Promise<number[]> {
    const allUids = new Set<number>();
    let currentLow = low;

    while (true) {
      const currentHigh = high !== null ? Math.min(currentLow + chunkSize - 1, high) : currentLow + chunkSize - 1;
      const range = high === null && currentLow + chunkSize - 1 >= currentLow + chunkSize - 1
        ? `${currentLow}:*`
        : `${currentLow}:${currentHigh}`;

      const uids = await this.client.search({ uid: range }, { uid: true });
      if (uids) {
        for (const uid of uids) {
          allUids.add(uid);
        }
      }

      if (high === null) break;
      currentLow = currentHigh + 1;
      if (currentLow > high) break;
    }

    return Array.from(allUids).sort((a, b) => a - b);
  }

  async fetchMessage(uid: number): Promise<FetchedMessage> {
    const message = await this.client.fetchOne(String(uid), {
      uid: true,
      source: true,
      flags: true,
    }, { uid: true });

    if (!message || !('source' in message) || !message.source) {
      throw new Error(`No body returned for UID ${uid}`);
    }

    return {
      uid,
      raw: message.source,
      flags: Array.from(('flags' in message && message.flags) ? message.flags : []),
    };
  }
}

function collectFolders(node: any, result: DiscoveredFolder[]): void {
  if (node.path) {
    result.push({
      path: node.path,
      delimiter: node.delimiter ?? '/',
      rawName: node.name ?? node.path,
    });
  }
  for (const child of node.folders ?? []) {
    collectFolders(child, result);
  }
}
