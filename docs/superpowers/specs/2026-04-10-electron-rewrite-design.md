# MailStore Linux — Electron Rewrite Design Spec

**Date:** 2026-04-10
**Status:** Approved
**Scope:** Full rewrite from Python/PyQt6 to Electron/TypeScript/React

## Motivation

The Python/PyQt6 stack has proven limiting for a desktop email archiver:

- HTML email rendering via QWebEngineView requires workarounds (temp files, baseUrl hacks, CSS leaking from QSS themes)
- PyQt6/QSS UI development is slow and inflexible compared to web technologies
- AppImage distribution with Qt6 dependencies is fragile
- Overall developer experience is poor for this type of application

Electron solves all of these: the renderer IS Chromium (native HTML email rendering), the UI is standard HTML/CSS/React, and packaging is mature.

## Requirements

- **Full TypeScript** — no Python, single language stack
- **USB portable** — data directory next to executable, no installation required
- **SQLite schema compatible** — must open archives created by the Python version
- **Linux only** — no cross-platform requirement
- **Node.js native crypto** — AES-256-GCM + scrypt (not compatible with Python vault, acceptable)
- **Feature parity** — all current features preserved

## 1. Architecture

```
┌─────────────────────────────────────────────┐
│                 Electron App                 │
│                                              │
│  ┌────────────┐       ┌───────────────────┐ │
│  │   Main     │  IPC  │    Renderer       │ │
│  │  Process   │◄─────►│    Process        │ │
│  │  (Node.js) │       │   (Chromium)      │ │
│  │            │       │                   │ │
│  │ • IMAP     │       │ • React UI        │ │
│  │ • SQLite   │       │ • Email preview   │ │
│  │ • Crypto   │       │ • Theme system    │ │
│  │ • Blob I/O │       │ • Navigation      │ │
│  │ • Sync     │       │ • i18n            │ │
│  └────────────┘       └───────────────────┘ │
└─────────────────────────────────────────────┘
```

**Main process (Node.js):** All business logic — IMAP client, SQLite (better-sqlite3), crypto (node:crypto), file system, sync pipeline. Operations exposed to renderer via `ipcMain.handle()`.

**Renderer process (Chromium):** All UI — React 18 with TypeScript. Email HTML rendered in sandboxed `<iframe>`. No additional state management frameworks (React context + hooks suffice).

**IPC layer:** Typed communication between main and renderer. Shared TypeScript types in `src/shared/types.ts`.

### Project Structure

```
mailstore-electron/
├── src/
│   ├── main/                  # Main process (Node.js)
│   │   ├── index.ts           # Electron entry, window creation
│   │   ├── ipc.ts             # IPC handler registration
│   │   ├── imap/
│   │   │   ├── client.ts      # IMAP client (imapflow)
│   │   │   ├── providers.ts   # Provider catalog (8 providers)
│   │   │   └── parser.ts      # .eml parsing (mailparser)
│   │   ├── storage/
│   │   │   ├── database.ts    # SQLite via better-sqlite3
│   │   │   ├── blob-store.ts  # Sharded .eml blob storage
│   │   │   ├── fts-index.ts   # FTS5 full-text search
│   │   │   └── attachment-text.ts  # Text extraction from attachments
│   │   ├── services/
│   │   │   ├── sync-service.ts      # IMAP sync pipeline
│   │   │   ├── archive-service.ts   # Archive management
│   │   │   └── credential-service.ts # Encrypted credential vault
│   │   └── paths.ts           # Portable data directory resolution
│   ├── renderer/              # Renderer process (Chromium)
│   │   ├── index.html
│   │   ├── App.tsx
│   │   ├── pages/
│   │   │   ├── StartPage.tsx
│   │   │   ├── ArchiveEmailPage.tsx
│   │   │   ├── BrowserPage.tsx
│   │   │   ├── SearchPage.tsx
│   │   │   ├── AdminPage.tsx
│   │   │   ├── GuidaPage.tsx
│   │   │   └── AboutPage.tsx
│   │   ├── components/
│   │   │   ├── FolderTree.tsx
│   │   │   ├── MessageList.tsx
│   │   │   ├── MessagePreview.tsx
│   │   │   ├── ProviderCard.tsx
│   │   │   ├── Navigator.tsx
│   │   │   ├── SyncProgressDialog.tsx
│   │   │   ├── AccountWizard.tsx
│   │   │   └── MasterPasswordDialogs.tsx
│   │   ├── hooks/
│   │   │   └── useIpc.ts      # React hooks for IPC calls
│   │   └── themes/
│   │       └── themes.css     # CSS variables for dark/light
│   └── shared/
│       └── types.ts           # IPC channel types, domain models
├── resources/                 # Icons, translations, user guide
├── tests/
│   ├── unit/
│   ├── integration/
│   └── ui/
├── package.json
├── tsconfig.json
├── electron-builder.yml
└── vite.config.ts
```

