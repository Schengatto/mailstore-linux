# MailStore Linux

A portable, read-only IMAP email archiver for desktop.

MailStore Linux connects **read-only** to your IMAP mailboxes and mirrors every
message into a deduplicated, full-text-searchable local archive. The whole
archive lives in a single relocatable `data/` folder, so you can keep it on a USB
stick, an external drive, or a cloud-synced folder and move it between machines.

It never writes to, flags, or deletes anything on the mail server — it only reads.

Built as a desktop app with TypeScript + Electron + React + better-sqlite3
(source in [`mailstore-electron/`](mailstore-electron/)).

## Features

- **Read-only IMAP sync** — Tiscali, Libero, Virgilio, Alice/TIM, Outlook.com,
  Yahoo, Gmail (with an App Password), and any generic IMAP server.
- **Deduplicated archive** — the same message stored in several folders is kept
  once; full-text search across all of it.
- **Portable** — the archive is a plain `data/` folder you can carry anywhere.
- **Optional encryption** — credentials are stored in plaintext by default; set a
  master password to encrypt them with AES-256-GCM (key derived with scrypt).
- **Attachment export** and an Italian-first UI.

## Download

Get the latest build from the download page or directly from the releases:

- **Download page:** https://schengatto.github.io/mailstore-linux/
- **All builds:** https://github.com/Schengatto/mailstore-linux/releases/tag/latest

| Platform | File |
|----------|------|
| Windows (portable) | [`MailStoreLinux-latest-x64.exe`](https://github.com/Schengatto/mailstore-linux/releases/download/latest/MailStoreLinux-latest-x64.exe) |
| Linux — Debian/Ubuntu | [`MailStoreLinux-latest-amd64.deb`](https://github.com/Schengatto/mailstore-linux/releases/download/latest/MailStoreLinux-latest-amd64.deb) |
| Linux — portable | [`MailStoreLinux-latest-x86_64.AppImage`](https://github.com/Schengatto/mailstore-linux/releases/download/latest/MailStoreLinux-latest-x86_64.AppImage) |

These are rolling builds of the latest `main`.

## Run

**Windows (portable `.exe`)**
Download the `.exe` and double-click it — there is no installation. A `data/`
folder is created next to the `.exe`, so keep the file somewhere writable (e.g. a
USB stick) to keep the archive with it.

**Linux — `.deb`**
```bash
sudo apt install ./MailStoreLinux-latest-amd64.deb   # or: sudo dpkg -i ...
mailstore-linux                                       # or launch "MailStore Linux" from the app menu
```

**Linux — AppImage (portable)**
```bash
chmod +x MailStoreLinux-latest-x86_64.AppImage
./MailStoreLinux-latest-x86_64.AppImage
```
A `data/` folder is created next to the AppImage.

### Where the archive is stored

| Run as | `data/` location |
|--------|------------------|
| Windows portable `.exe` | next to the `.exe` |
| Linux AppImage | next to the `.AppImage` |
| Linux `.deb` (installed) | `~/.local/share/mailstore` (XDG data dir) |

You can override the location on any platform by setting the
`MAILSTORE_DATA_DIR` environment variable to an absolute path.

## Configure

1. **Add an account.** Open the app and add an IMAP account: server host and
   port, username, and password. For Gmail and Yahoo use an **App Password**, not
   your normal login password.
2. **Sync.** Start a sync — the app mirrors your folders into the local archive
   read-only. Re-run any time to pull new messages; existing ones are deduplicated.
3. **Search & read.** Use full-text search across the whole archive; open
   messages and save attachments to disk.
4. **(Optional) Protect credentials.** Set a master password to encrypt the
   stored credentials (AES-256-GCM + scrypt). Without it, credentials are kept in
   plaintext in `data/credentials.json`.

A more detailed end-user guide is in
[`mailstore-electron/resources/GUIDA.md`](mailstore-electron/resources/GUIDA.md)
(Italian).

## Development

```bash
cd mailstore-electron
npm install

npm run dev          # Vite renderer dev server
npm start            # Electron main process

npm run lint
npm run typecheck
npm test             # Vitest unit + integration tests

npm run build        # compile main + renderer
npm run package      # produce a distributable via electron-builder
```

Pushes to `main` trigger the [`Release`](.github/workflows/release.yml) workflow,
which builds the `.deb` + AppImage on Linux and the portable `.exe` on Windows,
then publishes all three to the `latest` GitHub Release.

## Repository layout

```
mailstore-linux/
├── mailstore-electron/   # Electron + React + TypeScript app
├── docs/                 # Design specs and implementation plans
└── site/                 # Landing / download page (GitHub Pages)
```

## License

GPL-3.0-or-later.
