export type AuthType = 'password' | 'app_password';
export interface Provider {
    id: string;
    displayName: string;
    imapHost: string | null;
    imapPort: number;
    useSsl: boolean;
    authType: AuthType;
    setupNotesPath: string;
    requiresAppPassword: boolean;
    brandColor: string | null;
}
export interface Account {
    id: number;
    providerId: string;
    displayName: string;
    kind: string;
    host: string;
    port: number;
    useSsl: boolean;
    username: string;
    lastSyncAt: number | null;
}
export interface Folder {
    id: number;
    accountId: number;
    path: string;
    delimiter: string;
    uidvalidity: number;
    uidnext: number;
}
export interface Message {
    id: number;
    contentHash: string;
    messageId: string | null;
    subject: string | null;
    fromAddr: string | null;
    toAddrs: string[];
    ccAddrs: string[];
    dateSent: number | null;
    sizeBytes: number;
    hasAttachments: boolean;
    blobPath: string;
}
export interface Placement {
    id: number;
    messageId: number;
    folderId: number;
    imapUid: number;
    imapUidvalidity: number;
    flags: string[];
    fetchedAt: number;
    contentHash: string;
    subject: string | null;
    fromAddr: string | null;
    dateSent: number | null;
    sizeBytes: number;
    hasAttachments: boolean;
    blobPath: string;
}
export interface ParsedAttachment {
    filename: string;
    contentType: string;
    content: Buffer;
}
export interface ParsedMessage {
    subject: string | null;
    fromAddr: string | null;
    toAddrs: string[];
    ccAddrs: string[];
    dateSent: number | null;
    messageId: string | null;
    bodyText: string;
    bodyHtml: string | null;
    hasAttachments: boolean;
    attachments: ParsedAttachment[];
    cidMap: Map<string, {
        contentType: string;
        data: Buffer;
    }>;
}
export interface SyncStats {
    messagesAdded: number;
    placementsAdded: number;
    foldersProcessed: number;
    errors: string[];
}
export interface SyncProgress {
    folderPath: string;
    current: number;
    total: number;
}
export interface ArchiveStats {
    totalMessages: number;
    totalPlacements: number;
    totalFolders: number;
    totalAccounts: number;
    dbSizeBytes: number;
    blobsSizeBytes: number;
}
export interface IpcChannels {
    'accounts:list': {
        args: [];
        result: Account[];
    };
    'accounts:get': {
        args: [accountId: number];
        result: Account | null;
    };
    'accounts:create': {
        args: [
            data: {
                providerId: string;
                displayName: string;
                host: string;
                port: number;
                useSsl: boolean;
                username: string;
                password: string;
            }
        ];
        result: number;
    };
    'accounts:update': {
        args: [
            accountId: number,
            data: {
                displayName: string;
                host: string;
                port: number;
                useSsl: boolean;
                username: string;
            }
        ];
        result: void;
    };
    'accounts:delete': {
        args: [accountId: number];
        result: void;
    };
    'folders:list': {
        args: [accountId: number];
        result: Folder[];
    };
    'folders:count-messages': {
        args: [folderId: number, recursive: boolean];
        result: number;
    };
    'messages:list-by-folder': {
        args: [folderId: number];
        result: Placement[];
    };
    'messages:get': {
        args: [messageId: number];
        result: Message | null;
    };
    'messages:get-content': {
        args: [messageId: number];
        result: {
            bodyText: string;
            bodyHtml: string | null;
            attachments: {
                filename: string;
                contentType: string;
            }[];
        };
    };
    'messages:get-attachment': {
        args: [messageId: number, filename: string];
        result: {
            data: number[];
            contentType: string;
        };
    };
    'messages:delete': {
        args: [contentHash: string];
        result: void;
    };
    'messages:delete-folder': {
        args: [folderId: number];
        result: number;
    };
    'search:query': {
        args: [query: string, limit?: number];
        result: Message[];
    };
    'sync:start': {
        args: [accountId: number];
        result: SyncStats;
    };
    'sync:cancel': {
        args: [];
        result: void;
    };
    'credentials:is-encrypted': {
        args: [];
        result: boolean;
    };
    'credentials:unlock': {
        args: [password: string];
        result: boolean;
    };
    'credentials:set-master': {
        args: [password: string];
        result: void;
    };
    'credentials:change-master': {
        args: [oldPassword: string, newPassword: string];
        result: void;
    };
    'credentials:remove-master': {
        args: [password: string];
        result: void;
    };
    'archive:stats': {
        args: [];
        result: ArchiveStats;
    };
    'archive:integrity-check': {
        args: [];
        result: string[];
    };
    'archive:vacuum': {
        args: [];
        result: void;
    };
    'archive:rebuild-fts': {
        args: [];
        result: void;
    };
    'settings:get': {
        args: [key: string];
        result: string | null;
    };
    'settings:set': {
        args: [key: string, value: string];
        result: void;
    };
    'providers:list': {
        args: [];
        result: Provider[];
    };
    'providers:get': {
        args: [providerId: string];
        result: Provider | null;
    };
    'app:open-external': {
        args: [url: string];
        result: void;
    };
    'app:open-attachment': {
        args: [messageId: number, filename: string];
        result: void;
    };
}
//# sourceMappingURL=types.d.ts.map