### Build Tooling

- **Vite** — renderer bundling with HMR in development
- **electron-builder** — AppImage packaging for distribution
- **TypeScript** — strict mode across the entire codebase

## 2. IMAP Client and Sync Pipeline

### IMAP Client

**Library:** `imapflow` — the standard Node.js IMAP library.

Native support for:
- TLS/SSL connections
- EXAMINE (read-only mode, never marks messages as read)
- UID-based fetch
- Message streaming (low memory usage)
- Automatic MUTF-7 folder name decoding
- Robust idle/timeout handling

**ImapClient** (`src/main/imap/client.ts`):
- Same read-only approach: EXAMINE instead of SELECT
- Methods: `login()`, `logout()`, `listFolders()`, `examineFolder()`, `fetchMessages()`

**Providers** (`src/main/imap/providers.ts`):
Same static catalog of 8 providers:

| Provider | Host | Auth |
|----------|------|------|
| Tiscali | imap.tiscali.it:993 | Password |
| Libero | imapmail.libero.it:993 | Password |
| Virgilio | in.virgilio.it:993 | Password |
| Alice/TIM | imap.alice.it:993 | Password |
| Outlook | outlook.office365.com:993 | Password |
| Yahoo | imap.mail.yahoo.com:993 | App Password |
| Gmail | imap.gmail.com:993 | App Password |
| Generic IMAP | User-provided | Password |

Each provider has: id, displayName, imapHost, imapPort, useSsl, authType, brandColor, setupNotesPath.

### Message Parsing

**Library:** `mailparser` — parses raw .eml bytes, returns structured output with headers, text/HTML body, attachments with Content-ID mapping for inline images.

### Sync Pipeline

`src/main/services/sync-service.ts` — same logic as the Python version:

1. Login to IMAP server
2. For each folder:
   - Upsert folder in DB
   - Check UID validity (detect folder reset)
   - Fetch new UIDs since last sync
   - For each UID:
     - Fetch raw .eml bytes
     - Parse message (headers, body, attachments)
     - Compute content_hash (canonicalize + SHA256)
     - Check dedup (skip if already in DB or tombstoned)
     - Extract attachment text
     - Insert message + placement + update FTS index
     - Commit every 50 messages
3. Update account last_sync_at
4. Logout and return stats

**Key difference from Python:** `imapflow` is async/await native, so sync runs as an `async function` in the main process — no separate threads needed. Node.js event loop handles concurrency.

**Progress reporting:** Via IPC events to the renderer (replaces PyQt QThread + signals).

**Cancellation:** Via `shouldStop` flag, checked before each message.

### Attachment Text Extraction

| Format | Library |
|--------|---------|
| PDF | `pdf-parse` |
| DOCX | `mammoth` |
| TXT | Native Node.js |
| HTML | Native Node.js (DOMParser) |

Same 100 MB size cap per attachment.

## 3. Storage

### SQLite

**Library:** `better-sqlite3` — synchronous, high-performance, FTS5 support out of the box.

Note: `better-sqlite3` has native C++ bindings that must be rebuilt for the Electron version. `electron-builder` handles this automatically via `electron-rebuild`.

### Schema (Compatible with Python version)

The schema is identical to the Python version to allow opening existing archives:

**Tables:**
- `settings` — key-value store (theme preference, etc.)
- `accounts` — email accounts (provider_id, host, port, username, last_sync_at)
- `folders` — IMAP folders (account_id, path, uidvalidity, uidnext)
- `messages` — deduplicated emails (content_hash, subject, from_addr, to_addr, cc_addr, date_sent, blob_path, has_attachments)
- `message_placements` — many-to-many message↔folder (uid, uidvalidity, flags)
- `messages_fts` — FTS5 virtual table (subject, from_addr, body_text, attachments_text), tokenizer: `unicode61 remove_diacritics 2`
- `deleted_messages` — tombstones (content_hash, deleted_at) to prevent re-import
- `schema_version` — migration tracking

**Pragmas:** WAL mode, foreign keys on, 20 MB cache (same as Python version).

