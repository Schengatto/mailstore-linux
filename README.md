# MailStore Linux

Portable, USB-runnable MailStore-Home-style email archiver for Linux.

Desktop app built with TypeScript + Electron + React (`mailstore-electron/`).

Connect read-only to IMAP accounts and mirror every message into a deduplicated, full-text-searchable local archive stored in a single relocatable `data/` folder next to the executable.

## Features

- Read-only IMAP sync (Tiscali, Libero, Virgilio, Alice/TIM, Outlook.com, Yahoo, Gmail with App Password, generic IMAP)
- Deduplicated local archive with full-text search
- Portable `data/` folder — move the AppImage and its data wherever you want (USB stick, external drive, cloud folder)
- Optional master password: credentials stored in plaintext by default, can be encrypted with Argon2id + XChaCha20-Poly1305
- Attachment save to disk
- Italian-first UI

## Setup

```bash
cd mailstore-electron
npm install
```

## Run (dev)

```bash
npm run dev          # Vite renderer dev server
npm start            # Electron main process
```

## Test

```bash
npm test             # Vitest unit + integration tests
npm run lint
```

## Build

```bash
npm run build        # compile main + renderer
npm run package      # produce distributable via electron-builder
```

## Repository layout

```
mailstore-linux/
├── mailstore-electron/   # Electron + React + TypeScript app
├── docs/superpowers/     # Design specs and implementation plans
└── site/                 # Landing page (GitHub Pages)
```

## License

GPL-3.0-or-later.
