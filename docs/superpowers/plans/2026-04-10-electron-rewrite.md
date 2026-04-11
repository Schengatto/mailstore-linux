# MailStore Linux — Electron Rewrite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rewrite MailStore Linux from Python/PyQt6 to Electron/TypeScript/React while maintaining SQLite schema compatibility with existing archives.

**Architecture:** Electron app with Node.js main process (IMAP, SQLite, crypto, sync) and Chromium renderer (React UI). IPC layer with shared TypeScript types bridges the two. Portable USB mode via data directory next to executable.

**Tech Stack:** Electron 33, React 18, TypeScript 5, better-sqlite3, imapflow, mailparser, Vite, Vitest, electron-builder

**Spec:** `docs/superpowers/specs/2026-04-10-electron-rewrite-design.md`

---

## File Structure

```
mailstore-electron/
├── src/
│   ├── main/
│   │   ├── index.ts                    # Electron entry, window creation, app lifecycle
│   │   ├── ipc.ts                      # IPC handler registration (all channels)
│   │   ├── paths.ts                    # Portable data directory resolution
│   │   ├── imap/
│   │   │   ├── client.ts              # ImapClient wrapper around imapflow
│   │   │   ├── providers.ts           # Static provider catalog (8 providers)
│   │   │   └── parser.ts             # .eml parsing via mailparser
│   │   ├── storage/
│   │   │   ├── database.ts           # SQLite connection, migrations, all queries
│   │   │   ├── blob-store.ts         # Sharded .eml blob storage
│   │   │   ├── fts-index.ts          # FTS5 full-text search
│   │   │   └── attachment-text.ts    # Text extraction from PDF/DOCX/TXT/HTML
│   │   └── services/
│   │       ├── sync-service.ts       # IMAP sync pipeline
│   │       ├── archive-service.ts    # Archive lifecycle (open/create/list)
│   │       └── credential-service.ts # Encrypted credential vault
│   ├── renderer/
│   │   ├── index.html                 # HTML entry point
│   │   ├── main.tsx                   # React root mount
│   │   ├── App.tsx                    # Router + layout shell
│   │   ├── hooks/
│   │   │   └── useIpc.ts            # React hooks for IPC calls
│   │   ├── pages/
│   │   │   ├── StartPage.tsx
│   │   │   ├── ArchiveEmailPage.tsx
│   │   │   ├── BrowserPage.tsx
│   │   │   ├── SearchPage.tsx
│   │   │   ├── AdminPage.tsx
│   │   │   ├── GuidaPage.tsx
│   │   │   └── AboutPage.tsx
│   │   ├── components/
│   │   │   ├── Navigator.tsx
│   │   │   ├── FolderTree.tsx
│   │   │   ├── MessageList.tsx
│   │   │   ├── MessagePreview.tsx
│   │   │   ├── ProviderCard.tsx
│   │   │   ├── SyncProgressDialog.tsx
│   │   │   ├── AccountWizard.tsx
│   │   │   └── MasterPasswordDialogs.tsx
│   │   └── themes/
│   │       └── themes.css
│   ├── shared/
│   │   └── types.ts                   # Domain models, IPC channel types
│   └── preload/
│       └── index.ts                   # contextBridge for secure IPC
├── resources/
│   ├── GUIDA.md                       # User guide (Italian)
│   └── providers/                     # Provider setup docs
├── tests/
│   ├── unit/
│   │   ├── providers.test.ts
│   │   ├── parser.test.ts
│   │   ├── blob-store.test.ts
│   │   ├── fts-index.test.ts
│   │   ├── paths.test.ts
│   │   ├── database.test.ts
│   │   └── credential-service.test.ts
│   ├── integration/
│   │   ├── sync-service.test.ts
│   │   ├── archive-service.test.ts
│   │   └── fake-imap.ts              # Mock IMAP server for testing
│   └── ui/
│       ├── pages.test.tsx
│       └── components.test.tsx
├── package.json
├── tsconfig.json
├── tsconfig.main.json
├── tsconfig.renderer.json
├── vite.config.ts
├── electron-builder.yml
├── .eslintrc.cjs
└── .prettierrc
```

---

## Phase 1: Project Scaffold + Shared Types

### Task 1: Initialize Electron + Vite project

**Files:**
- Create: `mailstore-electron/package.json`
- Create: `mailstore-electron/tsconfig.json`
- Create: `mailstore-electron/tsconfig.main.json`
- Create: `mailstore-electron/tsconfig.renderer.json`
- Create: `mailstore-electron/vite.config.ts`
- Create: `mailstore-electron/electron-builder.yml`
- Create: `mailstore-electron/.eslintrc.cjs`
- Create: `mailstore-electron/.prettierrc`
- Create: `mailstore-electron/src/main/index.ts`
- Create: `mailstore-electron/src/preload/index.ts`
- Create: `mailstore-electron/src/renderer/index.html`
- Create: `mailstore-electron/src/renderer/main.tsx`
- Create: `mailstore-electron/src/renderer/App.tsx`

- [ ] **Step 1: Create project directory and package.json**

```bash
mkdir -p mailstore-electron
```

```json
// mailstore-electron/package.json
{
  "name": "mailstore-linux",
  "version": "1.0.0",
  "description": "Portable email archiver for Linux",
  "main": "dist/main/index.js",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "build:main": "tsc -p tsconfig.main.json",
    "build:renderer": "vite build",
    "start": "electron dist/main/index.js",
    "package": "electron-builder",
    "test": "vitest run",
    "test:watch": "vitest",
    "lint": "eslint src/ tests/",
    "format": "prettier --write 'src/**/*.{ts,tsx}' 'tests/**/*.ts'"
  },
  "dependencies": {
    "better-sqlite3": "^11.0.0",
    "imapflow": "^1.0.0",
    "mailparser": "^3.0.0",
    "pdf-parse": "^1.1.1",
    "mammoth": "^1.8.0",
    "react": "^18.3.0",
    "react-dom": "^18.3.0",
    "react-router-dom": "^7.0.0",
    "react-i18next": "^15.0.0",
    "i18next": "^24.0.0",
    "marked": "^15.0.0"
  },
  "devDependencies": {
    "electron": "^33.0.0",
    "electron-builder": "^25.0.0",
    "@electron/rebuild": "^3.0.0",
    "vite": "^6.0.0",
    "@vitejs/plugin-react": "^4.0.0",
    "vitest": "^3.0.0",
    "typescript": "^5.7.0",
    "@types/react": "^18.3.0",
    "@types/react-dom": "^18.3.0",
    "@types/better-sqlite3": "^7.0.0",
    "@types/mailparser": "^3.0.0",
    "@testing-library/react": "^16.0.0",
    "@testing-library/jest-dom": "^6.0.0",
    "jsdom": "^25.0.0",
    "eslint": "^9.0.0",
    "@typescript-eslint/eslint-plugin": "^8.0.0",
    "@typescript-eslint/parser": "^8.0.0",
    "prettier": "^3.0.0"
  }
}
```

- [ ] **Step 2: Create TypeScript configs**

```json
// mailstore-electron/tsconfig.json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true,
    "resolveJsonModule": true,
    "declaration": true,
    "declarationMap": true,
    "sourceMap": true,
    "baseUrl": ".",
    "paths": {
      "@shared/*": ["src/shared/*"]
    }
  },
  "references": [
    { "path": "./tsconfig.main.json" },
    { "path": "./tsconfig.renderer.json" }
  ]
}
```

```json
// mailstore-electron/tsconfig.main.json
{
  "extends": "./tsconfig.json",
  "compilerOptions": {
    "module": "CommonJS",
    "moduleResolution": "node",
    "outDir": "dist/main",
    "rootDir": "src"
  },
  "include": ["src/main/**/*", "src/shared/**/*", "src/preload/**/*"]
}
```

```json
// mailstore-electron/tsconfig.renderer.json
{
  "extends": "./tsconfig.json",
  "compilerOptions": {
    "jsx": "react-jsx",
    "outDir": "dist/renderer",
    "rootDir": "src/renderer",
    "lib": ["ES2022", "DOM", "DOM.Iterable"]
  },
  "include": ["src/renderer/**/*", "src/shared/**/*"]
}
```

- [ ] **Step 3: Create Vite config**

```typescript
// mailstore-electron/vite.config.ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  plugins: [react()],
  root: 'src/renderer',
  base: './',
  build: {
    outDir: '../../dist/renderer',
    emptyOutDir: true,
  },
  resolve: {
    alias: {
      '@shared': path.resolve(__dirname, 'src/shared'),
    },
  },
  server: {
    port: 5173,
  },
});
```

- [ ] **Step 4: Create electron-builder config**

```yaml
# mailstore-electron/electron-builder.yml
appId: com.mailstore.linux
productName: MailStore Linux
directories:
  output: release
linux:
  target: AppImage
  category: Office
files:
  - dist/**/*
  - resources/**/*
  - "!node_modules/**/{test,__tests__,tests}/**"
asar: true
npmRebuild: true
```

- [ ] **Step 5: Create linter and formatter configs**

```javascript
// mailstore-electron/.eslintrc.cjs
module.exports = {
  root: true,
  parser: '@typescript-eslint/parser',
  plugins: ['@typescript-eslint'],
  extends: [
    'eslint:recommended',
    'plugin:@typescript-eslint/recommended',
  ],
  rules: {
    '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_' }],
    'no-restricted-imports': ['error', {
      patterns: [
        { group: ['../main/*', '../../main/*'], message: 'Renderer cannot import from main process' },
      ],
    }],
  },
  ignorePatterns: ['dist/', 'node_modules/', '*.js'],
};
```

```json
// mailstore-electron/.prettierrc
{
  "singleQuote": true,
  "trailingComma": "all",
  "printWidth": 100,
  "tabWidth": 2,
  "semi": true
}
```

- [ ] **Step 6: Create Electron main process entry**

```typescript
// mailstore-electron/src/main/index.ts
import { app, BrowserWindow } from 'electron';
import path from 'path';

let mainWindow: BrowserWindow | null = null;

function createWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  if (process.env.NODE_ENV === 'development') {
    mainWindow.loadURL('http://localhost:5173');
  } else {
    mainWindow.loadFile(path.join(__dirname, '../renderer/index.html'));
  }

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
  app.quit();
});
```

- [ ] **Step 7: Create preload script**

```typescript
// mailstore-electron/src/preload/index.ts
import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('api', {
  invoke: (channel: string, ...args: unknown[]) => ipcRenderer.invoke(channel, ...args),
  on: (channel: string, callback: (...args: unknown[]) => void) => {
    const subscription = (_event: Electron.IpcRendererEvent, ...args: unknown[]) => callback(...args);
    ipcRenderer.on(channel, subscription);
    return () => ipcRenderer.removeListener(channel, subscription);
  },
});
```

- [ ] **Step 8: Create renderer entry files**

```html
<!-- mailstore-electron/src/renderer/index.html -->
<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline';" />
  <title>MailStore Linux</title>
</head>
<body>
  <div id="root"></div>
  <script type="module" src="./main.tsx"></script>
</body>
</html>
```

```tsx
// mailstore-electron/src/renderer/main.tsx
import React from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';

const root = createRoot(document.getElementById('root')!);
root.render(<App />);
```

```tsx
// mailstore-electron/src/renderer/App.tsx
import React from 'react';

export function App(): React.ReactElement {
  return <div>MailStore Linux</div>;
}
```

- [ ] **Step 9: Install dependencies and verify project builds**

```bash
cd mailstore-electron && npm install
```

Run: `npx tsc -p tsconfig.main.json --noEmit`
Expected: no errors

- [ ] **Step 10: Commit**

```bash
git add mailstore-electron/
git commit -m "feat: initialize Electron + Vite + React project scaffold"
```

---

### Task 2: Define shared types

**Files:**
- Create: `mailstore-electron/src/shared/types.ts`

- [ ] **Step 1: Write domain model types**

```typescript
// mailstore-electron/src/shared/types.ts

// ─── Domain Models ───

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
  // Joined from messages table:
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
  cidMap: Map<string, { contentType: string; data: Buffer }>;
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

// ─── IPC Channel Types ───

export interface IpcChannels {
  // Accounts
  'accounts:list': { args: []; result: Account[] };
  'accounts:get': { args: [accountId: number]; result: Account | null };
  'accounts:create': {
    args: [data: {
      providerId: string;
      displayName: string;
      host: string;
      port: number;
      useSsl: boolean;
      username: string;
      password: string;
    }];
    result: number;
  };
  'accounts:update': {
    args: [accountId: number, data: {
      displayName: string;
      host: string;
      port: number;
      useSsl: boolean;
      username: string;
    }];
    result: void;
  };
  'accounts:delete': { args: [accountId: number]; result: void };

  // Folders
  'folders:list': { args: [accountId: number]; result: Folder[] };
  'folders:count-messages': { args: [folderId: number, recursive: boolean]; result: number };

  // Messages
  'messages:list-by-folder': { args: [folderId: number]; result: Placement[] };
  'messages:get': { args: [messageId: number]; result: Message | null };
  'messages:get-content': { args: [messageId: number]; result: { bodyText: string; bodyHtml: string | null; attachments: { filename: string; contentType: string }[] } };
  'messages:get-attachment': { args: [messageId: number, filename: string]; result: { data: number[]; contentType: string } };
  'messages:delete': { args: [contentHash: string]; result: void };
  'messages:delete-folder': { args: [folderId: number]; result: number };

  // Search
  'search:query': { args: [query: string, limit?: number]; result: Message[] };

  // Sync
  'sync:start': { args: [accountId: number]; result: SyncStats };
  'sync:cancel': { args: []; result: void };
  // Event (main → renderer): 'sync:progress' → SyncProgress

  // Credentials
  'credentials:is-encrypted': { args: []; result: boolean };
  'credentials:unlock': { args: [password: string]; result: boolean };
  'credentials:set-master': { args: [password: string]; result: void };
  'credentials:change-master': { args: [oldPassword: string, newPassword: string]; result: void };
  'credentials:remove-master': { args: [password: string]; result: void };

  // Archive
  'archive:stats': { args: []; result: ArchiveStats };
  'archive:integrity-check': { args: []; result: string[] };
  'archive:vacuum': { args: []; result: void };
  'archive:rebuild-fts': { args: []; result: void };

  // Settings
  'settings:get': { args: [key: string]; result: string | null };
  'settings:set': { args: [key: string, value: string]; result: void };

  // Providers
  'providers:list': { args: []; result: Provider[] };
  'providers:get': { args: [providerId: string]; result: Provider | null };

  // App
  'app:open-external': { args: [url: string]; result: void };
  'app:open-attachment': { args: [messageId: number, filename: string]; result: void };
}
```

- [ ] **Step 2: Verify types compile**

Run: `npx tsc -p tsconfig.main.json --noEmit`
Expected: no errors

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/shared/types.ts
git commit -m "feat: define shared domain models and IPC channel types"
```

---

## Phase 2: Storage Layer (better-sqlite3)

### Task 3: Providers catalog

**Files:**
- Create: `mailstore-electron/src/main/imap/providers.ts`
- Create: `mailstore-electron/tests/unit/providers.test.ts`

- [ ] **Step 1: Write test for providers**

```typescript
// mailstore-electron/tests/unit/providers.test.ts
import { describe, it, expect } from 'vitest';
import { PROVIDERS, getProvider } from '../../src/main/imap/providers';