**Migrations:** The Electron version starts from schema_version 3 (current Python version) and adds any new migrations with higher version numbers. Opening a Python-created archive works without modification.

### Blob Store

`src/main/storage/blob-store.ts`

- Same structure: `blobs/<first2hex>/<sha256>.eml`
- Atomic writes: `fs.writeFileSync` to temp file + `fs.renameSync`
- `fsync` before rename for durability
- Idempotent (duplicate writes return existing path)

### FTS

`src/main/storage/fts-index.ts`

- Same `messages_fts` FTS5 virtual table
- Tokenizer: `unicode61 remove_diacritics 2` (accent-insensitive Italian search)
- Boolean queries: AND, OR, NOT, phrase matching — identical to Python version (same SQLite FTS5 engine)

## 4. Credential Encryption

### New Schema (Node.js native crypto)

Not compatible with the Python vault (Argon2id + XChaCha20-Poly1305). This is acceptable because credentials are just username/password pairs that the user can re-enter.

**KDF:** `scrypt` via `node:crypto`
- N=2^17 (128 MiB), r=8, p=1
- 32-byte random salt
- Output: 256-bit key

**Cipher:** `AES-256-GCM` via `node:crypto`
- 12-byte random IV
- 16-byte authentication tag (AEAD)

### File Format (`credentials.enc`)

```
Header (64 bytes):
  Magic:   "MSELCR02"  (8 bytes — new magic to distinguish from Python format)
  Salt:    32 bytes
  Scrypt:  N, r, p     (12 bytes LE)
  IV:      12 bytes
Payload:
  Ciphertext + Auth tag (AES-256-GCM)
```

Encrypted JSON payload (same format as Python version):
```json
{
  "version": 1,
  "credentials": [
    {"account_id": 1, "username": "user@example.com", "password": "..."}
  ]
}
```

### Plaintext Mode

Same as Python version — `credentials.json` unencrypted when no master password is set.

### Migration from Python Vault

If the app opens an archive with `credentials.enc` in the old Python format (magic `MSLCRED1`), it cannot decrypt it. The app shows a message asking the user to re-enter credentials and set a new master password. Plaintext `credentials.json` files work without modification.

### Operations

Same as Python version: `getPassword()`, `setPassword()`, `unlock()`, `setMasterPassword()`, `changeMasterPassword()`, `removeMasterPassword()`.

## 5. UI — React Pages and Components

### Pages (1:1 mapping from Python version)

| Page | Component | Description |
|------|-----------|-------------|
| Start | `StartPage` | Dashboard with quick-access tiles (Archive, Search, Admin, Guide, About) |
| Archive Email | `ArchiveEmailPage` | Provider cards grid + accounts table (add/edit/remove/sync) + "Sync All" button |
| Browser | `BrowserPage` | 3-pane layout: folder tree \| message list \| preview |
| Search | `SearchPage` | Structured search form + FTS results + preview |
| Admin | `AdminPage` | Archive stats, maintenance (integrity check, vacuum), security (master password) |
| Guida | `GuidaPage` | User guide (GUIDA.md) rendered as HTML |
| About | `AboutPage` | Version info and links |

### Reusable Components

| Component | Description |
|-----------|-------------|
| `FolderTree` | Nested folder tree with context menu (delete contents) |
| `MessageList` | Table with columns: From, Subject, Date, Size, Attachments. Sortable. |
| `MessagePreview` | Email headers + HTML/text body in sandboxed `<iframe>` + attachment list |
| `ProviderCard` | Grid tile with brand color and logo |
| `Navigator` | Left sidebar: search box + hierarchical tree (pages + archives + accounts + folders) |
| `SyncProgressDialog` | Modal with progress bar, cancellable |
| `AccountWizard` | Account creation/edit dialog with provider branding |
| `MasterPasswordDialogs` | Unlock, set, change, remove master password dialogs |

### Email Preview

The biggest improvement over the Python version. Email HTML is injected into an `<iframe sandbox="allow-same-origin">` in the renderer process:

- No JavaScript execution in the iframe (sandboxed)
- Links intercepted and opened in system browser via `shell.openExternal()`
- Remote images load natively — no temp file or baseUrl workarounds
- Inline images (CID) resolved to data URIs (same approach as Python version)
- No CSS leaking from app theme into email content (iframe provides natural isolation)

### Theme System

CSS custom properties instead of QSS:

```css
:root[data-theme="dark"] {
  --bg-primary: #1e1e1e;
  --text-primary: #e0e0e0;
  /* ... */
}
:root[data-theme="light"] {
  --bg-primary: #ffffff;
  --text-primary: #333333;
  /* ... */
}
```

