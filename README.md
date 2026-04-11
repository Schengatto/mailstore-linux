# MailStore Linux

Portable, USB-runnable MailStore-Home-style email archiver for Linux.

Two parallel implementations live in this repo:

- **`mailstore-electron/`** — current desktop app (TypeScript + Electron + React).
- **`mailstore/`** — original prototype (Python + PyQt6), still used as a reference and for the AppImage packaging pipeline.

Both share the same goal: connect read-only to IMAP accounts and mirror every message into a deduplicated, full-text-searchable local archive stored in a single relocatable `data/` folder next to the executable.

## Features

- Read-only IMAP sync (Tiscali, Libero, Virgilio, Alice/TIM, Outlook.com, Yahoo, Gmail with App Password, generic IMAP)
- Deduplicated local archive with full-text search
- Portable `data/` folder — move the AppImage and its data wherever you want (USB stick, external drive, cloud folder)
- Optional master password: credentials stored in plaintext by default, can be encrypted with Argon2id + XChaCha20-Poly1305
- Attachment save to disk
- Italian-first UI

## For users

See [`mailstore/resources/GUIDA.md`](mailstore/resources/GUIDA.md) for the user guide (Italian).

## Electron app (current)

### Setup

```bash
cd mailstore-electron
npm install
```

### Run (dev)

```bash
npm run dev          # Vite renderer dev server
npm start            # Electron main process
```

### Test

```bash
npm test             # Vitest unit + integration tests
npm run lint
```

### Build

```bash
npm run build        # compile main + renderer
npm run package      # produce distributable via electron-builder
```

## Python prototype

### Setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
```

### Run

```bash
python -m mailstore
```

### Test

```bash
pytest                                   # all tests
pytest tests/unit                        # unit tests only
pytest tests/integration                 # integration tests only
xvfb-run pytest tests/ui -m ui           # UI smoke tests (or QT_QPA_PLATFORM=offscreen)
```

### Lint + types

```bash
ruff check .
mypy mailstore
```

### Build AppImage

```bash
./packaging/appimage/build.sh
# output: dist/MailStoreLinux-<version>-x86_64.AppImage
```

### Translations

```bash
pylupdate6 mailstore/**/*.py -ts mailstore/ui/translations/it.ts
# edit it.ts
lrelease mailstore/ui/translations/it.ts
```

## Architecture (Python prototype)

Five strict-boundary modules — see [`docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md`](docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md) section 4.

```
ui/  ->  services/  ->  imap/, storage/, search/
                      |
                      v
                     data/ (portable, relative to executable)
```

Boundaries are enforced by `tests/test_import_boundaries.py` which AST-checks every `.py` for forbidden imports.

## Repository layout

```
mailstore-linux/
├── mailstore-electron/   # Electron + React + TypeScript app (current)
├── mailstore/            # Python + PyQt6 prototype
├── tests/                # Python test suite
├── packaging/appimage/   # AppImage build scripts
├── scripts/              # Dev + diagnostic scripts
└── docs/superpowers/     # Design specs and implementation plans
```

## License

GPL-3.0-or-later.