describe('providers', () => {
  it('has 8 providers', () => {
    expect(PROVIDERS).toHaveLength(8);
  });

  it('all providers have required fields', () => {
    for (const p of PROVIDERS) {
      expect(p.id).toBeTruthy();
      expect(p.displayName).toBeTruthy();
      expect(p.imapPort).toBeGreaterThan(0);
      expect(typeof p.useSsl).toBe('boolean');
      expect(['password', 'app_password']).toContain(p.authType);
    }
  });

  it('getProvider returns known provider', () => {
    const gmail = getProvider('gmail');
    expect(gmail.imapHost).toBe('imap.gmail.com');
    expect(gmail.authType).toBe('app_password');
    expect(gmail.requiresAppPassword).toBe(true);
  });

  it('getProvider throws for unknown provider', () => {
    expect(() => getProvider('nonexistent')).toThrow('Unknown provider: nonexistent');
  });

  it('generic_imap has null host', () => {
    const generic = getProvider('generic_imap');
    expect(generic.imapHost).toBeNull();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd mailstore-electron && npx vitest run tests/unit/providers.test.ts`
Expected: FAIL — module not found

- [ ] **Step 3: Implement providers**

```typescript
// mailstore-electron/src/main/imap/providers.ts
import { Provider } from '@shared/types';

export const PROVIDERS: Provider[] = [
  {
    id: 'tiscali',
    displayName: 'Tiscali',
    imapHost: 'imapmail.tiscali.it',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/tiscali.md',
    requiresAppPassword: false,
    brandColor: '#004aad',
  },
  {
    id: 'libero',
    displayName: 'Libero',
    imapHost: 'imapmail.libero.it',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/libero.md',
    requiresAppPassword: false,
    brandColor: '#ff6600',
  },
  {
    id: 'virgilio',
    displayName: 'Virgilio',
    imapHost: 'in.virgilio.it',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/virgilio.md',
    requiresAppPassword: false,
    brandColor: '#e4002b',
  },
  {
    id: 'alice',
    displayName: 'Alice / TIM',
    imapHost: 'imap.alice.it',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/alice.md',
    requiresAppPassword: false,
    brandColor: '#00457c',
  },
  {
    id: 'outlook',
    displayName: 'Outlook',
    imapHost: 'outlook.office365.com',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/outlook.md',
    requiresAppPassword: false,
    brandColor: '#0078d4',
  },
  {
    id: 'yahoo',
    displayName: 'Yahoo',
    imapHost: 'imap.mail.yahoo.com',
    imapPort: 993,
    useSsl: true,
    authType: 'app_password',
    setupNotesPath: 'docs/providers/yahoo.md',
    requiresAppPassword: true,
    brandColor: '#6001d2',
  },
  {
    id: 'gmail',
    displayName: 'Gmail',
    imapHost: 'imap.gmail.com',
    imapPort: 993,
    useSsl: true,
    authType: 'app_password',
    setupNotesPath: 'docs/providers/gmail.md',
    requiresAppPassword: true,
    brandColor: '#ea4335',
  },
  {
    id: 'generic_imap',
    displayName: 'IMAP Generico',
    imapHost: null,
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/generic_imap.md',
    requiresAppPassword: false,
    brandColor: '#666666',
  },
];

export function getProvider(providerId: string): Provider {
  const provider = PROVIDERS.find((p) => p.id === providerId);
  if (!provider) {
    throw new Error(`Unknown provider: ${providerId}`);
  }
  return provider;
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/unit/providers.test.ts`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/main/imap/providers.ts mailstore-electron/tests/unit/providers.test.ts
git commit -m "feat: add IMAP provider catalog with 8 providers"
```

---

### Task 4: Portable data directory resolution

**Files:**
- Create: `mailstore-electron/src/main/paths.ts`
- Create: `mailstore-electron/tests/unit/paths.test.ts`

- [ ] **Step 1: Write tests for path resolution**

```typescript
// mailstore-electron/tests/unit/paths.test.ts
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { resolveDataDir } from '../../src/main/paths';

describe('resolveDataDir', () => {
  let tmpDir: string;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'mailstore-test-'));
    // Clear env vars
    delete process.env.MAILSTORE_DATA_DIR;
    delete process.env.APPIMAGE;
    delete process.env.XDG_DATA_HOME;
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('uses MAILSTORE_DATA_DIR when set', () => {
    const dataDir = path.join(tmpDir, 'custom-data');
    process.env.MAILSTORE_DATA_DIR = dataDir;

    const result = resolveDataDir();
    expect(result).toBe(dataDir);
    expect(fs.existsSync(path.join(result, 'archives'))).toBe(true);
  });

  it('uses AppImage directory when APPIMAGE is set', () => {
    const appImagePath = path.join(tmpDir, 'MailStore.AppImage');
    fs.writeFileSync(appImagePath, '');
    process.env.APPIMAGE = appImagePath;

    const result = resolveDataDir();
    expect(result).toBe(path.join(tmpDir, 'data'));
  });

  it('uses XDG_DATA_HOME fallback', () => {
    process.env.XDG_DATA_HOME = path.join(tmpDir, '.local', 'share');

    // Make exe dir non-writable by passing it explicitly
    const result = resolveDataDir(path.join('/usr', 'bin'));
    expect(result).toBe(path.join(tmpDir, '.local', 'share', 'mailstore'));
  });

  it('creates archives subdirectory', () => {
    const dataDir = path.join(tmpDir, 'data');
    process.env.MAILSTORE_DATA_DIR = dataDir;

    resolveDataDir();
    expect(fs.existsSync(path.join(dataDir, 'archives'))).toBe(true);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd mailstore-electron && npx vitest run tests/unit/paths.test.ts`
Expected: FAIL — module not found

- [ ] **Step 3: Implement path resolution**

```typescript
// mailstore-electron/src/main/paths.ts
import fs from 'fs';
import path from 'path';
import os from 'os';

export function resolveDataDir(exeDir?: string): string {
  let dataDir: string;

  // 1. Explicit override via env var
  if (process.env.MAILSTORE_DATA_DIR) {
    dataDir = process.env.MAILSTORE_DATA_DIR;
  }
  // 2. AppImage portable mode
  else if (process.env.APPIMAGE) {
    const appImageDir = path.dirname(process.env.APPIMAGE);
    dataDir = path.join(appImageDir, 'data');
  }
  // 3. Executable directory (if writable)
  else {
    const dir = exeDir ?? path.dirname(process.execPath);
    const candidateDir = path.join(dir, 'data');
    if (isWritable(dir)) {
      dataDir = candidateDir;
    }
    // 4. XDG fallback
    else {
      const xdgData = process.env.XDG_DATA_HOME ?? path.join(os.homedir(), '.local', 'share');
      dataDir = path.join(xdgData, 'mailstore');
    }
  }

  // Ensure directories exist
  fs.mkdirSync(path.join(dataDir, 'archives'), { recursive: true });
  return dataDir;
}

function isWritable(dir: string): boolean {
  try {
    fs.accessSync(dir, fs.constants.W_OK);
    return true;
  } catch {
    return false;
  }
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/unit/paths.test.ts`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/main/paths.ts mailstore-electron/tests/unit/paths.test.ts
git commit -m "feat: add portable data directory resolution"
```

---

### Task 5: Blob store

**Files:**
- Create: `mailstore-electron/src/main/storage/blob-store.ts`
- Create: `mailstore-electron/tests/unit/blob-store.test.ts`

- [ ] **Step 1: Write tests for blob store**

```typescript
// mailstore-electron/tests/unit/blob-store.test.ts
import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { BlobStore } from '../../src/main/storage/blob-store';
import crypto from 'crypto';

describe('BlobStore', () => {
  let tmpDir: string;
  let store: BlobStore;

  const sampleContent = Buffer.from('Subject: Test\r\n\r\nHello');
  const sampleHash = crypto.createHash('sha256').update(sampleContent).digest('hex');

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'blobstore-test-'));
    store = new BlobStore(tmpDir);
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('relativePath uses first 2 hex chars for sharding', () => {
    const rel = store.relativePath(sampleHash);
    expect(rel).toBe(`blobs/${sampleHash.slice(0, 2)}/${sampleHash}.eml`);
  });

  it('store writes file and returns relative path', () => {
    const rel = store.store(sampleHash, sampleContent);
    expect(rel).toBe(`blobs/${sampleHash.slice(0, 2)}/${sampleHash}.eml`);

    const abs = path.join(tmpDir, rel);
    expect(fs.existsSync(abs)).toBe(true);
    expect(fs.readFileSync(abs)).toEqual(sampleContent);
  });

  it('store is idempotent', () => {
    const rel1 = store.store(sampleHash, sampleContent);
    const rel2 = store.store(sampleHash, sampleContent);
    expect(rel1).toBe(rel2);
  });

  it('exists returns false for missing blob', () => {
    expect(store.exists(sampleHash)).toBe(false);
  });

  it('exists returns true after store', () => {
    store.store(sampleHash, sampleContent);
    expect(store.exists(sampleHash)).toBe(true);
  });

  it('read returns stored content', () => {
    const rel = store.store(sampleHash, sampleContent);
    expect(store.read(rel)).toEqual(sampleContent);
  });

  it('delete removes blob file', () => {
    const rel = store.store(sampleHash, sampleContent);
    store.delete(rel);
    expect(store.exists(sampleHash)).toBe(false);
  });

  it('delete is idempotent for missing files', () => {
    expect(() => store.delete('blobs/aa/nonexistent.eml')).not.toThrow();
  });

  it('validateHash rejects invalid hashes', () => {
    expect(() => store.relativePath('not-a-hash')).toThrow();
    expect(() => store.relativePath('ABCD'.repeat(16))).toThrow(); // uppercase
    expect(() => store.relativePath('abcd'.repeat(15))).toThrow(); // too short
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd mailstore-electron && npx vitest run tests/unit/blob-store.test.ts`
Expected: FAIL — module not found

- [ ] **Step 3: Implement blob store**

```typescript
// mailstore-electron/src/main/storage/blob-store.ts
import fs from 'fs';
import path from 'path';
import crypto from 'crypto';

const HASH_RE = /^[0-9a-f]{64}$/;

export class BlobStore {
  private readonly root: string;

  constructor(archiveRoot: string) {
    this.root = archiveRoot;
  }

  private validateHash(h: string): void {
    if (!HASH_RE.test(h)) {
      throw new Error(`Invalid SHA256 hash: ${h}`);
    }
  }

  relativePath(h: string): string {
    this.validateHash(h);
    return `blobs/${h.slice(0, 2)}/${h}.eml`;
  }

  absolutePath(h: string): string {
    return path.join(this.root, this.relativePath(h));
  }

  exists(h: string): boolean {
    return fs.existsSync(this.absolutePath(h));
  }

  store(h: string, raw: Buffer): string {
    this.validateHash(h);
    const rel = this.relativePath(h);
    const abs = path.join(this.root, rel);

    if (fs.existsSync(abs)) {
      return rel;
    }

    const dir = path.dirname(abs);
    fs.mkdirSync(dir, { recursive: true });

    // Atomic write: temp file → fsync → rename
    const tmpPath = abs + `.tmp.${crypto.randomBytes(4).toString('hex')}`;
    const fd = fs.openSync(tmpPath, 'w');
    try {
      fs.writeSync(fd, raw);
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
    fs.renameSync(tmpPath, abs);

    return rel;
  }

  read(relativePath: string): Buffer {
    return fs.readFileSync(path.join(this.root, relativePath));
  }

  delete(relativePath: string): void {
    const abs = path.join(this.root, relativePath);
    try {
      fs.unlinkSync(abs);
    } catch (err: unknown) {
      if ((err as NodeJS.ErrnoException).code !== 'ENOENT') {
        console.error(`BlobStore.delete failed for ${relativePath}:`, err);
      }
    }
  }
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/unit/blob-store.test.ts`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/main/storage/blob-store.ts mailstore-electron/tests/unit/blob-store.test.ts
git commit -m "feat: add sharded blob store for .eml storage"
```

---

### Task 6: Database — connection, migrations, settings

**Files:**
- Create: `mailstore-electron/src/main/storage/database.ts`
- Create: `mailstore-electron/tests/unit/database.test.ts`

- [ ] **Step 1: Write tests for database basics**

```typescript
// mailstore-electron/tests/unit/database.test.ts
import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { Database } from '../../src/main/storage/database';

describe('Database', () => {
  let tmpDir: string;
  let db: Database;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'db-test-'));
    db = Database.open(path.join(tmpDir, 'catalog.db'));
  });

  afterEach(() => {
    db.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  describe('migrations', () => {
    it('creates schema_version table', () => {
      const row = db.conn.prepare('SELECT MAX(version) as v FROM schema_version').get() as { v: number };
      expect(row.v).toBeGreaterThanOrEqual(3);
    });

    it('creates all required tables', () => {
      const tables = db.conn
        .prepare("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        .all()
        .map((r: any) => r.name);

      expect(tables).toContain('settings');
      expect(tables).toContain('accounts');
      expect(tables).toContain('folders');
      expect(tables).toContain('messages');
      expect(tables).toContain('message_placements');
      expect(tables).toContain('deleted_messages');
    });

    it('creates FTS5 virtual table', () => {
      const tables = db.conn
        .prepare("SELECT name FROM sqlite_master WHERE type='table' AND name='messages_fts'")
        .all();
      expect(tables).toHaveLength(1);
    });
  });

  describe('settings', () => {
    it('getSetting returns null for missing key', () => {
      expect(db.getSetting('nonexistent')).toBeNull();
    });

    it('getSetting returns default for missing key', () => {
      expect(db.getSetting('nonexistent', 'fallback')).toBe('fallback');
    });

    it('setSetting and getSetting roundtrip', () => {
      db.setSetting('theme', 'dark');
      expect(db.getSetting('theme')).toBe('dark');
    });

    it('setSetting overwrites existing value', () => {
      db.setSetting('theme', 'dark');
      db.setSetting('theme', 'light');
      expect(db.getSetting('theme')).toBe('light');
    });
  });

  describe('accounts', () => {
    it('insertAccount returns id', () => {
      const id = db.insertAccount('gmail', 'My Gmail', 'gmail', 'imap.gmail.com', 993, true, 'user@gmail.com');
      expect(id).toBeGreaterThan(0);
    });

    it('listAccounts returns all accounts', () => {
      db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'a@gmail.com');
      db.insertAccount('tiscali', 'Tiscali', 'tiscali', 'imapmail.tiscali.it', 993, true, 'b@tiscali.it');
      expect(db.listAccounts()).toHaveLength(2);
    });

    it('getAccount returns account by id', () => {
      const id = db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'user@gmail.com');
      const account = db.getAccount(id);
      expect(account).not.toBeNull();
      expect(account!.username).toBe('user@gmail.com');
      expect(account!.provider_id).toBe('gmail');
    });

    it('deleteAccount removes account', () => {
      const id = db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'user@gmail.com');
      db.deleteAccount(id);
      expect(db.getAccount(id)).toBeNull();
    });
  });

  describe('folders', () => {
    let accountId: number;

    beforeEach(() => {
      accountId = db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'user@gmail.com');
    });

    it('upsertFolder returns folder id', () => {
      const id = db.upsertFolder(accountId, 'INBOX', '/');
      expect(id).toBeGreaterThan(0);
    });

    it('upsertFolder is idempotent', () => {
      const id1 = db.upsertFolder(accountId, 'INBOX', '/');
      const id2 = db.upsertFolder(accountId, 'INBOX', '/');
      expect(id1).toBe(id2);
    });

    it('listFolders returns folders for account', () => {
      db.upsertFolder(accountId, 'INBOX', '/');
      db.upsertFolder(accountId, 'Sent', '/');
      expect(db.listFolders(accountId)).toHaveLength(2);
    });
  });

  describe('messages', () => {
    it('insertMessageIfNew returns message id', () => {
      const id = db.insertMessageIfNew(
        'a'.repeat(64), null, 'Test', 'from@test.com',
        ['to@test.com'], [], Math.floor(Date.now() / 1000),
        1024, false, 'blobs/aa/aaa...eml',
      );
      expect(id).toBeGreaterThan(0);
    });

    it('insertMessageIfNew deduplicates by content_hash', () => {
      const hash = 'b'.repeat(64);
      const id1 = db.insertMessageIfNew(hash, null, 'Test', 'from@test.com', [], [], null, 1024, false, 'blobs/bb/bbb.eml');
      const id2 = db.insertMessageIfNew(hash, null, 'Test2', 'other@test.com', [], [], null, 2048, false, 'blobs/bb/bbb.eml');
      expect(id1).toBe(id2);
    });
  });

  describe('placements', () => {
    let accountId: number;
    let folderId: number;
    let messageId: number;

    beforeEach(() => {
      accountId = db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'u@g.com');
      folderId = db.upsertFolder(accountId, 'INBOX', '/');
      messageId = db.insertMessageIfNew('c'.repeat(64), null, 'Subj', 'f@t.com', [], [], null, 100, false, 'blobs/cc/ccc.eml');
    });

    it('insertPlacement creates placement', () => {
      db.insertPlacement(messageId, folderId, 1, 12345, ['\\Seen']);
      const placements = db.listPlacementsForFolder(folderId);
      expect(placements).toHaveLength(1);
      expect(placements[0].imap_uid).toBe(1);
    });

    it('insertPlacement is idempotent', () => {
      db.insertPlacement(messageId, folderId, 1, 12345, []);
      db.insertPlacement(messageId, folderId, 1, 12345, []);
      expect(db.listPlacementsForFolder(folderId)).toHaveLength(1);
    });
  });

  describe('deletion', () => {
    it('deleteMessage creates tombstone', () => {
      const hash = 'd'.repeat(64);
      db.insertMessageIfNew(hash, null, 'Sub', 'f@t.com', [], [], null, 100, false, 'blobs/dd/ddd.eml');
      db.deleteMessage(hash);
      expect(db.isMessageDeleted(hash)).toBe(true);
    });

    it('isMessageDeleted returns false for unknown hash', () => {
      expect(db.isMessageDeleted('e'.repeat(64))).toBe(false);
    });
  });

  describe('transactions', () => {
    it('rollback reverts changes', () => {
      db.begin();
      db.insertAccount('gmail', 'Gmail', 'gmail', 'imap.gmail.com', 993, true, 'u@g.com');
      db.rollback();
      expect(db.listAccounts()).toHaveLength(0);
    });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd mailstore-electron && npx vitest run tests/unit/database.test.ts`
Expected: FAIL — module not found

- [ ] **Step 3: Implement database**

```typescript
// mailstore-electron/src/main/storage/database.ts
import BetterSqlite3 from 'better-sqlite3';
import type { Database as SqliteDb } from 'better-sqlite3';

const MIGRATIONS: string[] = [
  // Migration 1: base schema
  `CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
  );

  CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    kind TEXT NOT NULL,
    host TEXT NOT NULL,
    port INTEGER NOT NULL,
    use_ssl INTEGER NOT NULL DEFAULT 1,
    username TEXT NOT NULL,
    last_sync_at INTEGER
  );

  CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    delimiter TEXT NOT NULL DEFAULT '',
    uidvalidity INTEGER NOT NULL DEFAULT 0,
    uidnext INTEGER NOT NULL DEFAULT 1,
    UNIQUE(account_id, path)
  );

  CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_hash TEXT NOT NULL UNIQUE,
    message_id TEXT,
    subject TEXT,
    from_addr TEXT,
    to_addrs TEXT NOT NULL DEFAULT '[]',
    cc_addrs TEXT NOT NULL DEFAULT '[]',
    date_sent INTEGER,
    size_bytes INTEGER NOT NULL,
    has_attachments INTEGER NOT NULL DEFAULT 0,
    blob_path TEXT NOT NULL,
    indexed_at INTEGER NOT NULL
  );

  CREATE TABLE IF NOT EXISTS message_placements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    imap_uid INTEGER NOT NULL,
    imap_uidvalidity INTEGER NOT NULL,
    flags TEXT NOT NULL DEFAULT '[]',
    fetched_at INTEGER NOT NULL,
    UNIQUE(message_id, folder_id, imap_uid)
  );

  CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at INTEGER NOT NULL
  );

  INSERT INTO schema_version (version, applied_at) VALUES (1, strftime('%s', 'now'));`,

  // Migration 2: FTS5
  `CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
    subject,
    from_addr,
    body_text,
    attachments_text,
    content='',
    tokenize='unicode61 remove_diacritics 2'
  );

  INSERT INTO schema_version (version, applied_at) VALUES (2, strftime('%s', 'now'));`,

  // Migration 3: deleted messages (tombstones)
  `CREATE TABLE IF NOT EXISTS deleted_messages (
    content_hash TEXT PRIMARY KEY,
    deleted_at INTEGER NOT NULL
  );

  INSERT INTO schema_version (version, applied_at) VALUES (3, strftime('%s', 'now'));`,
];

export class Database {
  readonly conn: SqliteDb;

  private constructor(conn: SqliteDb) {
    this.conn = conn;
  }

  static open(dbPath: string): Database {
    const conn = new BetterSqlite3(dbPath);

    // Pragmas
    conn.pragma('journal_mode = WAL');
    conn.pragma('synchronous = NORMAL');
    conn.pragma('foreign_keys = ON');
    conn.pragma('temp_store = MEMORY');
    conn.pragma('cache_size = -20000'); // 20 MB

    const db = new Database(conn);
    db.migrate();
    return db;
  }

  private migrate(): void {
    // Ensure schema_version table exists for version check
    this.conn.exec(`
      CREATE TABLE IF NOT EXISTS schema_version (
        version INTEGER PRIMARY KEY,
        applied_at INTEGER NOT NULL
      )
    `);

    const currentVersion = (
      this.conn.prepare('SELECT MAX(version) as v FROM schema_version').get() as { v: number | null }
    ).v ?? 0;

    for (let i = currentVersion; i < MIGRATIONS.length; i++) {
      this.conn.exec(MIGRATIONS[i]);
    }
  }

  close(): void {
    this.conn.close();
  }

  begin(): void {
    this.conn.exec('BEGIN');
  }

  commit(): void {
    this.conn.exec('COMMIT');
  }

  rollback(): void {
    this.conn.exec('ROLLBACK');
  }

  // ─── Settings ───

  getSetting(key: string, defaultValue?: string): string | null {
    const row = this.conn.prepare('SELECT value FROM settings WHERE key = ?').get(key) as { value: string } | undefined;
    return row?.value ?? defaultValue ?? null;
  }

  setSetting(key: string, value: string): void {
    this.conn.prepare('INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?').run(key, value, value);
  }

  // ─── Accounts ───

  insertAccount(
    providerId: string, displayName: string, kind: string,
    host: string, port: number, useSsl: boolean, username: string,
  ): number {
    const result = this.conn.prepare(
      'INSERT INTO accounts (provider_id, display_name, kind, host, port, use_ssl, username) VALUES (?, ?, ?, ?, ?, ?, ?)',
    ).run(providerId, displayName, kind, host, port, useSsl ? 1 : 0, username);
    return Number(result.lastInsertRowid);
  }

  listAccounts(): any[] {
    return this.conn.prepare('SELECT * FROM accounts ORDER BY id').all();
  }

  getAccount(accountId: number): any | null {
    return this.conn.prepare('SELECT * FROM accounts WHERE id = ?').get(accountId) ?? null;
  }

  updateAccount(
    accountId: number, displayName: string, host: string,
    port: number, useSsl: boolean, username: string,
  ): void {
    this.conn.prepare(
      'UPDATE accounts SET display_name = ?, host = ?, port = ?, use_ssl = ?, username = ? WHERE id = ?',
    ).run(displayName, host, port, useSsl ? 1 : 0, username, accountId);
  }

  updateAccountLastSync(accountId: number, ts: number): void {
    this.conn.prepare('UPDATE accounts SET last_sync_at = ? WHERE id = ?').run(ts, accountId);
  }

  deleteAccount(accountId: number): void {
    this.conn.prepare('DELETE FROM accounts WHERE id = ?').run(accountId);
  }

  // ─── Folders ───

  upsertFolder(accountId: number, folderPath: string, delimiter: string): number {
    const existing = this.conn.prepare(
      'SELECT id FROM folders WHERE account_id = ? AND path = ?',
    ).get(accountId, folderPath) as { id: number } | undefined;

    if (existing) return existing.id;

    const result = this.conn.prepare(
      'INSERT INTO folders (account_id, path, delimiter) VALUES (?, ?, ?)',
    ).run(accountId, folderPath, delimiter);
    return Number(result.lastInsertRowid);
  }

  getFolder(folderId: number): any | null {
    return this.conn.prepare('SELECT * FROM folders WHERE id = ?').get(folderId) ?? null;
  }

  listFolders(accountId: number): any[] {
    return this.conn.prepare('SELECT * FROM folders WHERE account_id = ? ORDER BY path').all(accountId);
  }

  updateFolderUidState(folderId: number, uidvalidity: number, uidnext: number): void {
    this.conn.prepare('UPDATE folders SET uidvalidity = ?, uidnext = ? WHERE id = ?').run(uidvalidity, uidnext, folderId);
  }

  // ─── Messages ───

  insertMessageIfNew(
    contentHash: string, messageId: string | null, subject: string | null,
    fromAddr: string | null, toAddrs: string[], ccAddrs: string[],
    dateSent: number | null, sizeBytes: number, hasAttachments: boolean,
    blobPath: string,
  ): number {
    const existing = this.conn.prepare(
      'SELECT id FROM messages WHERE content_hash = ?',
    ).get(contentHash) as { id: number } | undefined;

    if (existing) return existing.id;

    const now = Math.floor(Date.now() / 1000);
    const result = this.conn.prepare(
      `INSERT INTO messages
        (content_hash, message_id, subject, from_addr, to_addrs, cc_addrs, date_sent, size_bytes, has_attachments, blob_path, indexed_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    ).run(
      contentHash, messageId, subject, fromAddr,
      JSON.stringify(toAddrs), JSON.stringify(ccAddrs),
      dateSent, sizeBytes, hasAttachments ? 1 : 0, blobPath, now,
    );
    return Number(result.lastInsertRowid);
  }

  getMessage(messageId: number): any | null {
    return this.conn.prepare('SELECT * FROM messages WHERE id = ?').get(messageId) ?? null;
  }

  getMessageByHash(contentHash: string): any | null {
    return this.conn.prepare('SELECT * FROM messages WHERE content_hash = ?').get(contentHash) ?? null;
  }

  // ─── Placements ───

  insertPlacement(
    messageId: number, folderId: number, imapUid: number,
    uidvalidity: number, flags: string[],
  ): void {
    const now = Math.floor(Date.now() / 1000);
    this.conn.prepare(
      `INSERT OR IGNORE INTO message_placements
        (message_id, folder_id, imap_uid, imap_uidvalidity, flags, fetched_at)
       VALUES (?, ?, ?, ?, ?, ?)`,
    ).run(messageId, folderId, imapUid, uidvalidity, JSON.stringify(flags), now);
  }

  listPlacementsForFolder(folderId: number): any[] {
    return this.conn.prepare(
      `SELECT mp.*, m.content_hash, m.subject, m.from_addr, m.date_sent, m.size_bytes, m.has_attachments, m.blob_path
       FROM message_placements mp
       JOIN messages m ON m.id = mp.message_id
       WHERE mp.folder_id = ?
       ORDER BY m.date_sent DESC`,
    ).all(folderId);
  }

  // ─── Deletion ───

  deleteMessage(contentHash: string): void {
    const msg = this.getMessageByHash(contentHash);
    if (!msg) return;

    this.begin();
    try {
      // Remove FTS entry
      this.conn.prepare('DELETE FROM messages_fts WHERE rowid = ?').run(msg.id);
      // Remove placements
      this.conn.prepare('DELETE FROM message_placements WHERE message_id = ?').run(msg.id);
      // Remove message
      this.conn.prepare('DELETE FROM messages WHERE id = ?').run(msg.id);
      // Add tombstone
      const now = Math.floor(Date.now() / 1000);
      this.conn.prepare(
        'INSERT OR IGNORE INTO deleted_messages (content_hash, deleted_at) VALUES (?, ?)',
      ).run(contentHash, now);
      this.commit();
    } catch (err) {
      this.rollback();
      throw err;
    }
  }

  isMessageDeleted(contentHash: string): boolean {
    const row = this.conn.prepare('SELECT 1 FROM deleted_messages WHERE content_hash = ?').get(contentHash);
    return row !== undefined;
  }

  deleteMessagesInFolder(folderId: number, recursive: boolean): Array<{ contentHash: string; blobPath: string }> {
    const folder = this.getFolder(folderId);
    if (!folder) return [];

    let messages: any[];
    if (recursive) {
      messages = this.conn.prepare(
        `SELECT DISTINCT m.content_hash, m.blob_path, m.id
         FROM messages m
         JOIN message_placements mp ON mp.message_id = m.id
         JOIN folders f ON f.id = mp.folder_id
         WHERE f.id = ? OR f.path LIKE ?`,
      ).all(folderId, `${folder.path}/%`);
    } else {
      messages = this.conn.prepare(
        `SELECT DISTINCT m.content_hash, m.blob_path, m.id
         FROM messages m
         JOIN message_placements mp ON mp.message_id = m.id
         WHERE mp.folder_id = ?`,
      ).all(folderId);
    }

    const result: Array<{ contentHash: string; blobPath: string }> = [];
    this.begin();
    try {
      const now = Math.floor(Date.now() / 1000);
      for (const msg of messages) {
        this.conn.prepare('DELETE FROM messages_fts WHERE rowid = ?').run(msg.id);
        this.conn.prepare('DELETE FROM message_placements WHERE message_id = ?').run(msg.id);
        this.conn.prepare('DELETE FROM messages WHERE id = ?').run(msg.id);
        this.conn.prepare(
          'INSERT OR IGNORE INTO deleted_messages (content_hash, deleted_at) VALUES (?, ?)',
        ).run(msg.content_hash, now);
        result.push({ contentHash: msg.content_hash, blobPath: msg.blob_path });
      }
      this.commit();
    } catch (err) {
      this.rollback();
      throw err;
    }
    return result;
  }

  countMessagesInFolder(folderId: number, recursive: boolean): number {
    const folder = this.getFolder(folderId);
    if (!folder) return 0;

    if (recursive) {
      const row = this.conn.prepare(
        `SELECT COUNT(DISTINCT mp.message_id) as cnt
         FROM message_placements mp
         JOIN folders f ON f.id = mp.folder_id
         WHERE f.id = ? OR f.path LIKE ?`,
      ).get(folderId, `${folder.path}/%`) as { cnt: number };
      return row.cnt;
    }

    const row = this.conn.prepare(
      'SELECT COUNT(DISTINCT message_id) as cnt FROM message_placements WHERE folder_id = ?',
    ).get(folderId) as { cnt: number };
    return row.cnt;
  }
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/unit/database.test.ts`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/main/storage/database.ts mailstore-electron/tests/unit/database.test.ts
git commit -m "feat: add SQLite database with migrations and all query methods"
```

---

### Task 7: FTS index

**Files:**
- Create: `mailstore-electron/src/main/storage/fts-index.ts`
- Create: `mailstore-electron/tests/unit/fts-index.test.ts`

- [ ] **Step 1: Write tests for FTS**

```typescript
// mailstore-electron/tests/unit/fts-index.test.ts
import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { Database } from '../../src/main/storage/database';
import { FtsIndex } from '../../src/main/storage/fts-index';

describe('FtsIndex', () => {
  let tmpDir: string;
  let db: Database;
  let fts: FtsIndex;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'fts-test-'));
    db = Database.open(path.join(tmpDir, 'catalog.db'));
    fts = new FtsIndex(db.conn);
  });

  afterEach(() => {
    db.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('index and search finds message by subject', () => {
    fts.index(1, 'Riunione di lunedì', 'mario@test.com', 'Ciao, confermiamo la riunione', null);
    const results = fts.search('riunione');
    expect(results).toContain(1);
  });

  it('search is accent-insensitive', () => {
    fts.index(1, 'Perché no', null, '', null);
    expect(fts.search('perche')).toContain(1);
    expect(fts.search('perché')).toContain(1);
  });

  it('search supports boolean AND', () => {
    fts.index(1, 'Riunione importante', null, 'meeting details', null);
    fts.index(2, 'Riunione facoltativa', null, 'optional stuff', null);
    const results = fts.search('riunione AND importante');
    expect(results).toContain(1);
    expect(results).not.toContain(2);
  });

  it('search returns empty for no match', () => {
    fts.index(1, 'Hello', null, 'World', null);
    expect(fts.search('nonexistent')).toEqual([]);
  });

  it('search returns empty for malformed query', () => {
    fts.index(1, 'Test', null, '', null);
    expect(fts.search('AND OR NOT')).toEqual([]);
  });

  it('remove deletes from index', () => {
    fts.index(1, 'Findme', null, '', null);
    expect(fts.search('findme')).toContain(1);
    fts.remove(1);
    expect(fts.search('findme')).toEqual([]);
  });

  it('index replaces existing entry', () => {
    fts.index(1, 'Old subject', null, '', null);
    fts.index(1, 'New subject', null, '', null);
    expect(fts.search('old')).toEqual([]);
    expect(fts.search('new')).toContain(1);
  });

  it('respects limit parameter', () => {
    for (let i = 1; i <= 10; i++) {
      fts.index(i, `Message ${i}`, null, 'common keyword', null);
    }
    const results = fts.search('common', 5);
    expect(results).toHaveLength(5);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd mailstore-electron && npx vitest run tests/unit/fts-index.test.ts`
Expected: FAIL — module not found

- [ ] **Step 3: Implement FTS index**

```typescript
// mailstore-electron/src/main/storage/fts-index.ts
import type { Database as SqliteDb } from 'better-sqlite3';

export class FtsIndex {
  private readonly conn: SqliteDb;

  constructor(conn: SqliteDb) {
    this.conn = conn;
  }

  index(
    messageId: number,
    subject: string | null,
    fromAddr: string | null,
    bodyText: string | null,
    attachmentsText: string | null,
  ): void {
    // DELETE + INSERT pattern (contentless FTS5 requires this)
    this.conn.prepare('DELETE FROM messages_fts WHERE rowid = ?').run(messageId);
    this.conn.prepare(
      'INSERT INTO messages_fts (rowid, subject, from_addr, body_text, attachments_text) VALUES (?, ?, ?, ?, ?)',
    ).run(messageId, subject ?? '', fromAddr ?? '', bodyText ?? '', attachmentsText ?? '');
  }

  search(query: string, limit: number = 1000): number[] {
    try {
      const rows = this.conn.prepare(
        'SELECT rowid FROM messages_fts WHERE messages_fts MATCH ? ORDER BY rank LIMIT ?',
      ).all(query, limit) as Array<{ rowid: number }>;
      return rows.map((r) => r.rowid);
    } catch {
      // Malformed FTS query
      return [];
    }
  }

  remove(messageId: number): void {
    this.conn.prepare('DELETE FROM messages_fts WHERE rowid = ?').run(messageId);
  }
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/unit/fts-index.test.ts`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/main/storage/fts-index.ts mailstore-electron/tests/unit/fts-index.test.ts
git commit -m "feat: add FTS5 full-text search index"
```

---

### Task 8: Attachment text extraction

**Files:**
- Create: `mailstore-electron/src/main/storage/attachment-text.ts`

- [ ] **Step 1: Implement attachment text extraction**

```typescript
// mailstore-electron/src/main/storage/attachment-text.ts
import mammoth from 'mammoth';

const MAX_SIZE = 100 * 1024 * 1024; // 100 MB

export async function extractAttachmentText(
  filename: string,
  contentType: string,
  content: Buffer,
): Promise<string> {
  if (content.length > MAX_SIZE) {
    return '';
  }

  const ext = filename.toLowerCase().split('.').pop() ?? '';

  try {
    if (ext === 'txt' || contentType === 'text/plain') {
      return content.toString('utf-8');
    }

    if (ext === 'html' || ext === 'htm' || contentType === 'text/html') {
      return stripHtmlTags(content.toString('utf-8'));
    }

    if (ext === 'docx' || contentType === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document') {
      const result = await mammoth.extractRawText({ buffer: content });
      return result.value;
    }

    if (ext === 'pdf' || contentType === 'application/pdf') {
      // Dynamic import because pdf-parse has side effects
      const pdfParse = (await import('pdf-parse')).default;
      const data = await pdfParse(content);
      return data.text;
    }
  } catch {
    // Extraction failed — return empty string, don't crash sync
    return '';
  }

  return '';
}

function stripHtmlTags(html: string): string {
  return html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
}
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/main/storage/attachment-text.ts
git commit -m "feat: add attachment text extraction for PDF/DOCX/TXT/HTML"
```

---

## Phase 3: IMAP Client + Message Parser

### Task 9: Message parser

**Files:**
- Create: `mailstore-electron/src/main/imap/parser.ts`
- Create: `mailstore-electron/tests/unit/parser.test.ts`

- [ ] **Step 1: Write tests for message parser**

```typescript
// mailstore-electron/tests/unit/parser.test.ts
import { describe, it, expect } from 'vitest';
import { parseMessage } from '../../src/main/imap/parser';

const SIMPLE_EMAIL = Buffer.from(
  'From: sender@test.com\r\n' +
  'To: receiver@test.com\r\n' +
  'Cc: cc@test.com\r\n' +
  'Subject: Test Subject\r\n' +
  'Date: Thu, 10 Apr 2026 12:00:00 +0200\r\n' +
  'Message-ID: <test@example.com>\r\n' +
  'Content-Type: text/plain; charset=utf-8\r\n' +
  '\r\n' +
  'Hello, this is a test email.\r\n'
);

const MULTIPART_EMAIL = Buffer.from(
  'From: sender@test.com\r\n' +
  'To: receiver@test.com\r\n' +
  'Subject: Multipart Test\r\n' +
  'Date: Thu, 10 Apr 2026 12:00:00 +0200\r\n' +
  'MIME-Version: 1.0\r\n' +
  'Content-Type: multipart/alternative; boundary="boundary1"\r\n' +
  '\r\n' +
  '--boundary1\r\n' +
  'Content-Type: text/plain; charset=utf-8\r\n' +
  '\r\n' +
  'Plain text body\r\n' +
  '--boundary1\r\n' +
  'Content-Type: text/html; charset=utf-8\r\n' +
  '\r\n' +
  '<html><body><b>HTML body</b></body></html>\r\n' +
  '--boundary1--\r\n'
);

describe('parseMessage', () => {
  it('parses simple email headers', async () => {
    const msg = await parseMessage(SIMPLE_EMAIL);
    expect(msg.subject).toBe('Test Subject');
    expect(msg.fromAddr).toBe('sender@test.com');
    expect(msg.toAddrs).toContain('receiver@test.com');
    expect(msg.ccAddrs).toContain('cc@test.com');
    expect(msg.messageId).toBe('<test@example.com>');
  });

  it('parses date to unix timestamp', async () => {
    const msg = await parseMessage(SIMPLE_EMAIL);
    expect(msg.dateSent).not.toBeNull();
    expect(typeof msg.dateSent).toBe('number');
  });

  it('parses plain text body', async () => {
    const msg = await parseMessage(SIMPLE_EMAIL);
    expect(msg.bodyText).toContain('Hello, this is a test email.');
    expect(msg.bodyHtml).toBeNull();
  });

  it('parses multipart with text and html', async () => {
    const msg = await parseMessage(MULTIPART_EMAIL);
    expect(msg.bodyText).toContain('Plain text body');
    expect(msg.bodyHtml).toContain('<b>HTML body</b>');
  });

  it('sets hasAttachments to false for simple email', async () => {
    const msg = await parseMessage(SIMPLE_EMAIL);
    expect(msg.hasAttachments).toBe(false);
    expect(msg.attachments).toHaveLength(0);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd mailstore-electron && npx vitest run tests/unit/parser.test.ts`
Expected: FAIL — module not found

- [ ] **Step 3: Implement message parser**

```typescript
// mailstore-electron/src/main/imap/parser.ts
import { simpleParser, type ParsedMail } from 'mailparser';
import type { ParsedMessage, ParsedAttachment } from '@shared/types';

export async function parseMessage(raw: Buffer): Promise<ParsedMessage> {
  const parsed: ParsedMail = await simpleParser(raw);

  // Extract addresses
  const fromAddr = extractAddress(parsed.from);
  const toAddrs = extractAddresses(parsed.to);
  const ccAddrs = extractAddresses(parsed.cc);

  // Date to unix timestamp (seconds)
  const dateSent = parsed.date ? Math.floor(parsed.date.getTime() / 1000) : null;

  // Body
  const bodyText = parsed.text ?? '';
  const bodyHtml = parsed.html || null;

  // Attachments
  const attachments: ParsedAttachment[] = [];
  const cidMap = new Map<string, { contentType: string; data: Buffer }>();

  for (const att of parsed.attachments ?? []) {
    if (att.contentId && !att.contentDisposition?.startsWith('attachment')) {
      // Inline image with Content-ID
      const cid = att.contentId.replace(/^<|>$/g, '');
      cidMap.set(cid, {
        contentType: att.contentType,
        data: att.content,
      });
    } else {
      attachments.push({
        filename: att.filename ?? 'unnamed',
        contentType: att.contentType,
        content: att.content,
      });
    }
  }

  return {
    subject: parsed.subject ?? null,
    fromAddr,
    toAddrs,
    ccAddrs,
    dateSent,
    messageId: parsed.messageId ?? null,
    bodyText,
    bodyHtml,
    hasAttachments: attachments.length > 0,
    attachments,
    cidMap,
  };
}

function extractAddress(addr: ParsedMail['from']): string | null {
  if (!addr?.value?.length) return null;
  return addr.value[0].address ?? null;
}

function extractAddresses(addr: ParsedMail['to']): string[] {
  if (!addr) return [];
  const values = Array.isArray(addr) ? addr : [addr];
  return values.flatMap((v) => v.value.map((a) => a.address).filter(Boolean) as string[]);
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/unit/parser.test.ts`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/main/imap/parser.ts mailstore-electron/tests/unit/parser.test.ts
git commit -m "feat: add .eml message parser using mailparser"
```

---

### Task 10: IMAP client

**Files:**
- Create: `mailstore-electron/src/main/imap/client.ts`

- [ ] **Step 1: Implement IMAP client**

```typescript
// mailstore-electron/src/main/imap/client.ts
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
    this.client = null!; // Initialized in login()
  }

  async login(username: string, password: string): Promise<void> {
    this.client = new ImapFlow({
      host: this.host,
      port: this.port,
      secure: this.useSsl,
      auth: { user: username, pass: password },
      logger: false,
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

  async listFolders(): Promise<DiscoveredFolder[]> {
    const tree = await this.client.listTree();
    const folders: DiscoveredFolder[] = [];
    collectFolders(tree, folders);
    return folders;
  }

  async examineFolder(folderPath: string): Promise<FolderState> {
    const lock = await this.client.getMailboxLock(folderPath, { readonly: true });
    try {
      const mailbox = this.client.mailbox;
      if (!mailbox) throw new Error(`Failed to examine folder: ${folderPath}`);
      return {
        uidvalidity: mailbox.uidValidity,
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
      for (const uid of uids) {
        allUids.add(uid);
      }

      if (high === null) break; // Open-ended search done in one batch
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

    if (!message?.source) {
      throw new Error(`No body returned for UID ${uid}`);
    }

    return {
      uid,
      raw: message.source,
      flags: Array.from(message.flags ?? []),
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
```

- [ ] **Step 2: Commit**

```bash
git add mailstore-electron/src/main/imap/client.ts
git commit -m "feat: add IMAP client wrapper using imapflow"
```

---

## Phase 4: Services

### Task 11: Credential service

**Files:**
- Create: `mailstore-electron/src/main/services/credential-service.ts`
- Create: `mailstore-electron/tests/unit/credential-service.test.ts`

- [ ] **Step 1: Write tests for credential service**

```typescript
// mailstore-electron/tests/unit/credential-service.test.ts
import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { CredentialService } from '../../src/main/services/credential-service';

describe('CredentialService', () => {
  let tmpDir: string;
  let svc: CredentialService;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'cred-test-'));
    svc = new CredentialService(tmpDir);
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  describe('plaintext mode', () => {
    it('starts with no credentials', () => {
      expect(svc.isEncrypted()).toBe(false);
      expect(svc.exists()).toBe(false);
    });

    it('set and get password', () => {
      svc.setPassword(1, 'user@test.com', 'secret123');
      expect(svc.getPassword(1)).toBe('secret123');
    });

    it('overwrite existing password', () => {
      svc.setPassword(1, 'user@test.com', 'old');
      svc.setPassword(1, 'user@test.com', 'new');
      expect(svc.getPassword(1)).toBe('new');
    });

    it('removePassword removes credential', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.removePassword(1);
      expect(() => svc.getPassword(1)).toThrow();
    });

    it('persists to disk', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      const svc2 = new CredentialService(tmpDir);
      svc2.load();
      expect(svc2.getPassword(1)).toBe('secret');
    });
  });

  describe('encrypted mode', () => {
    it('setMasterPassword encrypts vault', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master123');
      expect(svc.isEncrypted()).toBe(true);
      // Plaintext file should be gone
      expect(fs.existsSync(path.join(tmpDir, 'credentials.json'))).toBe(false);
    });

    it('unlock decrypts vault', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master123');
      svc.lock();

      const ok = svc.unlock('master123');
      expect(ok).toBe(true);
      expect(svc.getPassword(1)).toBe('secret');
    });

    it('unlock fails with wrong password', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master123');
      svc.lock();

      const ok = svc.unlock('wrong');
      expect(ok).toBe(false);
    });

    it('changeMasterPassword re-encrypts vault', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('old');
      svc.changeMasterPassword('old', 'new');
      svc.lock();

      expect(svc.unlock('old')).toBe(false);
      expect(svc.unlock('new')).toBe(true);
      expect(svc.getPassword(1)).toBe('secret');
    });

    it('removeMasterPassword decrypts to plaintext', () => {
      svc.setPassword(1, 'user@test.com', 'secret');
      svc.setMasterPassword('master');
      svc.removeMasterPassword('master');

      expect(svc.isEncrypted()).toBe(false);
      expect(svc.getPassword(1)).toBe('secret');
    });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd mailstore-electron && npx vitest run tests/unit/credential-service.test.ts`
Expected: FAIL — module not found

- [ ] **Step 3: Implement credential service**

```typescript
// mailstore-electron/src/main/services/credential-service.ts
import fs from 'fs';
import path from 'path';
import crypto from 'crypto';

const MAGIC = Buffer.from('MSELCR02');
const SCRYPT_N = 2 ** 17;
const SCRYPT_R = 8;
const SCRYPT_P = 1;
const KEY_LEN = 32;
const SALT_LEN = 32;
const IV_LEN = 12;

interface CredentialEntry {
  account_id: number;
  username: string;
  password: string;
}

interface CredentialPayload {
  version: 1;
  credentials: CredentialEntry[];
}

export class CredentialService {
  private readonly dataDir: string;
  private credentials: CredentialEntry[] = [];
  private encryptionKey: Buffer | null = null;
  private _isEncrypted: boolean;

  constructor(dataDir: string) {
    this.dataDir = dataDir;
    this._isEncrypted = fs.existsSync(this.encPath());
    if (!this._isEncrypted) {
      this.load();
    }
  }

  private jsonPath(): string {
    return path.join(this.dataDir, 'credentials.json');
  }

  private encPath(): string {
    return path.join(this.dataDir, 'credentials.enc');
  }

  isEncrypted(): boolean {
    return this._isEncrypted;
  }

  exists(): boolean {
    return fs.existsSync(this.jsonPath()) || fs.existsSync(this.encPath());
  }

  isUnlocked(): boolean {
    return !this._isEncrypted || this.encryptionKey !== null;
  }

  load(): void {
    if (this._isEncrypted) return;
    if (!fs.existsSync(this.jsonPath())) return;

    const data = JSON.parse(fs.readFileSync(this.jsonPath(), 'utf-8')) as CredentialPayload;
    this.credentials = data.credentials;
  }

  lock(): void {
    this.encryptionKey = null;
    this.credentials = [];
  }

  getPassword(accountId: number): string {
    const entry = this.credentials.find((c) => c.account_id === accountId);
    if (!entry) throw new Error(`No credentials for account ${accountId}`);
    return entry.password;
  }

  setPassword(accountId: number, username: string, password: string): void {
    const idx = this.credentials.findIndex((c) => c.account_id === accountId);
    if (idx >= 0) {
      this.credentials[idx] = { account_id: accountId, username, password };
    } else {
      this.credentials.push({ account_id: accountId, username, password });
    }
    this.save();
  }

  removePassword(accountId: number): void {
    this.credentials = this.credentials.filter((c) => c.account_id !== accountId);
    this.save();
  }

  unlock(masterPassword: string): boolean {
    if (!fs.existsSync(this.encPath())) return false;

    const fileData = fs.readFileSync(this.encPath());
    const magic = fileData.subarray(0, 8);
    if (!magic.equals(MAGIC)) return false;

    const salt = fileData.subarray(8, 8 + SALT_LEN);
    const n = fileData.readUInt32LE(8 + SALT_LEN);
    const r = fileData.readUInt32LE(8 + SALT_LEN + 4);
    const p = fileData.readUInt32LE(8 + SALT_LEN + 8);
    const iv = fileData.subarray(8 + SALT_LEN + 12, 8 + SALT_LEN + 12 + IV_LEN);
    const ciphertext = fileData.subarray(8 + SALT_LEN + 12 + IV_LEN);

    try {
      const key = crypto.scryptSync(masterPassword, salt, KEY_LEN, { N: n, r, p });
      const authTagLen = 16;
      const encData = ciphertext.subarray(0, ciphertext.length - authTagLen);
      const authTag = ciphertext.subarray(ciphertext.length - authTagLen);

      const decipher = crypto.createDecipheriv('aes-256-gcm', key, iv);
      decipher.setAuthTag(authTag);
      const decrypted = Buffer.concat([decipher.update(encData), decipher.final()]);

      const payload = JSON.parse(decrypted.toString('utf-8')) as CredentialPayload;
      this.credentials = payload.credentials;
      this.encryptionKey = key;
      return true;
    } catch {
      return false;
    }
  }

  setMasterPassword(masterPassword: string): void {
    if (this._isEncrypted) throw new Error('Vault is already encrypted');

    this.encryptionKey = this.deriveKey(masterPassword);
    this._isEncrypted = true;
    this.save();

    // Remove plaintext file
    if (fs.existsSync(this.jsonPath())) {
      fs.unlinkSync(this.jsonPath());
    }
  }

  changeMasterPassword(oldPassword: string, newPassword: string): void {
    if (!this.unlock(oldPassword)) {
      throw new Error('Invalid master password');
    }
    this.encryptionKey = this.deriveKey(newPassword);
    this.save();
  }

  removeMasterPassword(masterPassword: string): void {
    if (!this.unlock(masterPassword)) {
      throw new Error('Invalid master password');
    }
    this._isEncrypted = false;
    this.encryptionKey = null;
    this.save();

    // Remove encrypted file
    if (fs.existsSync(this.encPath())) {
      fs.unlinkSync(this.encPath());
    }
  }

  private deriveKey(password: string): Buffer {
    const salt = crypto.randomBytes(SALT_LEN);
    const key = crypto.scryptSync(password, salt, KEY_LEN, { N: SCRYPT_N, r: SCRYPT_R, p: SCRYPT_P });
    // Store salt on key for later use
    (key as any)._salt = salt;
    return key;
  }

  private save(): void {
    const payload: CredentialPayload = { version: 1, credentials: this.credentials };

    if (this._isEncrypted && this.encryptionKey) {
      this.saveEncrypted(payload);
    } else {
      this.savePlaintext(payload);
    }
  }

  private savePlaintext(payload: CredentialPayload): void {
    const json = JSON.stringify(payload, null, 2);
    atomicWrite(this.jsonPath(), Buffer.from(json, 'utf-8'));
  }

  private saveEncrypted(payload: CredentialPayload): void {
    const salt = (this.encryptionKey as any)._salt ?? crypto.randomBytes(SALT_LEN);
    let key: Buffer;
    if ((this.encryptionKey as any)._salt) {
      key = this.encryptionKey!;
    } else {
      key = crypto.scryptSync('', salt, KEY_LEN, { N: SCRYPT_N, r: SCRYPT_R, p: SCRYPT_P });
    }

    const iv = crypto.randomBytes(IV_LEN);
    const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
    const plaintext = Buffer.from(JSON.stringify(payload), 'utf-8');
    const encrypted = Buffer.concat([cipher.update(plaintext), cipher.final()]);
    const authTag = cipher.getAuthTag();

    // Build file: magic + salt + scrypt params + iv + ciphertext + auth tag
    const header = Buffer.alloc(8 + SALT_LEN + 12 + IV_LEN);
    MAGIC.copy(header, 0);
    salt.copy(header, 8);
    header.writeUInt32LE(SCRYPT_N, 8 + SALT_LEN);
    header.writeUInt32LE(SCRYPT_R, 8 + SALT_LEN + 4);
    header.writeUInt32LE(SCRYPT_P, 8 + SALT_LEN + 8);
    iv.copy(header, 8 + SALT_LEN + 12);

    const fileData = Buffer.concat([header, encrypted, authTag]);
    atomicWrite(this.encPath(), fileData);
  }
}

function atomicWrite(filePath: string, data: Buffer): void {
  const tmpPath = filePath + `.tmp.${crypto.randomBytes(4).toString('hex')}`;
  const fd = fs.openSync(tmpPath, 'w');
  try {
    fs.writeSync(fd, data);
    fs.fsyncSync(fd);
  } finally {
    fs.closeSync(fd);
  }
  fs.renameSync(tmpPath, filePath);
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/unit/credential-service.test.ts`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/main/services/credential-service.ts mailstore-electron/tests/unit/credential-service.test.ts
git commit -m "feat: add credential service with AES-256-GCM encryption"
```

---

### Task 12: Archive service

**Files:**
- Create: `mailstore-electron/src/main/services/archive-service.ts`
- Create: `mailstore-electron/tests/integration/archive-service.test.ts`

- [ ] **Step 1: Write tests for archive service**

```typescript
// mailstore-electron/tests/integration/archive-service.test.ts
import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { ArchiveService } from '../../src/main/services/archive-service';

describe('ArchiveService', () => {
  let tmpDir: string;
  let svc: ArchiveService;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'archive-test-'));
    svc = new ArchiveService(tmpDir);
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('create initializes archive directory and database', () => {
    const archive = svc.create('default');
    expect(fs.existsSync(path.join(tmpDir, 'archives', 'default', 'catalog.db'))).toBe(true);
    archive.close();
  });

  it('create throws for invalid name', () => {
    expect(() => svc.create('bad name!')).toThrow();
  });

  it('create throws for duplicate name', () => {
    svc.create('test').close();
    expect(() => svc.create('test')).toThrow();
  });

  it('open returns existing archive', () => {
    svc.create('default').close();
    const archive = svc.open('default');
    expect(archive.name).toBe('default');
    archive.close();
  });

  it('open throws for nonexistent archive', () => {
    expect(() => svc.open('nonexistent')).toThrow();
  });

  it('list returns all archives', () => {
    svc.create('alpha').close();
    svc.create('beta').close();
    const archives = svc.list();
    expect(archives.map((a) => a.name)).toEqual(['alpha', 'beta']);
    archives.forEach((a) => a.close());
  });

  it('deleteMessageById removes message and blob', () => {
    const archive = svc.create('default');
    const hash = 'a'.repeat(64);
    archive.blobs.store(hash, Buffer.from('test'));
    archive.db.insertMessageIfNew(hash, null, 'Sub', 'f@t.com', [], [], null, 100, false, archive.blobs.relativePath(hash));

    const msg = archive.db.getMessageByHash(hash);
    archive.deleteMessageById(msg.id);

    expect(archive.db.getMessageByHash(hash)).toBeNull();
    expect(archive.blobs.exists(hash)).toBe(false);
    expect(archive.db.isMessageDeleted(hash)).toBe(true);
    archive.close();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd mailstore-electron && npx vitest run tests/integration/archive-service.test.ts`
Expected: FAIL — module not found

- [ ] **Step 3: Implement archive service**

```typescript
// mailstore-electron/src/main/services/archive-service.ts
import fs from 'fs';
import path from 'path';
import { Database } from '../storage/database';
import { BlobStore } from '../storage/blob-store';

const NAME_RE = /^[a-zA-Z0-9_-]+$/;

export interface Archive {
  name: string;
  root: string;
  db: Database;
  blobs: BlobStore;
  close(): void;
  deleteMessageById(messageId: number): void;
  deleteFolderContents(folderId: number): number;
}

export class ArchiveService {
  private readonly archivesDir: string;

  constructor(dataDir: string) {
    this.archivesDir = path.join(dataDir, 'archives');
    fs.mkdirSync(this.archivesDir, { recursive: true });
  }

  private validateName(name: string): void {
    if (!name || !NAME_RE.test(name)) {
      throw new Error(`Invalid archive name: ${name}`);
    }
  }

  create(name: string): Archive {
    this.validateName(name);
    const root = path.join(this.archivesDir, name);
    if (fs.existsSync(root)) {
      throw new Error(`Archive already exists: ${name}`);
    }

    fs.mkdirSync(root, { recursive: true });
    const db = Database.open(path.join(root, 'catalog.db'));
    const blobs = new BlobStore(root);
    return this.makeArchive(name, root, db, blobs);
  }

  open(name: string): Archive {
    this.validateName(name);
    const root = path.join(this.archivesDir, name);
    if (!fs.existsSync(root)) {
      throw new Error(`Archive not found: ${name}`);
    }

    const db = Database.open(path.join(root, 'catalog.db'));
    const blobs = new BlobStore(root);
    return this.makeArchive(name, root, db, blobs);
  }

  list(): Archive[] {
    if (!fs.existsSync(this.archivesDir)) return [];

    return fs.readdirSync(this.archivesDir)
      .filter((name) => NAME_RE.test(name))
      .filter((name) => fs.existsSync(path.join(this.archivesDir, name, 'catalog.db')))
      .sort()
      .map((name) => this.open(name));
  }

  private makeArchive(name: string, root: string, db: Database, blobs: BlobStore): Archive {
    return {
      name,
      root,
      db,
      blobs,
      close() {
        db.close();
      },
      deleteMessageById(messageId: number) {
        const msg = db.getMessage(messageId);
        if (!msg) return;

        db.deleteMessage(msg.content_hash);
        blobs.delete(msg.blob_path);
      },
      deleteFolderContents(folderId: number) {
        const deleted = db.deleteMessagesInFolder(folderId, true);
        for (const { blobPath } of deleted) {
          blobs.delete(blobPath);
        }
        return deleted.length;
      },
    };
  }
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/integration/archive-service.test.ts`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/main/services/archive-service.ts mailstore-electron/tests/integration/archive-service.test.ts
git commit -m "feat: add archive service for create/open/list/delete"
```

---

### Task 13: Sync service

**Files:**
- Create: `mailstore-electron/src/main/services/sync-service.ts`
- Create: `mailstore-electron/tests/integration/fake-imap.ts`
- Create: `mailstore-electron/tests/integration/sync-service.test.ts`

- [ ] **Step 1: Create fake IMAP server for testing**

```typescript
// mailstore-electron/tests/integration/fake-imap.ts
import type { DiscoveredFolder, FolderState, FetchedMessage } from '../../src/main/imap/client';

export class FakeImapClient {
  private folders: Map<string, { state: FolderState; messages: Map<number, Buffer> }> = new Map();
  loggedIn = false;

  addFolder(path: string, uidvalidity: number, messages: Array<{ uid: number; raw: Buffer }>): void {
    const msgMap = new Map<number, Buffer>();
    for (const m of messages) {
      msgMap.set(m.uid, m.raw);
    }
    this.folders.set(path, {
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

  async listFolders(): Promise<DiscoveredFolder[]> {
    return Array.from(this.folders.keys()).map((p) => ({
      path: p,
      delimiter: '/',
      rawName: p,
    }));
  }

  async examineFolder(folderPath: string): Promise<FolderState> {
    const folder = this.folders.get(folderPath);
    if (!folder) throw new Error(`Folder not found: ${folderPath}`);
    return folder.state;
  }

  async searchUidsChunked(low: number, high: number | null): Promise<number[]> {
    // Return UIDs in range from ALL folders (caller should have examined first)
    const allUids: number[] = [];
    for (const folder of this.folders.values()) {
      for (const uid of folder.messages.keys()) {
        if (uid >= low && (high === null || uid <= high)) {
          allUids.push(uid);
        }
      }
    }
    return allUids.sort((a, b) => a - b);
  }

  async fetchMessage(uid: number): Promise<FetchedMessage> {
    for (const folder of this.folders.values()) {
      const raw = folder.messages.get(uid);
      if (raw) return { uid, raw, flags: [] };
    }
    throw new Error(`Message not found: UID ${uid}`);
  }

  // For testing: set to scope search to current folder
  private _currentFolder: string | null = null;
  async searchUidsInCurrentFolder(low: number, high: number | null): Promise<number[]> {
    if (!this._currentFolder) return [];
    const folder = this.folders.get(this._currentFolder);
    if (!folder) return [];
    const uids: number[] = [];
    for (const uid of folder.messages.keys()) {
      if (uid >= low && (high === null || uid <= high)) {
        uids.push(uid);
      }
    }
    return uids.sort((a, b) => a - b);
  }

  setCurrentFolder(path: string): void {
    this._currentFolder = path;
  }
}
```

- [ ] **Step 2: Write tests for sync service**

```typescript
// mailstore-electron/tests/integration/sync-service.test.ts
import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { Database } from '../../src/main/storage/database';
import { BlobStore } from '../../src/main/storage/blob-store';
import { FtsIndex } from '../../src/main/storage/fts-index';
import { SyncService } from '../../src/main/services/sync-service';
import { FakeImapClient } from './fake-imap';

const makeEmail = (subject: string, body: string): Buffer => {
  return Buffer.from(
    `From: sender@test.com\r\n` +
    `To: receiver@test.com\r\n` +
    `Subject: ${subject}\r\n` +
    `Date: Thu, 10 Apr 2026 12:00:00 +0200\r\n` +
    `Message-ID: <${subject.replace(/\s/g, '')}@test.com>\r\n` +
    `Content-Type: text/plain; charset=utf-8\r\n` +
    `\r\n` +
    `${body}\r\n`
  );
};

describe('SyncService', () => {
  let tmpDir: string;
  let db: Database;
  let blobs: BlobStore;
  let fts: FtsIndex;
  let fakeImap: FakeImapClient;
  let accountId: number;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'sync-test-'));
    db = Database.open(path.join(tmpDir, 'catalog.db'));
    blobs = new BlobStore(tmpDir);
    fts = new FtsIndex(db.conn);
    fakeImap = new FakeImapClient();
    accountId = db.insertAccount('gmail', 'Test', 'gmail', 'imap.gmail.com', 993, true, 'test@gmail.com');
  });

  afterEach(() => {
    db.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('syncs messages from IMAP to local store', async () => {
    fakeImap.addFolder('INBOX', 1, [
      { uid: 1, raw: makeEmail('First', 'Hello') },
      { uid: 2, raw: makeEmail('Second', 'World') },
    ]);

    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    const stats = await svc.run();

    expect(stats.messagesAdded).toBe(2);
    expect(stats.foldersProcessed).toBe(1);
    expect(stats.errors).toHaveLength(0);
  });

  it('deduplicates identical messages', async () => {
    const email = makeEmail('Same', 'Content');
    fakeImap.addFolder('INBOX', 1, [{ uid: 1, raw: email }]);
    fakeImap.addFolder('Sent', 2, [{ uid: 1, raw: email }]);

    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    const stats = await svc.run();

    expect(stats.messagesAdded).toBe(1);
    expect(stats.placementsAdded).toBe(2);
  });

  it('skips tombstoned messages', async () => {
    const email = makeEmail('Deleted', 'Gone');
    const crypto = await import('crypto');
    const hash = crypto.createHash('sha256').update(email).digest('hex');
    db.begin();
    db.conn.prepare('INSERT INTO deleted_messages (content_hash, deleted_at) VALUES (?, ?)').run(hash, Math.floor(Date.now() / 1000));
    db.commit();

    fakeImap.addFolder('INBOX', 1, [{ uid: 1, raw: email }]);
    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    const stats = await svc.run();

    expect(stats.messagesAdded).toBe(0);
  });

  it('reports progress', async () => {
    fakeImap.addFolder('INBOX', 1, [
      { uid: 1, raw: makeEmail('Msg1', 'Body1') },
    ]);

    const progress: Array<{ path: string; current: number; total: number }> = [];
    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass', (p, c, t) => {
      progress.push({ path: p, current: c, total: t });
    });
    await svc.run();

    expect(progress.length).toBeGreaterThan(0);
    expect(progress[0].path).toBe('INBOX');
  });

  it('cancellation stops sync', async () => {
    fakeImap.addFolder('INBOX', 1, [
      { uid: 1, raw: makeEmail('Msg1', 'Body1') },
      { uid: 2, raw: makeEmail('Msg2', 'Body2') },
      { uid: 3, raw: makeEmail('Msg3', 'Body3') },
    ]);

    const svc = new SyncService(db, blobs, fts, fakeImap as any, accountId, 'test', 'pass');
    svc.cancel(); // Cancel immediately
    const stats = await svc.run();

    expect(stats.messagesAdded).toBeLessThan(3);
  });
});
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd mailstore-electron && npx vitest run tests/integration/sync-service.test.ts`
Expected: FAIL — module not found

- [ ] **Step 4: Implement sync service**

```typescript
// mailstore-electron/src/main/services/sync-service.ts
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

export class SyncService {
  private readonly db: Database;
  private readonly blobs: BlobStore;
  private readonly fts: FtsIndex;
  private readonly imap: ImapClient;
  private readonly accountId: number;
  private readonly username: string;
  private readonly password: string;
  private readonly onProgress?: ProgressCallback;
  private shouldStop = false;

  constructor(
    db: Database,
    blobs: BlobStore,
    fts: FtsIndex,
    imap: ImapClient,
    accountId: number,
    username: string,
    password: string,
    onProgress?: ProgressCallback,
  ) {
    this.db = db;
    this.blobs = blobs;
    this.fts = fts;
    this.imap = imap;
    this.accountId = accountId;
    this.username = username;
    this.password = password;
    this.onProgress = onProgress;
  }

  cancel(): void {
    this.shouldStop = true;
  }

  async run(): Promise<SyncStats> {
    const stats: SyncStats = {
      messagesAdded: 0,
      placementsAdded: 0,
      foldersProcessed: 0,
      errors: [],
    };

    await this.imap.login(this.username, this.password);
    try {
      const folders = await this.imap.listFolders();
      for (const folder of folders) {
        if (this.shouldStop) break;
        try {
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

    // Detect UID validity change (folder recreated)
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

    this.db.updateFolderUidState(folderId, state.uidvalidity, state.uidnext);
  }

  private async fetchAndStore(
    folderId: number,
    uidvalidity: number,
    uid: number,
    stats: SyncStats,
  ): Promise<void> {
    const fetched = await this.imap.fetchMessage(uid);
    const contentHash = crypto.createHash('sha256').update(fetched.raw).digest('hex');

    // Skip tombstoned
    if (this.db.isMessageDeleted(contentHash)) return;

    // Check if message already exists (dedup)
    const existing = this.db.getMessageByHash(contentHash);
    let messageId: number;

    if (existing) {
      messageId = existing.id;
    } else {
      // Parse and store
      const parsed = await parseMessage(fetched.raw);
      const blobPath = this.blobs.store(contentHash, fetched.raw);

      // Extract attachment text
      let attachmentsText = '';
      for (const att of parsed.attachments) {
        const text = await extractAttachmentText(att.filename, att.contentType, att.content);
        if (text) attachmentsText += text + '\n';
      }

      messageId = this.db.insertMessageIfNew(
        contentHash,
        parsed.messageId,
        parsed.subject,
        parsed.fromAddr,
        parsed.toAddrs,
        parsed.ccAddrs,
        parsed.dateSent,
        fetched.raw.length,
        parsed.hasAttachments,
        blobPath,
      );

      this.fts.index(messageId, parsed.subject, parsed.fromAddr, parsed.bodyText, attachmentsText || null);
      stats.messagesAdded++;
    }

    this.db.insertPlacement(messageId, folderId, uid, uidvalidity, fetched.flags);
    stats.placementsAdded++;
  }
}
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd mailstore-electron && npx vitest run tests/integration/sync-service.test.ts`
Expected: all PASS

- [ ] **Step 6: Commit**

```bash
git add mailstore-electron/src/main/services/sync-service.ts mailstore-electron/tests/integration/fake-imap.ts mailstore-electron/tests/integration/sync-service.test.ts
git commit -m "feat: add IMAP sync pipeline with dedup, tombstones, and progress"
```

---

## Phase 5: IPC Layer

### Task 14: IPC handler registration

**Files:**
- Create: `mailstore-electron/src/main/ipc.ts`
- Modify: `mailstore-electron/src/main/index.ts`

- [ ] **Step 1: Implement IPC handlers**

```typescript
// mailstore-electron/src/main/ipc.ts
import { ipcMain, shell } from 'electron';
import path from 'path';
import fs from 'fs';
import type { Archive, ArchiveService } from './services/archive-service';
import type { CredentialService } from './services/credential-service';
import type { FtsIndex } from './storage/fts-index';
import { ImapClient } from './imap/client';
import { SyncService } from './services/sync-service';
import { parseMessage } from './imap/parser';
import { PROVIDERS, getProvider } from './imap/providers';
import type { BrowserWindow } from 'electron';

let activeSyncService: SyncService | null = null;

export function registerIpcHandlers(
  archive: Archive,
  credentials: CredentialService,
  archiveService: ArchiveService,
  mainWindow: BrowserWindow,
): void {
  const { db, blobs } = archive;
  const fts = new FtsIndex(db.conn);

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

  // ─── Messages ───

  ipcMain.handle('messages:list-by-folder', (_e, folderId: number) => db.listPlacementsForFolder(folderId));
  ipcMain.handle('messages:get', (_e, messageId: number) => db.getMessage(messageId));

  ipcMain.handle('messages:get-content', async (_e, messageId: number) => {
    const msg = db.getMessage(messageId);
    if (!msg) return null;

    const raw = blobs.read(msg.blob_path);
    const parsed = await parseMessage(raw);

    // Resolve CID references to data URIs in HTML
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
      attachments: parsed.attachments.map((a) => ({
        filename: a.filename,
        contentType: a.contentType,
      })),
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
    if (msg) {
      db.deleteMessage(contentHash);
      blobs.delete(msg.blob_path);
    }
  });

  ipcMain.handle('messages:delete-folder', (_e, folderId: number) => {
    const deleted = db.deleteMessagesInFolder(folderId, true);
    for (const { blobPath } of deleted) {
      blobs.delete(blobPath);
    }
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
    );

    const stats = await activeSyncService.run();
    activeSyncService = null;
    return stats;
  });

  ipcMain.handle('sync:cancel', () => {
    activeSyncService?.cancel();
  });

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

    return {
      totalMessages,
      totalPlacements,
      totalFolders,
      totalAccounts: accounts.length,
      dbSizeBytes: dbSize,
      blobsSizeBytes: blobsSize,
    };
  });

  ipcMain.handle('archive:integrity-check', () => {
    const result = db.conn.pragma('integrity_check') as Array<{ integrity_check: string }>;
    return result.map((r) => r.integrity_check);
  });

  ipcMain.handle('archive:vacuum', () => {
    db.conn.exec('VACUUM');
  });

  ipcMain.handle('archive:rebuild-fts', () => {
    db.conn.exec('DELETE FROM messages_fts');
    const messages = db.conn.prepare('SELECT id, subject, from_addr FROM messages').all() as Array<{ id: number; subject: string; from_addr: string }>;
    for (const msg of messages) {
      fts.index(msg.id, msg.subject, msg.from_addr, '', null);
    }
  });

  // ─── Settings ───

  ipcMain.handle('settings:get', (_e, key: string) => db.getSetting(key));
  ipcMain.handle('settings:set', (_e, key: string, value: string) => db.setSetting(key, value));

  // ─── App ───

  ipcMain.handle('app:open-external', (_e, url: string) => shell.openExternal(url));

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
}
```

- [ ] **Step 2: Update main process to wire up IPC**

```typescript
// mailstore-electron/src/main/index.ts
import { app, BrowserWindow } from 'electron';
import path from 'path';
import { resolveDataDir } from './paths';
import { ArchiveService } from './services/archive-service';
import { CredentialService } from './services/credential-service';
import { registerIpcHandlers } from './ipc';

let mainWindow: BrowserWindow | null = null;

function createWindow(): void {
  const dataDir = resolveDataDir();
  const archiveService = new ArchiveService(dataDir);
  const credentials = new CredentialService(dataDir);

  // Open or create default archive
  let archive;
  try {
    archive = archiveService.open('default');
  } catch {
    archive = archiveService.create('default');
  }

  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  registerIpcHandlers(archive, credentials, archiveService, mainWindow);

  if (process.env.NODE_ENV === 'development') {
    mainWindow.loadURL('http://localhost:5173');
  } else {
    mainWindow.loadFile(path.join(__dirname, '../renderer/index.html'));
  }

  mainWindow.on('closed', () => {
    archive.close();
    mainWindow = null;
  });
}

app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
  app.quit();
});
```

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/main/ipc.ts mailstore-electron/src/main/index.ts
git commit -m "feat: add IPC handler registration and wire up main process"
```

---

## Phase 6: React UI

### Task 15: Theme system + IPC hooks + layout shell

**Files:**
- Create: `mailstore-electron/src/renderer/themes/themes.css`
- Create: `mailstore-electron/src/renderer/hooks/useIpc.ts`
- Modify: `mailstore-electron/src/renderer/App.tsx`

- [ ] **Step 1: Create theme CSS**

```css
/* mailstore-electron/src/renderer/themes/themes.css */
:root[data-theme="dark"] {
  --bg-primary: #1e1e1e;
  --bg-secondary: #252526;
  --bg-tertiary: #2d2d30;
  --bg-hover: #3e3e42;
  --bg-selected: #094771;
  --text-primary: #e0e0e0;
  --text-secondary: #a0a0a0;
  --text-muted: #6a6a6a;
  --border: #3e3e42;
  --accent: #0078d4;
  --accent-hover: #1a8ad4;
  --danger: #d32f2f;
  --success: #4caf50;
  --warning: #ff9800;
  --shadow: rgba(0, 0, 0, 0.4);
}

:root[data-theme="light"] {
  --bg-primary: #ffffff;
  --bg-secondary: #f5f5f5;
  --bg-tertiary: #e8e8e8;
  --bg-hover: #e0e0e0;
  --bg-selected: #cce5ff;
  --text-primary: #333333;
  --text-secondary: #666666;
  --text-muted: #999999;
  --border: #d0d0d0;
  --accent: #0078d4;
  --accent-hover: #005a9e;
  --danger: #d32f2f;
  --success: #388e3c;
  --warning: #f57c00;
  --shadow: rgba(0, 0, 0, 0.15);
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  font-size: 14px;
  color: var(--text-primary);
  background: var(--bg-primary);
}

/* Common utility classes */
.btn {
  padding: 6px 16px;
  border: 1px solid var(--border);
  border-radius: 4px;
  background: var(--bg-secondary);
  color: var(--text-primary);
  cursor: pointer;
  font-size: 13px;
}

.btn:hover {
  background: var(--bg-hover);
}

.btn-primary {
  background: var(--accent);
  border-color: var(--accent);
  color: #ffffff;
}

.btn-primary:hover {
  background: var(--accent-hover);
}

.btn-danger {
  background: var(--danger);
  border-color: var(--danger);
  color: #ffffff;
}
```

- [ ] **Step 2: Create IPC hooks**

```typescript
// mailstore-electron/src/renderer/hooks/useIpc.ts
import { useState, useEffect, useCallback, useRef } from 'react';

declare global {
  interface Window {
    api: {
      invoke: (channel: string, ...args: unknown[]) => Promise<unknown>;
      on: (channel: string, callback: (...args: unknown[]) => void) => () => void;
    };
  }
}

export function useIpc<T>(channel: string, ...args: unknown[]): {
  data: T | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
} {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const argsRef = useRef(args);
  argsRef.current = args;

  const fetch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await window.api.invoke(channel, ...argsRef.current);
      setData(result as T);
    } catch (err: unknown) {
      setError(String(err));
    } finally {
      setLoading(false);
    }
  }, [channel]);

  useEffect(() => {
    fetch();
  }, [fetch, ...args]);

  return { data, loading, error, refetch: fetch };
}

export function useIpcMutation<T>(channel: string): {
  mutate: (...args: unknown[]) => Promise<T>;
  loading: boolean;
  error: string | null;
} {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mutate = useCallback(async (...args: unknown[]): Promise<T> => {
    setLoading(true);
    setError(null);
    try {
      const result = await window.api.invoke(channel, ...args);
      return result as T;
    } catch (err: unknown) {
      setError(String(err));
      throw err;
    } finally {
      setLoading(false);
    }
  }, [channel]);

  return { mutate, loading, error };
}

export function useIpcEvent<T>(channel: string, callback: (data: T) => void): void {
  useEffect(() => {
    const unsubscribe = window.api.on(channel, (...args: unknown[]) => {
      callback(args[0] as T);
    });
    return unsubscribe;
  }, [channel, callback]);
}
```

- [ ] **Step 3: Create App layout with router**

```tsx
// mailstore-electron/src/renderer/App.tsx
import React, { useEffect, useState } from 'react';
import { HashRouter, Routes, Route, useNavigate, useLocation } from 'react-router-dom';
import './themes/themes.css';

// Placeholder pages — will be implemented in Tasks 16-22
function StartPage() { return <div className="page">Start</div>; }
function ArchiveEmailPage() { return <div className="page">Archive Email</div>; }
function BrowserPage() { return <div className="page">Browser</div>; }
function SearchPage() { return <div className="page">Search</div>; }
function AdminPage() { return <div className="page">Admin</div>; }
function GuidaPage() { return <div className="page">Guida</div>; }
function AboutPage() { return <div className="page">About</div>; }

function Navigator({ onNavigate }: { onNavigate: (path: string) => void }) {
  const items = [
    { path: '/', label: 'Home' },
    { path: '/archive', label: 'Archivia Email' },
    { path: '/browser', label: 'Sfoglia Archivio' },
    { path: '/search', label: 'Cerca' },
    { path: '/admin', label: 'Strumenti' },
    { path: '/guida', label: 'Guida' },
    { path: '/about', label: 'Info' },
  ];

  const location = useLocation();

  return (
    <nav style={{
      width: 220,
      minWidth: 220,
      background: 'var(--bg-secondary)',
      borderRight: '1px solid var(--border)',
      padding: '8px 0',
      overflowY: 'auto',
    }}>
      {items.map((item) => (
        <div
          key={item.path}
          onClick={() => onNavigate(item.path)}
          style={{
            padding: '8px 16px',
            cursor: 'pointer',
            background: location.pathname === item.path ? 'var(--bg-selected)' : 'transparent',
            color: location.pathname === item.path ? 'var(--text-primary)' : 'var(--text-secondary)',
          }}
        >
          {item.label}
        </div>
      ))}
    </nav>
  );
}

function AppShell() {
  const navigate = useNavigate();

  return (
    <div style={{ display: 'flex', height: '100vh' }}>
      <Navigator onNavigate={navigate} />
      <main style={{ flex: 1, overflow: 'auto', padding: 16 }}>
        <Routes>
          <Route path="/" element={<StartPage />} />
          <Route path="/archive" element={<ArchiveEmailPage />} />
          <Route path="/browser" element={<BrowserPage />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/admin" element={<AdminPage />} />
          <Route path="/guida" element={<GuidaPage />} />
          <Route path="/about" element={<AboutPage />} />
        </Routes>
      </main>
    </div>
  );
}

export function App(): React.ReactElement {
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    // Load saved theme
    window.api.invoke('settings:get', 'theme').then((saved) => {
      if (saved === 'light' || saved === 'dark') {
        setTheme(saved);
        document.documentElement.setAttribute('data-theme', saved);
      }
    });
  }, []);

  useEffect(() => {
    const handleKeydown = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.key === 't') {
        e.preventDefault();
        setTheme((prev) => {
          const next = prev === 'dark' ? 'light' : 'dark';
          document.documentElement.setAttribute('data-theme', next);
          window.api.invoke('settings:set', 'theme', next);
          return next;
        });
      }
    };
    window.addEventListener('keydown', handleKeydown);
    return () => window.removeEventListener('keydown', handleKeydown);
  }, []);

  return (
    <HashRouter>
      <AppShell />
    </HashRouter>
  );
}
```

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/src/renderer/
git commit -m "feat: add theme system, IPC hooks, and app layout shell with routing"
```

---

### Task 16: StartPage

**Files:**
- Create: `mailstore-electron/src/renderer/pages/StartPage.tsx`
- Modify: `mailstore-electron/src/renderer/App.tsx` — replace placeholder import

- [ ] **Step 1: Implement StartPage**

```tsx
// mailstore-electron/src/renderer/pages/StartPage.tsx
import React from 'react';
import { useNavigate } from 'react-router-dom';

const tiles = [
  { path: '/archive', label: 'Archivia Email', icon: '📥', description: 'Aggiungi account e sincronizza' },
  { path: '/browser', label: 'Sfoglia Archivio', icon: '📂', description: 'Esplora cartelle e messaggi' },
  { path: '/search', label: 'Cerca', icon: '🔍', description: 'Ricerca full-text nell\'archivio' },
  { path: '/admin', label: 'Strumenti', icon: '⚙️', description: 'Manutenzione e sicurezza' },
  { path: '/guida', label: 'Guida', icon: '📖', description: 'Guida utente' },
  { path: '/about', label: 'Info', icon: 'ℹ️', description: 'Informazioni sull\'app' },
];

export function StartPage(): React.ReactElement {
  const navigate = useNavigate();

  return (
    <div>
      <h1 style={{ marginBottom: 24 }}>MailStore Linux</h1>
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))',
        gap: 16,
      }}>
        {tiles.map((tile) => (
          <div
            key={tile.path}
            onClick={() => navigate(tile.path)}
            style={{
              padding: 20,
              background: 'var(--bg-secondary)',
              border: '1px solid var(--border)',
              borderRadius: 8,
              cursor: 'pointer',
              textAlign: 'center',
            }}
          >
            <div style={{ fontSize: 32, marginBottom: 8 }}>{tile.icon}</div>
            <div style={{ fontWeight: 600, marginBottom: 4 }}>{tile.label}</div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{tile.description}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Update App.tsx to use real StartPage**

Replace the placeholder `function StartPage()` in App.tsx with:
```tsx
import { StartPage } from './pages/StartPage';
```

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/renderer/pages/StartPage.tsx mailstore-electron/src/renderer/App.tsx
git commit -m "feat: add StartPage with dashboard tiles"
```

---

### Task 17: ProviderCard + AccountWizard + ArchiveEmailPage

**Files:**
- Create: `mailstore-electron/src/renderer/components/ProviderCard.tsx`
- Create: `mailstore-electron/src/renderer/components/AccountWizard.tsx`
- Create: `mailstore-electron/src/renderer/pages/ArchiveEmailPage.tsx`

- [ ] **Step 1: Implement ProviderCard**

```tsx
// mailstore-electron/src/renderer/components/ProviderCard.tsx
import React from 'react';
import type { Provider } from '@shared/types';

interface Props {
  provider: Provider;
  onClick: () => void;
}

export function ProviderCard({ provider, onClick }: Props): React.ReactElement {
  return (
    <div
      onClick={onClick}
      style={{
        padding: 16,
        background: 'var(--bg-secondary)',
        border: '1px solid var(--border)',
        borderRadius: 8,
        borderTop: `4px solid ${provider.brandColor ?? 'var(--accent)'}`,
        cursor: 'pointer',
        textAlign: 'center',
        minWidth: 140,
      }}
    >
      <div style={{ fontWeight: 600, fontSize: 15 }}>{provider.displayName}</div>
      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>
        {provider.authType === 'app_password' ? 'App Password' : 'Password'}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Implement AccountWizard**

```tsx
// mailstore-electron/src/renderer/components/AccountWizard.tsx
import React, { useState, useEffect } from 'react';
import type { Provider } from '@shared/types';
import { useIpcMutation } from '../hooks/useIpc';

interface Props {
  provider: Provider;
  editAccountId?: number;
  onClose: () => void;
  onSaved: () => void;
}

export function AccountWizard({ provider, editAccountId, onClose, onSaved }: Props): React.ReactElement {
  const [displayName, setDisplayName] = useState(provider.displayName);
  const [host, setHost] = useState(provider.imapHost ?? '');
  const [port, setPort] = useState(provider.imapPort);
  const [useSsl, setUseSsl] = useState(provider.useSsl);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);

  const { mutate: createAccount } = useIpcMutation('accounts:create');
  const { mutate: updateAccount } = useIpcMutation('accounts:update');

  useEffect(() => {
    if (editAccountId) {
      window.api.invoke('accounts:get', editAccountId).then((account: any) => {
        if (account) {
          setDisplayName(account.display_name);
          setHost(account.host);
          setPort(account.port);
          setUseSsl(!!account.use_ssl);
          setUsername(account.username);
        }
      });
    }
  }, [editAccountId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      if (editAccountId) {
        await updateAccount(editAccountId, { displayName, host, port, useSsl, username });
      } else {
        await createAccount({
          providerId: provider.id,
          displayName,
          host: provider.imapHost ?? host,
          port,
          useSsl,
          username,
          password,
        });
      }
      onSaved();
    } catch (err: unknown) {
      setError(String(err));
    }
  };

  return (
    <div style={{
      position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)',
      display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000,
    }}>
      <div style={{
        background: 'var(--bg-primary)', borderRadius: 8, padding: 24,
        width: 420, maxHeight: '80vh', overflow: 'auto',
        border: '1px solid var(--border)',
      }}>
        <div style={{
          background: provider.brandColor ?? 'var(--accent)',
          margin: '-24px -24px 16px', padding: 16, borderRadius: '8px 8px 0 0',
          color: '#fff', fontWeight: 600, fontSize: 16,
        }}>
          {editAccountId ? 'Modifica' : 'Nuovo'} Account — {provider.displayName}
        </div>

        <form onSubmit={handleSubmit}>
          <label style={{ display: 'block', marginBottom: 12 }}>
            <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Nome visualizzato</span>
            <input value={displayName} onChange={(e) => setDisplayName(e.target.value)}
              style={{ width: '100%', padding: 8, marginTop: 4, background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text-primary)' }} />
          </label>

          {!provider.imapHost && (
            <label style={{ display: 'block', marginBottom: 12 }}>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Server IMAP</span>
              <input value={host} onChange={(e) => setHost(e.target.value)} required
                style={{ width: '100%', padding: 8, marginTop: 4, background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text-primary)' }} />
            </label>
          )}

          <label style={{ display: 'block', marginBottom: 12 }}>
            <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              {provider.authType === 'app_password' ? 'Email' : 'Username'}
            </span>
            <input value={username} onChange={(e) => setUsername(e.target.value)} required
              style={{ width: '100%', padding: 8, marginTop: 4, background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text-primary)' }} />
          </label>

          {!editAccountId && (
            <label style={{ display: 'block', marginBottom: 12 }}>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                {provider.authType === 'app_password' ? 'App Password' : 'Password'}
              </span>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required
                style={{ width: '100%', padding: 8, marginTop: 4, background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text-primary)' }} />
            </label>
          )}

          {error && <div style={{ color: 'var(--danger)', marginBottom: 12, fontSize: 13 }}>{error}</div>}

          <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
            <button type="button" className="btn" onClick={onClose}>Annulla</button>
            <button type="submit" className="btn btn-primary">
              {editAccountId ? 'Salva' : 'Aggiungi'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Implement ArchiveEmailPage**

```tsx
// mailstore-electron/src/renderer/pages/ArchiveEmailPage.tsx
import React, { useState, useCallback } from 'react';
import { useIpc, useIpcMutation } from '../hooks/useIpc';
import { ProviderCard } from '../components/ProviderCard';
import { AccountWizard } from '../components/AccountWizard';
import type { Provider, Account, SyncStats, SyncProgress } from '@shared/types';
import { useIpcEvent } from '../hooks/useIpc';

export function ArchiveEmailPage(): React.ReactElement {
  const { data: providers } = useIpc<Provider[]>('providers:list');
  const { data: accounts, refetch: refetchAccounts } = useIpc<Account[]>('accounts:list');
  const { mutate: deleteAccount } = useIpcMutation('accounts:delete');
  const { mutate: startSync } = useIpcMutation<SyncStats>('sync:start');
  const { mutate: cancelSync } = useIpcMutation('sync:cancel');

  const [wizardProvider, setWizardProvider] = useState<Provider | null>(null);
  const [editAccountId, setEditAccountId] = useState<number | undefined>();
  const [syncing, setSyncing] = useState(false);
  const [syncProgress, setSyncProgress] = useState<SyncProgress | null>(null);

  useIpcEvent<SyncProgress>('sync:progress', useCallback((progress) => {
    setSyncProgress(progress);
  }, []));

  const handleSync = async (accountId: number) => {
    setSyncing(true);
    try {
      await startSync(accountId);
    } finally {
      setSyncing(false);
      setSyncProgress(null);
      refetchAccounts();
    }
  };

  const handleDelete = async (accountId: number) => {
    if (!confirm('Eliminare questo account?')) return;
    await deleteAccount(accountId);
    refetchAccounts();
  };

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Archivia Email</h2>

      {/* Provider cards */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginBottom: 24 }}>
        {(providers ?? []).map((p) => (
          <ProviderCard key={p.id} provider={p} onClick={() => { setWizardProvider(p); setEditAccountId(undefined); }} />
        ))}
      </div>

      {/* Accounts table */}
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr style={{ borderBottom: '1px solid var(--border)', textAlign: 'left' }}>
            <th style={{ padding: 8 }}>Account</th>
            <th style={{ padding: 8 }}>Provider</th>
            <th style={{ padding: 8 }}>Username</th>
            <th style={{ padding: 8 }}>Ultima sincronizzazione</th>
            <th style={{ padding: 8 }}>Azioni</th>
          </tr>
        </thead>
        <tbody>
          {(accounts ?? []).map((a: any) => (
            <tr key={a.id} style={{ borderBottom: '1px solid var(--border)' }}>
              <td style={{ padding: 8 }}>{a.display_name}</td>
              <td style={{ padding: 8 }}>{a.provider_id}</td>
              <td style={{ padding: 8 }}>{a.username}</td>
              <td style={{ padding: 8 }}>
                {a.last_sync_at ? new Date(a.last_sync_at * 1000).toLocaleString('it-IT') : 'Mai'}
              </td>
              <td style={{ padding: 8, display: 'flex', gap: 4 }}>
                <button className="btn" onClick={() => handleSync(a.id)} disabled={syncing}>
                  {syncing ? 'Sincronizzando...' : 'Sincronizza'}
                </button>
                <button className="btn" onClick={() => {
                  const provider = (providers ?? []).find((p) => p.id === a.provider_id);
                  if (provider) { setWizardProvider(provider); setEditAccountId(a.id); }
                }}>Modifica</button>
                <button className="btn btn-danger" onClick={() => handleDelete(a.id)}>Elimina</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Sync progress */}
      {syncing && syncProgress && (
        <div style={{ marginTop: 16, padding: 12, background: 'var(--bg-secondary)', borderRadius: 4 }}>
          <div>Cartella: {syncProgress.folderPath}</div>
          <div>Progresso: {syncProgress.current} / {syncProgress.total}</div>
          <progress value={syncProgress.current} max={syncProgress.total} style={{ width: '100%', marginTop: 8 }} />
          <button className="btn" onClick={() => cancelSync()} style={{ marginTop: 8 }}>Annulla</button>
        </div>
      )}

      {/* Wizard dialog */}
      {wizardProvider && (
        <AccountWizard
          provider={wizardProvider}
          editAccountId={editAccountId}
          onClose={() => setWizardProvider(null)}
          onSaved={() => { setWizardProvider(null); refetchAccounts(); }}
        />
      )}
    </div>
  );
}
```

- [ ] **Step 4: Update App.tsx to use real ArchiveEmailPage**

Replace the placeholder with:
```tsx
import { ArchiveEmailPage } from './pages/ArchiveEmailPage';
```

- [ ] **Step 5: Commit**

```bash
git add mailstore-electron/src/renderer/
git commit -m "feat: add ArchiveEmailPage with ProviderCard grid and AccountWizard"
```

---

### Task 18: MessagePreview + MessageList + FolderTree + BrowserPage

**Files:**
- Create: `mailstore-electron/src/renderer/components/FolderTree.tsx`
- Create: `mailstore-electron/src/renderer/components/MessageList.tsx`
- Create: `mailstore-electron/src/renderer/components/MessagePreview.tsx`
- Create: `mailstore-electron/src/renderer/pages/BrowserPage.tsx`

- [ ] **Step 1: Implement FolderTree**

```tsx
// mailstore-electron/src/renderer/components/FolderTree.tsx
import React from 'react';
import type { Folder, Account } from '@shared/types';
import { useIpc } from '../hooks/useIpc';

interface Props {
  accounts: Account[];
  selectedFolderId: number | null;
  onSelectFolder: (folderId: number) => void;
  onDeleteFolderContents?: (folderId: number) => void;
}

function AccountNode({ account, selectedFolderId, onSelectFolder, onDeleteFolderContents }: {
  account: Account;
  selectedFolderId: number | null;
  onSelectFolder: (folderId: number) => void;
  onDeleteFolderContents?: (folderId: number) => void;
}) {
  const { data: folders } = useIpc<Folder[]>('folders:list', account.id);

  return (
    <div>
      <div style={{ padding: '4px 8px', fontWeight: 600, fontSize: 13 }}>{account.displayName || account.username}</div>
      {(folders ?? []).map((f: any) => (
        <div
          key={f.id}
          onClick={() => onSelectFolder(f.id)}
          onContextMenu={(e) => {
            e.preventDefault();
            if (onDeleteFolderContents && confirm(`Eliminare tutti i messaggi in "${f.path}"?`)) {
              onDeleteFolderContents(f.id);
            }
          }}
          style={{
            padding: '3px 8px 3px 24px',
            cursor: 'pointer',
            fontSize: 13,
            background: f.id === selectedFolderId ? 'var(--bg-selected)' : 'transparent',
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
          }}
        >
          {f.path}
        </div>
      ))}
    </div>
  );
}

export function FolderTree({ accounts, selectedFolderId, onSelectFolder, onDeleteFolderContents }: Props): React.ReactElement {
  return (
    <div style={{ overflowY: 'auto', height: '100%' }}>
      {accounts.map((a: any) => (
        <AccountNode
          key={a.id}
          account={a}
          selectedFolderId={selectedFolderId}
          onSelectFolder={onSelectFolder}
          onDeleteFolderContents={onDeleteFolderContents}
        />
      ))}
    </div>
  );
}
```

- [ ] **Step 2: Implement MessageList**

```tsx
// mailstore-electron/src/renderer/components/MessageList.tsx
import React from 'react';
import type { Placement } from '@shared/types';

interface Props {
  placements: Placement[];
  selectedMessageId: number | null;
  onSelectMessage: (messageId: number) => void;
}

function formatDate(ts: number | null): string {
  if (!ts) return '';
  return new Date(ts * 1000).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' });
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function MessageList({ placements, selectedMessageId, onSelectMessage }: Props): React.ReactElement {
  return (
    <div style={{ overflowY: 'auto', height: '100%' }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
        <thead>
          <tr style={{ borderBottom: '1px solid var(--border)', position: 'sticky', top: 0, background: 'var(--bg-primary)' }}>
            <th style={{ padding: '6px 8px', textAlign: 'left' }}>Da</th>
            <th style={{ padding: '6px 8px', textAlign: 'left' }}>Oggetto</th>
            <th style={{ padding: '6px 8px', textAlign: 'left', width: 130 }}>Data</th>
            <th style={{ padding: '6px 8px', textAlign: 'right', width: 70 }}>Dim.</th>
          </tr>
        </thead>
        <tbody>
          {placements.map((p: any) => (
            <tr
              key={p.id}
              onClick={() => onSelectMessage(p.message_id)}
              style={{
                cursor: 'pointer',
                borderBottom: '1px solid var(--border)',
                background: p.message_id === selectedMessageId ? 'var(--bg-selected)' : 'transparent',
              }}
            >
              <td style={{ padding: '4px 8px', maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {p.from_addr ?? ''}
              </td>
              <td style={{ padding: '4px 8px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {p.has_attachments ? '📎 ' : ''}{p.subject ?? '(senza oggetto)'}
              </td>
              <td style={{ padding: '4px 8px' }}>{formatDate(p.date_sent)}</td>
              <td style={{ padding: '4px 8px', textAlign: 'right' }}>{formatSize(p.size_bytes)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
```

- [ ] **Step 3: Implement MessagePreview**

```tsx
// mailstore-electron/src/renderer/components/MessagePreview.tsx
import React, { useEffect, useState, useRef } from 'react';

interface MessageContent {
  bodyText: string;
  bodyHtml: string | null;
  attachments: Array<{ filename: string; contentType: string }>;
}

interface Props {
  messageId: number | null;
}

export function MessagePreview({ messageId }: Props): React.ReactElement {
  const [content, setContent] = useState<MessageContent | null>(null);
  const [message, setMessage] = useState<any>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);

  useEffect(() => {
    if (!messageId) {
      setContent(null);
      setMessage(null);
      return;
    }
    window.api.invoke('messages:get', messageId).then((msg: any) => setMessage(msg));
    window.api.invoke('messages:get-content', messageId).then((c: any) => setContent(c));
  }, [messageId]);

  useEffect(() => {
    if (!iframeRef.current || !content) return;
    const doc = iframeRef.current.contentDocument;
    if (!doc) return;

    if (content.bodyHtml) {
      doc.open();
      doc.write(content.bodyHtml);
      doc.close();
    } else {
      doc.open();
      doc.write(`<pre style="white-space:pre-wrap;font-family:sans-serif;font-size:14px;">${escapeHtml(content.bodyText)}</pre>`);
      doc.close();
    }

    // Intercept link clicks
    doc.addEventListener('click', (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      const anchor = target.closest('a');
      if (anchor?.href) {
        e.preventDefault();
        window.api.invoke('app:open-external', anchor.href);
      }
    });
  }, [content]);

  const handleOpenAttachment = (filename: string) => {
    if (messageId) {
      window.api.invoke('app:open-attachment', messageId, filename);
    }
  };

  if (!messageId || !message) {
    return <div style={{ padding: 16, color: 'var(--text-muted)' }}>Seleziona un messaggio</div>;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      {/* Headers */}
      <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border)', fontSize: 13 }}>
        <div><strong>Da:</strong> {message.from_addr}</div>
        <div><strong>A:</strong> {JSON.parse(message.to_addrs || '[]').join(', ')}</div>
        {message.cc_addrs && JSON.parse(message.cc_addrs).length > 0 && (
          <div><strong>Cc:</strong> {JSON.parse(message.cc_addrs).join(', ')}</div>
        )}
        <div><strong>Oggetto:</strong> {message.subject ?? '(senza oggetto)'}</div>
        <div><strong>Data:</strong> {message.date_sent ? new Date(message.date_sent * 1000).toLocaleString('it-IT') : ''}</div>
      </div>

      {/* Body */}
      <iframe
        ref={iframeRef}
        sandbox="allow-same-origin"
        style={{ flex: 1, border: 'none', background: '#fff' }}
      />

      {/* Attachments */}
      {content && content.attachments.length > 0 && (
        <div style={{ padding: '8px 12px', borderTop: '1px solid var(--border)', fontSize: 13 }}>
          <strong>Allegati:</strong>
          {content.attachments.map((att) => (
            <span
              key={att.filename}
              onClick={() => handleOpenAttachment(att.filename)}
              style={{ marginLeft: 8, color: 'var(--accent)', cursor: 'pointer', textDecoration: 'underline' }}
            >
              {att.filename}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function escapeHtml(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
```

- [ ] **Step 4: Implement BrowserPage**

```tsx
// mailstore-electron/src/renderer/pages/BrowserPage.tsx
import React, { useState } from 'react';
import { useIpc, useIpcMutation } from '../hooks/useIpc';
import { FolderTree } from '../components/FolderTree';
import { MessageList } from '../components/MessageList';
import { MessagePreview } from '../components/MessagePreview';
import type { Account, Placement } from '@shared/types';

export function BrowserPage(): React.ReactElement {
  const { data: accounts } = useIpc<Account[]>('accounts:list');
  const [selectedFolderId, setSelectedFolderId] = useState<number | null>(null);
  const [selectedMessageId, setSelectedMessageId] = useState<number | null>(null);

  const { data: placements, refetch: refetchPlacements } = useIpc<Placement[]>(
    'messages:list-by-folder',
    selectedFolderId ?? -1,
  );

  const { mutate: deleteFolderContents } = useIpcMutation<number>('messages:delete-folder');

  const handleDeleteFolder = async (folderId: number) => {
    await deleteFolderContents(folderId);
    refetchPlacements();
  };

  return (
    <div style={{ display: 'flex', height: 'calc(100vh - 48px)', gap: 0 }}>
      {/* Folder tree */}
      <div style={{ width: 240, minWidth: 180, borderRight: '1px solid var(--border)' }}>
        <FolderTree
          accounts={(accounts ?? []) as any}
          selectedFolderId={selectedFolderId}
          onSelectFolder={(id) => { setSelectedFolderId(id); setSelectedMessageId(null); }}
          onDeleteFolderContents={handleDeleteFolder}
        />
      </div>

      {/* Message list */}
      <div style={{ width: 400, minWidth: 250, borderRight: '1px solid var(--border)' }}>
        {selectedFolderId ? (
          <MessageList
            placements={(placements ?? []) as any}
            selectedMessageId={selectedMessageId}
            onSelectMessage={setSelectedMessageId}
          />
        ) : (
          <div style={{ padding: 16, color: 'var(--text-muted)' }}>Seleziona una cartella</div>
        )}
      </div>

      {/* Message preview */}
      <div style={{ flex: 1, minWidth: 300 }}>
        <MessagePreview messageId={selectedMessageId} />
      </div>
    </div>
  );
}
```

- [ ] **Step 5: Update App.tsx to use real BrowserPage**

Replace the placeholder with:
```tsx
import { BrowserPage } from './pages/BrowserPage';
```

- [ ] **Step 6: Commit**

```bash
git add mailstore-electron/src/renderer/
git commit -m "feat: add BrowserPage with 3-pane layout (FolderTree + MessageList + MessagePreview)"
```

---

### Task 19: SearchPage

**Files:**
- Create: `mailstore-electron/src/renderer/pages/SearchPage.tsx`

- [ ] **Step 1: Implement SearchPage**

```tsx
// mailstore-electron/src/renderer/pages/SearchPage.tsx
import React, { useState } from 'react';
import { useIpcMutation } from '../hooks/useIpc';
import { MessagePreview } from '../components/MessagePreview';
import type { Message } from '@shared/types';

export function SearchPage(): React.ReactElement {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<Message[]>([]);
  const [selectedMessageId, setSelectedMessageId] = useState<number | null>(null);
  const { mutate: search, loading } = useIpcMutation<Message[]>('search:query');

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    const res = await search(query.trim());
    setResults(res);
    setSelectedMessageId(null);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 48px)' }}>
      {/* Search form */}
      <form onSubmit={handleSearch} style={{ padding: '12px 0', display: 'flex', gap: 8 }}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Cerca nell'archivio... (es. riunione AND mario)"
          style={{
            flex: 1, padding: 8, background: 'var(--bg-secondary)',
            border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text-primary)',
          }}
        />
        <button type="submit" className="btn btn-primary" disabled={loading}>
          {loading ? 'Cercando...' : 'Cerca'}
        </button>
      </form>

      <div style={{ display: 'flex', flex: 1, gap: 0 }}>
        {/* Results list */}
        <div style={{ width: 450, minWidth: 300, borderRight: '1px solid var(--border)', overflowY: 'auto' }}>
          {results.length === 0 ? (
            <div style={{ padding: 16, color: 'var(--text-muted)' }}>
              {query ? 'Nessun risultato' : 'Inserisci un termine di ricerca'}
            </div>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
              <tbody>
                {results.map((msg: any) => (
                  <tr
                    key={msg.id}
                    onClick={() => setSelectedMessageId(msg.id)}
                    style={{
                      cursor: 'pointer',
                      borderBottom: '1px solid var(--border)',
                      background: msg.id === selectedMessageId ? 'var(--bg-selected)' : 'transparent',
                    }}
                  >
                    <td style={{ padding: '6px 8px' }}>
                      <div style={{ fontWeight: 500 }}>{msg.subject ?? '(senza oggetto)'}</div>
                      <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                        {msg.from_addr} — {msg.date_sent ? new Date(msg.date_sent * 1000).toLocaleDateString('it-IT') : ''}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        {/* Preview */}
        <div style={{ flex: 1, minWidth: 300 }}>
          <MessagePreview messageId={selectedMessageId} />
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Update App.tsx**

Replace the placeholder with:
```tsx
import { SearchPage } from './pages/SearchPage';
```

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/renderer/pages/SearchPage.tsx mailstore-electron/src/renderer/App.tsx
git commit -m "feat: add SearchPage with FTS query and results preview"
```

---

### Task 20: AdminPage

**Files:**
- Create: `mailstore-electron/src/renderer/pages/AdminPage.tsx`

- [ ] **Step 1: Implement AdminPage**

```tsx
// mailstore-electron/src/renderer/pages/AdminPage.tsx
import React, { useState } from 'react';
import { useIpc, useIpcMutation } from '../hooks/useIpc';
import type { ArchiveStats } from '@shared/types';

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function AdminPage(): React.ReactElement {
  const { data: stats, refetch: refetchStats } = useIpc<ArchiveStats>('archive:stats');
  const { data: isEncrypted, refetch: refetchEncrypted } = useIpc<boolean>('credentials:is-encrypted');

  const { mutate: integrityCheck } = useIpcMutation<string[]>('archive:integrity-check');
  const { mutate: vacuum } = useIpcMutation('archive:vacuum');
  const { mutate: rebuildFts } = useIpcMutation('archive:rebuild-fts');
  const { mutate: setMaster } = useIpcMutation('credentials:set-master');
  const { mutate: changeMaster } = useIpcMutation('credentials:change-master');
  const { mutate: removeMaster } = useIpcMutation('credentials:remove-master');

  const [status, setStatus] = useState<string | null>(null);

  const handleIntegrity = async () => {
    setStatus('Verifica in corso...');
    const result = await integrityCheck();
    setStatus(result.every((r) => r === 'ok') ? 'Database integro' : `Problemi: ${result.join(', ')}`);
  };

  const handleVacuum = async () => {
    setStatus('Compattazione in corso...');
    await vacuum();
    setStatus('Compattazione completata');
    refetchStats();
  };

  const handleRebuildFts = async () => {
    setStatus('Ricostruzione indice in corso...');
    await rebuildFts();
    setStatus('Indice ricostruito');
  };

  const handleSetMaster = async () => {
    const pw = prompt('Nuova master password:');
    if (!pw) return;
    const confirm = prompt('Conferma master password:');
    if (pw !== confirm) { alert('Le password non coincidono'); return; }
    await setMaster(pw);
    refetchEncrypted();
  };

  const handleChangeMaster = async () => {
    const old = prompt('Master password attuale:');
    if (!old) return;
    const pw = prompt('Nuova master password:');
    if (!pw) return;
    await changeMaster(old, pw);
    alert('Master password cambiata');
  };

  const handleRemoveMaster = async () => {
    const pw = prompt('Master password attuale:');
    if (!pw) return;
    await removeMaster(pw);
    refetchEncrypted();
  };

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Strumenti di Amministrazione</h2>

      {/* Stats */}
      {stats && (
        <div style={{ marginBottom: 24, padding: 16, background: 'var(--bg-secondary)', borderRadius: 8 }}>
          <h3 style={{ marginBottom: 8 }}>Statistiche Archivio</h3>
          <div>Account: {stats.totalAccounts}</div>
          <div>Cartelle: {stats.totalFolders}</div>
          <div>Messaggi: {stats.totalMessages}</div>
          <div>Posizionamenti: {stats.totalPlacements}</div>
          <div>Database: {formatBytes(stats.dbSizeBytes)}</div>
          <div>Blobs: {formatBytes(stats.blobsSizeBytes)}</div>
        </div>
      )}

      {/* Maintenance */}
      <div style={{ marginBottom: 24 }}>
        <h3 style={{ marginBottom: 8 }}>Manutenzione</h3>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button className="btn" onClick={handleIntegrity}>Verifica Integrità</button>
          <button className="btn" onClick={handleVacuum}>Compatta Database</button>
          <button className="btn" onClick={handleRebuildFts}>Ricostruisci Indice</button>
        </div>
        {status && <div style={{ marginTop: 8, fontSize: 13 }}>{status}</div>}
      </div>

      {/* Security */}
      <div>
        <h3 style={{ marginBottom: 8 }}>Sicurezza</h3>
        <div style={{ marginBottom: 8 }}>
          Stato: {isEncrypted ? '🔒 Credenziali crittografate' : '🔓 Credenziali in chiaro'}
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {!isEncrypted && <button className="btn btn-primary" onClick={handleSetMaster}>Imposta Master Password</button>}
          {isEncrypted && <button className="btn" onClick={handleChangeMaster}>Cambia Master Password</button>}
          {isEncrypted && <button className="btn btn-danger" onClick={handleRemoveMaster}>Rimuovi Master Password</button>}
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Update App.tsx**

Replace the placeholder with:
```tsx
import { AdminPage } from './pages/AdminPage';
```

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/renderer/pages/AdminPage.tsx mailstore-electron/src/renderer/App.tsx
git commit -m "feat: add AdminPage with stats, maintenance, and security controls"
```

---

### Task 21: GuidaPage + AboutPage

**Files:**
- Create: `mailstore-electron/src/renderer/pages/GuidaPage.tsx`
- Create: `mailstore-electron/src/renderer/pages/AboutPage.tsx`

- [ ] **Step 1: Implement GuidaPage**

```tsx
// mailstore-electron/src/renderer/pages/GuidaPage.tsx
import React, { useEffect, useState } from 'react';

export function GuidaPage(): React.ReactElement {
  const [html, setHtml] = useState('');

  useEffect(() => {
    // The guide markdown will be bundled as a static asset
    // For now, load via IPC from resources
    import('marked').then(({ marked }) => {
      fetch('./GUIDA.md')
        .then((r) => r.text())
        .then((md) => setHtml(marked(md) as string))
        .catch(() => setHtml('<p>Guida non disponibile</p>'));
    });
  }, []);

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Guida Utente</h2>
      <div
        style={{
          padding: 16,
          background: 'var(--bg-secondary)',
          borderRadius: 8,
          lineHeight: 1.6,
        }}
        dangerouslySetInnerHTML={{ __html: html }}
      />
    </div>
  );
}
```

- [ ] **Step 2: Implement AboutPage**

```tsx
// mailstore-electron/src/renderer/pages/AboutPage.tsx
import React from 'react';

export function AboutPage(): React.ReactElement {
  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>Info</h2>
      <div style={{ padding: 16, background: 'var(--bg-secondary)', borderRadius: 8 }}>
        <h3>MailStore Linux</h3>
        <p style={{ marginTop: 8 }}>Versione 1.0.0</p>
        <p style={{ marginTop: 8, color: 'var(--text-secondary)' }}>
          Archiviatore email portatile per Linux. Sincronizza e conserva le tue email
          in un archivio locale, cercabile e sicuro.
        </p>
        <p style={{ marginTop: 16, fontSize: 12, color: 'var(--text-muted)' }}>
          Licenza: GPL-3.0-or-later
        </p>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Update App.tsx**

Replace the placeholders with:
```tsx
import { GuidaPage } from './pages/GuidaPage';
import { AboutPage } from './pages/AboutPage';
```

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/src/renderer/pages/GuidaPage.tsx mailstore-electron/src/renderer/pages/AboutPage.tsx mailstore-electron/src/renderer/App.tsx
git commit -m "feat: add GuidaPage and AboutPage"
```

---

### Task 22: MasterPasswordDialogs (unlock on startup)

**Files:**
- Create: `mailstore-electron/src/renderer/components/MasterPasswordDialogs.tsx`
- Modify: `mailstore-electron/src/renderer/App.tsx`

- [ ] **Step 1: Implement UnlockDialog**

```tsx
// mailstore-electron/src/renderer/components/MasterPasswordDialogs.tsx
import React, { useState } from 'react';
import { useIpcMutation } from '../hooks/useIpc';

interface Props {
  onUnlocked: () => void;
}

export function UnlockDialog({ onUnlocked }: Props): React.ReactElement {
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const { mutate: unlock } = useIpcMutation<boolean>('credentials:unlock');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const ok = await unlock(password);
    if (ok) {
      onUnlocked();
    } else {
      setError('Password errata');
      setPassword('');
    }
  };

  return (
    <div style={{
      position: 'fixed', inset: 0,
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: 'var(--bg-primary)', zIndex: 2000,
    }}>
      <div style={{
        padding: 32, background: 'var(--bg-secondary)', borderRadius: 12,
        border: '1px solid var(--border)', width: 360, textAlign: 'center',
      }}>
        <div style={{ fontSize: 32, marginBottom: 16 }}>🔒</div>
        <h2 style={{ marginBottom: 16 }}>MailStore Linux</h2>
        <p style={{ marginBottom: 16, color: 'var(--text-secondary)', fontSize: 13 }}>
          Inserisci la master password per sbloccare le credenziali
        </p>
        <form onSubmit={handleSubmit}>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Master password"
            autoFocus
            style={{
              width: '100%', padding: 10, marginBottom: 12,
              background: 'var(--bg-primary)', border: '1px solid var(--border)',
              borderRadius: 4, color: 'var(--text-primary)', fontSize: 14,
            }}
          />
          {error && <div style={{ color: 'var(--danger)', marginBottom: 12, fontSize: 13 }}>{error}</div>}
          <button type="submit" className="btn btn-primary" style={{ width: '100%', padding: 10 }}>
            Sblocca
          </button>
        </form>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Integrate unlock flow into App.tsx**

Add to App.tsx before the router:

```tsx
import { UnlockDialog } from './components/MasterPasswordDialogs';

// Inside App component:
const [locked, setLocked] = useState(true);
const [checking, setChecking] = useState(true);

useEffect(() => {
  window.api.invoke('credentials:is-encrypted').then((encrypted) => {
    if (!encrypted) setLocked(false);
    setChecking(false);
  });
}, []);

if (checking) return <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>Caricamento...</div>;
if (locked) return <UnlockDialog onUnlocked={() => setLocked(false)} />;
```

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/src/renderer/components/MasterPasswordDialogs.tsx mailstore-electron/src/renderer/App.tsx
git commit -m "feat: add unlock dialog for encrypted credential vault"
```

---

## Phase 7: Packaging and Final Integration

### Task 23: Vitest config

**Files:**
- Create: `mailstore-electron/vitest.config.ts`

- [ ] **Step 1: Create vitest config**

```typescript
// mailstore-electron/vitest.config.ts
import { defineConfig } from 'vitest/config';
import path from 'path';

export default defineConfig({
  test: {
    globals: true,
    environment: 'node',
    include: ['tests/**/*.test.ts', 'tests/**/*.test.tsx'],
    exclude: ['tests/ui/**'],
  },
  resolve: {
    alias: {
      '@shared': path.resolve(__dirname, 'src/shared'),
    },
  },
});
```

- [ ] **Step 2: Run full test suite**

Run: `cd mailstore-electron && npx vitest run`
Expected: all tests PASS

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/vitest.config.ts
git commit -m "feat: add Vitest configuration"
```

---

### Task 24: Copy resources and finalize packaging

**Files:**
- Modify: `mailstore-electron/electron-builder.yml`
- Copy: `mailstore/resources/GUIDA.md` → `mailstore-electron/resources/GUIDA.md`

- [ ] **Step 1: Copy user guide**

```bash
mkdir -p mailstore-electron/resources
cp mailstore/resources/GUIDA.md mailstore-electron/resources/GUIDA.md
```

- [ ] **Step 2: Copy provider docs**

```bash
cp -r docs/providers mailstore-electron/resources/providers 2>/dev/null || true
```

- [ ] **Step 3: Verify build compiles**

Run: `cd mailstore-electron && npx tsc -p tsconfig.main.json --noEmit`
Expected: no errors

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/resources/
git commit -m "feat: add user guide and provider docs to resources"
```

---

### Task 25: ESLint import boundary rules

**Files:**
- Modify: `mailstore-electron/.eslintrc.cjs`

- [ ] **Step 1: Add import boundary rules**

The `.eslintrc.cjs` from Task 1 already includes basic boundary rules. Verify they work:

Run: `cd mailstore-electron && npx eslint src/ --max-warnings 0`
Expected: no errors (or only fixable style warnings)

- [ ] **Step 2: Fix any lint issues**

Run: `cd mailstore-electron && npx eslint src/ --fix`

- [ ] **Step 3: Commit**

```bash
git add mailstore-electron/
git commit -m "chore: verify and fix ESLint import boundary rules"
```

---

### Task 26: Build AppImage

- [ ] **Step 1: Build the project**

```bash
cd mailstore-electron && npm run build:main && npm run build:renderer
```

Expected: no errors, `dist/` directory created

- [ ] **Step 2: Package as AppImage**

```bash
cd mailstore-electron && npx electron-builder --linux AppImage
```

Expected: AppImage created in `release/` directory

- [ ] **Step 3: Verify AppImage runs**

```bash
chmod +x release/*.AppImage && ./release/*.AppImage
```

Expected: app window opens with the Start page

- [ ] **Step 4: Commit**

```bash
git add mailstore-electron/
git commit -m "chore: verify AppImage build and packaging"
```

---

## Summary

| Phase | Tasks | What it produces |
|-------|-------|------------------|
| 1 — Scaffold | Tasks 1-2 | Buildable Electron project with shared types |
| 2 — Storage | Tasks 3-8 | Providers, paths, blob store, database, FTS, attachment extraction |
| 3 — IMAP | Tasks 9-10 | Message parser and IMAP client |
| 4 — Services | Tasks 11-13 | Credential service, archive service, sync pipeline |
| 5 — IPC | Task 14 | Complete IPC handler layer connecting main ↔ renderer |
| 6 — UI | Tasks 15-22 | Full React UI with all 7 pages and components |
| 7 — Packaging | Tasks 23-26 | Vitest config, resources, ESLint boundaries, AppImage build |
