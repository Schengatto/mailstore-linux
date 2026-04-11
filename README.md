# MailStore Linux

Portable, USB-runnable MailStore-Home-style email archiver for Linux Mint.

**Status:** Phase 1 (MVP) - see [`docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md`](docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md).

## What it does

- Connects read-only to IMAP accounts (Tiscali, Libero, Virgilio, Alice/TIM, Outlook.com, Yahoo, Gmail with App Password, generic IMAP)
- Mirrors all messages into a deduplicated, full-text-searchable local archive
- Stores everything in a single relocatable `data/` folder next to the AppImage
- Optional master password: credentials stored in plaintext by default, can be encrypted with Argon2id + XChaCha20-Poly1305
- Italian-first GUI (PyQt6)

## For users

See [`GUIDA.md`](GUIDA.md) for the user guide (Italian).

## For developers

### Setup

```bash
git clone <repo>
cd mailstore-linux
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

## Architecture

Five strict-boundary modules - see [`docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md`](docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md) section 4.

```
ui/  ->  services/  ->  imap/, storage/, search/
                      |
                      v
                     data/ (portable, relative to executable)
```

Boundaries are enforced by `tests/test_import_boundaries.py` which AST-checks every `.py` for forbidden imports.

## License

GPL-3.0-or-later.