Toggle via `data-theme` attribute on `<html>`. Preference stored in `settings` table (same as Python version).

### Navigation

React Router for page routing, synchronized with the Navigator sidebar. Same hierarchical model: KIND_PAGE, KIND_ARCHIVE_ROOT, KIND_ACCOUNT, KIND_FOLDER.

### IPC Hooks

Custom React hooks wrapping IPC calls:

```typescript
// Query hook (read operations)
const { data: folders, loading } = useIpc('list-folders', accountId);

// Mutation hook (write operations)
const { mutate: syncAccount, loading } = useIpcMutation('sync-account');
```

### i18n

`react-i18next` — Italian as default language, English fallback. Same approach as Python version with Qt Linguist.

## 6. Portable Data Directory and Packaging

### Data Directory Resolution

Priority order (same logic as Python version):

1. `$MAILSTORE_DATA_DIR` — explicit override via environment variable
2. `<AppImage directory>/data` — portable mode (detected via `process.env.APPIMAGE`)
3. `<executable directory>/data` — fallback for extracted binary
4. `$XDG_DATA_HOME/mailstore` — system fallback

In Electron, `app.getPath('exe')` returns the executable path. When running from AppImage, `process.env.APPIMAGE` provides the AppImage path and we use its directory as base.

### Data Directory Structure (Unchanged)

```
data/
├── archives/
│   └── default/
│       ├── catalog.db
│       └── blobs/
│           ├── 00/
│           │   └── <sha256>.eml
│           └── ...
├── credentials.json       # Plaintext (no master password)
└── credentials.enc        # Encrypted (with master password)
```

### Packaging

**Tool:** `electron-builder`
**Format:** AppImage (same as Python version)

```yaml
# electron-builder.yml
appId: com.mailstore.linux
productName: MailStore Linux
linux:
  target: AppImage
  category: Office
```

`better-sqlite3` native bindings are rebuilt automatically for the target Electron version.

**Estimated bundle size:** ~150-200 MB (Chromium included). Larger than the Python+Qt AppImage, but acceptable for USB distribution.

### Dev Workflow

| Command | Description |
|---------|-------------|
| `npm run dev` | Start Electron in dev mode with Vite HMR |
| `npm run build` | Compile TypeScript + bundle renderer |
| `npm run package` | Create distributable AppImage |
| `npm run test` | Run test suite (Vitest) |
| `npm run lint` | ESLint + Prettier |

## 7. Testing

### Framework

**Vitest** — Vite-compatible, fast, native TypeScript support.

### Test Layers

**Unit tests** (`tests/unit/`):
- IMAP parser — .eml parsing, header/body/attachment extraction
- Blob store — atomic writes, sharding, dedup
- Crypto — credential encrypt/decrypt, master password lifecycle
- Paths — portable data directory resolution
- FTS queries — boolean query construction

**Integration tests** (`tests/integration/`):
- Database — migrations, CRUD for accounts/folders/messages, FTS search
- Sync pipeline — with fake IMAP server (same concept as Python's `fake_imap.py`)
- Credential service — full plaintext ↔ encrypted lifecycle

**UI tests** (`tests/ui/`):
- React Testing Library for component tests
- Main page rendering, navigation, interactions
- IPC calls mocked to isolate UI from backend

### Import Boundary Enforcement

ESLint rules enforce module boundaries (same concept as Python's AST-based import check):
- `renderer/` cannot import from `main/`
- `main/` cannot import from `renderer/`
- Only `shared/` is accessible from both

## Key Dependencies

| Package | Purpose | Version |
|---------|---------|---------|
| `electron` | Desktop app framework | ^33 |
| `react` | UI framework | ^18 |
| `react-dom` | React DOM renderer | ^18 |
| `react-router-dom` | Client-side routing | ^7 |
| `react-i18next` | Internationalization | ^15 |
| `better-sqlite3` | SQLite with FTS5 | ^11 |
| `imapflow` | IMAP client | ^1 |
| `mailparser` | .eml message parsing | ^3 |
| `pdf-parse` | PDF text extraction | ^1 |
| `mammoth` | DOCX text extraction | ^1 |
| `vite` | Renderer bundling | ^6 |
| `vitest` | Test framework | ^3 |
| `electron-builder` | AppImage packaging | ^25 |
| `typescript` | Type checking | ^5 |
| `eslint` | Linting | ^9 |
| `prettier` | Code formatting | ^3 |
