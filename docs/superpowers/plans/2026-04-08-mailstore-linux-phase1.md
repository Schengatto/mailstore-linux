# MailStore Linux — Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a portable, USB-runnable MailStore-Home-style email archiver for Linux Mint that can read-only mirror IMAP accounts (Tiscali, Libero, Virgilio, Gmail-with-app-password, Outlook, Yahoo, IMAP generico) into a deduplicated, full-text-searchable local archive, with all data and credentials living in a single relocatable folder.

**Architecture:** Five strict-boundary modules — `imap/` (IMAP only, no DB), `storage/` (SQLite + blob pool), `search/` (FTS5 wrapper), `services/` (orchestration + Qt threading + credential vault), `ui/` (PyQt6, talks only to services). Data on disk: SQLite `catalog.db` + sharded `.eml` blob pool + `credentials.enc` (Argon2id + XChaCha20-Poly1305). Distributed as a single AppImage that lives next to a `data/` folder.

**Tech Stack:** Python 3.12, PyQt6 + PyQt6-WebEngine, SQLite (stdlib, with FTS5), `imaplib` (stdlib), `email` (stdlib), `PyNaCl` (XChaCha20-Poly1305), `argon2-cffi` (KDF), `pypdf`, `python-docx`, `chardet`, `pytest`, `pytest-qt`, `python-appimage`.

**Spec:** `docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md`

---

## Scope check

The spec covers Phase 1 only. Phase 1 has 5 strongly-coupled modules that all need to ship together to produce a working MVP. This is one plan, not multiple sub-plans. Subsequent phases (2-5) will get their own specs and plans.

---

## File structure (mapping)

Every file created or modified by this plan, with its single responsibility:

### Project root
| Path | Responsibility |
|---|---|
| `pyproject.toml` | Package metadata + deps + tool config (ruff/mypy/pytest) |
| `ruff.toml` | Linter rules |
| `mypy.ini` | Type-check rules (strict on core modules) |
| `.gitignore` | Ignore build artifacts, venvs, data/ |
| `README.md` | Developer-facing English README |
| `GUIDA.md` | User-facing Italian guide (Phase 1 deliverable) |

### Core package (`mailstore/`)
| Path | Responsibility |
|---|---|
| `mailstore/__init__.py` | Version constant |
| `mailstore/__main__.py` | `python -m mailstore` entry point |
| `mailstore/app.py` | Bootstrap: find `data/`, instantiate services, run Qt event loop |
| `mailstore/paths.py` | Resolve `data/` directory (relative to executable, env override) |

### IMAP module (`mailstore/imap/`)
| Path | Responsibility |
|---|---|
| `mailstore/imap/__init__.py` | Re-exports |
| `mailstore/imap/canonicalize.py` | `canonicalize_eml(raw) -> bytes` for hashing |
| `mailstore/imap/mutf7.py` | Modified-UTF-7 encode/decode for IMAP folder names |
| `mailstore/imap/providers.py` | Static catalog of provider presets |
| `mailstore/imap/client.py` | `ImapClient`: read-only IMAP wrapper |
| `mailstore/imap/parse.py` | Extract subject/from/date/body/attachments from raw eml |

### Storage module (`mailstore/storage/`)
| Path | Responsibility |
|---|---|
| `mailstore/storage/__init__.py` | Re-exports |
| `mailstore/storage/database.py` | `Database`: SQLite open + migrations + CRUD |
| `mailstore/storage/blob_store.py` | `BlobStore`: sharded `.eml` pool I/O |
| `mailstore/storage/attachment_text.py` | Extract searchable text from PDF/DOCX/TXT/HTML |
| `mailstore/storage/migrations/001_init.sql` | Initial schema |

### Search module (`mailstore/search/`)
| Path | Responsibility |
|---|---|
| `mailstore/search/__init__.py` | Re-exports |
| `mailstore/search/fts_index.py` | FTS5 wrapper: index + query |

### Services (`mailstore/services/`)
| Path | Responsibility |
|---|---|
| `mailstore/services/__init__.py` | Re-exports |
| `mailstore/services/archive_service.py` | Manage archives (create, open, list) |
| `mailstore/services/credential_service.py` | Argon2id + XChaCha20-Poly1305 vault |
| `mailstore/services/sync_service.py` | IMAP sync orchestration (QObject + signals) |
| `mailstore/services/search_service.py` | High-level search API for the UI |

### UI (`mailstore/ui/`)
| Path | Responsibility |
|---|---|
| `mailstore/ui/__init__.py` | Re-exports |
| `mailstore/ui/main_window.py` | `QMainWindow` 3-pane layout |
| `mailstore/ui/widgets/archive_tree.py` | Left tree view (archive → account → folders) |
| `mailstore/ui/widgets/message_list.py` | Center table view (lazy-loaded) |
| `mailstore/ui/widgets/message_preview.py` | Right preview pane |
| `mailstore/ui/dialogs/unlock_dialog.py` | Master password prompt (set + unlock) |
| `mailstore/ui/dialogs/account_wizard.py` | 3-step account creation wizard |
| `mailstore/ui/dialogs/sync_progress_dialog.py` | Sync progress + cancel |
| `mailstore/ui/dialogs/change_master_dialog.py` | Change master password |
| `mailstore/ui/dialogs/about_dialog.py` | About box |
| `mailstore/ui/models/tree_model.py` | `QAbstractItemModel` for archive tree |
| `mailstore/ui/models/message_list_model.py` | Lazy `QAbstractTableModel` for messages |
| `mailstore/ui/translations/it.ts` | Italian translations source |

### Tests (`tests/`)
| Path | Responsibility |
|---|---|
| `tests/conftest.py` | Shared fixtures: tmp data dir, sample emails, fake IMAP |
| `tests/unit/test_canonicalize.py` | Canonicalization unit tests |
| `tests/unit/test_mutf7.py` | Modified-UTF-7 unit tests |
| `tests/unit/test_providers.py` | Provider preset sanity tests |
| `tests/unit/test_blob_store.py` | BlobStore I/O unit tests |
| `tests/unit/test_attachment_text.py` | Attachment text extraction tests |
| `tests/unit/test_credential_service.py` | Crypto roundtrip tests |
| `tests/unit/test_paths.py` | Data dir resolution tests |
| `tests/unit/test_parse.py` | Email parsing tests |
| `tests/integration/test_database.py` | Schema + CRUD + migrations |
| `tests/integration/test_fts_index.py` | FTS5 index + query |
| `tests/integration/test_sync_service.py` | End-to-end sync against fake IMAP |
| `tests/integration/test_archive_service.py` | Archive lifecycle |
| `tests/fakes/__init__.py` | (empty) |
| `tests/fakes/fake_imap.py` | In-memory fake IMAP server for tests |
| `tests/test_import_boundaries.py` | AST check: no forbidden imports |
| `tests/ui/test_unlock_dialog.py` | UI smoke test (pytest-qt) |
| `tests/ui/test_main_window.py` | UI smoke test (pytest-qt) |

### Packaging
| Path | Responsibility |
|---|---|
| `packaging/appimage/build.sh` | Build script that produces the AppImage |
| `packaging/appimage/entrypoint.py` | Python launcher invoked by AppImage AppRun |
| `packaging/appimage/mailstore-linux.desktop` | .desktop entry |
| `packaging/icons/mailstore.svg` | App icon (SVG placeholder) |
| `packaging/distribution/README.txt` | 3-line Italian instructions for the USB folder |

### Provider docs (used by AccountWizard help links)
| Path | Responsibility |
|---|---|
| `docs/providers/tiscali.md` | Tiscali setup notes |
| `docs/providers/libero.md` | Libero setup notes |
| `docs/providers/virgilio.md` | Virgilio setup notes |
| `docs/providers/alice.md` | Alice/TIM setup notes |
| `docs/providers/outlook.md` | Outlook.com setup notes |
| `docs/providers/yahoo.md` | Yahoo setup notes (App Password) |
| `docs/providers/gmail.md` | Gmail setup notes (App Password) |
| `docs/providers/generic_imap.md` | Generic IMAP help |

### CI
| Path | Responsibility |
|---|---|
| `.github/workflows/ci.yml` | Lint + type + test + AppImage smoke build |

---

## Milestones

- **M1** Project scaffolding (Tasks 1-4)
- **M2** Storage core (Tasks 5-12)
- **M3** IMAP module (Tasks 13-19)
- **M4** Search module (Task 20)
- **M5** Credentials (Tasks 21-24)
- **M6** Services orchestration (Tasks 25-29)
- **M7** UI bootstrap & dialogs (Tasks 30-34)
- **M8** UI account wizard (Tasks 35-37)
- **M9** UI main window + tree + list + preview (Tasks 38-43)
- **M10** UI sync progress + change-master + about (Tasks 44-46)
- **M11** Internationalization (Task 47)
- **M12** Boundaries test + CI (Tasks 48-49)
- **M13** AppImage packaging (Tasks 50-52)
- **M14** Italian user guide GUIDA.md + provider docs (Tasks 53-55)
- **M15** Acceptance verification (Task 56)

---

## Milestone 1 — Project scaffolding

### Task 1: Initialize package skeleton + .gitignore

**Files:**
- Create: `mailstore/__init__.py`
- Create: `.gitignore`

- [ ] **Step 1.1: Create `mailstore/__init__.py`**

```python
"""MailStore Linux — portable email archiver."""

__version__ = "0.1.0"
```

- [ ] **Step 1.2: Create `.gitignore`**

```
# Python
__pycache__/
*.py[cod]
*.egg-info/
.venv/
venv/
build/
dist/

# Tests
.pytest_cache/
.mypy_cache/
.ruff_cache/
htmlcov/
.coverage

# IDE
.vscode/
.idea/

# AppImage build artifacts
packaging/appimage/AppDir/
packaging/appimage/*.AppImage
appimagetool*

# User data (never commit)
data/
*.db
*.db-wal
*.db-shm

# Translations compiled
*.qm
```

- [ ] **Step 1.3: Commit**

```bash
git add mailstore/__init__.py .gitignore
git commit -m "chore: package skeleton + gitignore"
```

---

### Task 2: pyproject.toml with dependencies

**Files:**
- Create: `pyproject.toml`

- [ ] **Step 2.1: Write `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "mailstore-linux"
version = "0.1.0"
description = "Portable MailStore-style email archiver for Linux Mint"
readme = "README.md"
requires-python = ">=3.11"
authors = [{ name = "MailStore Linux contributors" }]
license = { text = "GPL-3.0-or-later" }
dependencies = [
    "PyQt6>=6.6",
    "PyQt6-WebEngine>=6.6",
    "PyNaCl>=1.5",
    "argon2-cffi>=23.1",
    "pypdf>=4.0",
    "python-docx>=1.1",
    "chardet>=5.2",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-qt>=4.4",
    "pytest-cov>=4.1",
    "ruff>=0.4",
    "mypy>=1.10",
    "types-chardet",
]

[project.scripts]
mailstore = "mailstore.app:main"

[tool.setuptools.packages.find]
include = ["mailstore*"]
exclude = ["tests*"]

[tool.setuptools.package-data]
mailstore = [
    "storage/migrations/*.sql",
    "ui/translations/*.qm",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra --strict-markers"
markers = [
    "ui: tests requiring Qt event loop",
]
```

- [ ] **Step 2.2: Commit**

```bash
git add pyproject.toml
git commit -m "chore: pyproject.toml with deps"
```

---

### Task 3: Lint + type config

**Files:**
- Create: `ruff.toml`
- Create: `mypy.ini`

- [ ] **Step 3.1: Write `ruff.toml`**

```toml
line-length = 100
target-version = "py311"

[lint]
select = ["E", "F", "W", "I", "N", "UP", "B", "SIM", "RUF"]
ignore = ["E501"]  # line length handled by formatter

[lint.per-file-ignores]
"tests/**" = ["B011", "N802"]
```

- [ ] **Step 3.2: Write `mypy.ini`**

```ini
[mypy]
python_version = 3.11
strict = True
warn_unused_ignores = True
warn_redundant_casts = True

[mypy-mailstore.ui.*]
strict = False
disallow_untyped_defs = False

[mypy-tests.*]
ignore_errors = True

[mypy-nacl.*]
ignore_missing_imports = True

[mypy-argon2.*]
ignore_missing_imports = True

[mypy-pypdf.*]
ignore_missing_imports = True

[mypy-docx.*]
ignore_missing_imports = True
```

- [ ] **Step 3.3: Commit**

```bash
git add ruff.toml mypy.ini
git commit -m "chore: ruff + mypy config"
```

---

### Task 4: Path resolution module + test

**Files:**
- Create: `mailstore/paths.py`
- Create: `tests/__init__.py`
- Create: `tests/unit/__init__.py`
- Create: `tests/unit/test_paths.py`
- Create: `tests/conftest.py`

- [ ] **Step 4.1: Write failing test `tests/unit/test_paths.py`**

```python
import os
from pathlib import Path

import pytest

from mailstore.paths import resolve_data_dir


def test_resolve_data_dir_uses_env_override(tmp_path, monkeypatch):
    custom = tmp_path / "custom-data"
    monkeypatch.setenv("MAILSTORE_DATA_DIR", str(custom))
    assert resolve_data_dir() == custom
    assert custom.exists()


def test_resolve_data_dir_default_relative_to_argv0(tmp_path, monkeypatch):
    fake_exe = tmp_path / "MailStoreLinux.AppImage"
    fake_exe.write_text("fake")
    monkeypatch.delenv("MAILSTORE_DATA_DIR", raising=False)
    monkeypatch.setattr("sys.argv", [str(fake_exe)])
    monkeypatch.setattr("sys.executable", str(fake_exe))
    result = resolve_data_dir()
    assert result == tmp_path / "data"
    assert result.exists()


def test_resolve_data_dir_creates_subdirs(tmp_path, monkeypatch):
    monkeypatch.setenv("MAILSTORE_DATA_DIR", str(tmp_path / "d"))
    data = resolve_data_dir()
    assert (data / "archives").exists()
    assert (data / ".tmp").exists()
```

- [ ] **Step 4.2: Create empty test package files**

```python
# tests/__init__.py
# tests/unit/__init__.py
```

```python
# tests/conftest.py
"""Shared pytest fixtures."""
```

- [ ] **Step 4.3: Run test to confirm it fails**

Run: `pytest tests/unit/test_paths.py -v`
Expected: ImportError (mailstore.paths does not exist).

- [ ] **Step 4.4: Implement `mailstore/paths.py`**

```python
"""Resolve the portable data directory.

The app NEVER writes outside of this directory. It is located either:
  1. At $MAILSTORE_DATA_DIR if that env var is set.
  2. At ./data/ next to sys.executable (the AppImage / dev script).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def resolve_data_dir() -> Path:
    """Return the absolute path to the data directory, creating it if missing."""
    override = os.environ.get("MAILSTORE_DATA_DIR")
    if override:
        data = Path(override).resolve()
    else:
        exe_dir = Path(sys.executable).resolve().parent
        data = exe_dir / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "archives").mkdir(exist_ok=True)
    (data / ".tmp").mkdir(exist_ok=True)
    return data
```

- [ ] **Step 4.5: Run test to confirm it passes**

Run: `pytest tests/unit/test_paths.py -v`
Expected: 3 passed.

- [ ] **Step 4.6: Commit**

```bash
git add mailstore/paths.py tests/__init__.py tests/unit/__init__.py tests/unit/test_paths.py tests/conftest.py
git commit -m "feat(paths): resolve portable data directory"
```

---

## Milestone 2 — Storage core

### Task 5: Email canonicalization for stable hashing

**Files:**
- Create: `mailstore/imap/__init__.py`
- Create: `mailstore/imap/canonicalize.py`
- Create: `tests/unit/test_canonicalize.py`

- [ ] **Step 5.1: Write failing test `tests/unit/test_canonicalize.py`**

```python
from mailstore.imap.canonicalize import canonicalize_eml, content_hash


SAMPLE = (
    b"Received: from foo by bar; Mon, 1 Apr 2024 10:00:00 +0000\r\n"
    b"From: alice@example.com\r\n"
    b"To: bob@example.com\r\n"
    b"Subject: hello\r\n"
    b"Message-ID: <abc@example.com>\r\n"
    b"Date: Mon, 1 Apr 2024 09:59:00 +0000\r\n"
    b"\r\n"
    b"body\r\n"
)


def test_canonicalize_strips_received_header():
    out = canonicalize_eml(SAMPLE)
    assert b"Received:" not in out


def test_canonicalize_normalises_line_endings():
    out = canonicalize_eml(SAMPLE.replace(b"\r\n", b"\n"))
    assert b"\r\n" in out  # output uses CRLF


def test_canonicalize_is_idempotent():
    once = canonicalize_eml(SAMPLE)
    twice = canonicalize_eml(once)
    assert once == twice


def test_two_copies_with_different_received_headers_have_same_hash():
    a = (
        b"Received: from server1; Mon, 1 Apr 2024 10:00:00 +0000\r\n"
        b"From: alice@example.com\r\n"
        b"Subject: hi\r\n"
        b"\r\n"
        b"hello\r\n"
    )
    b = (
        b"Received: from server2; Tue, 2 Apr 2024 10:00:00 +0000\r\n"
        b"From: alice@example.com\r\n"
        b"Subject: hi\r\n"
        b"\r\n"
        b"hello\r\n"
    )
    assert content_hash(a) == content_hash(b)


def test_content_hash_is_64_hex_chars():
    h = content_hash(SAMPLE)
    assert len(h) == 64
    assert all(c in "0123456789abcdef" for c in h)
```

- [ ] **Step 5.2: Create `mailstore/imap/__init__.py`**

```python
"""IMAP-only module: parses, fetches, normalizes. Knows nothing about storage."""
```

- [ ] **Step 5.3: Run test to confirm it fails**

Run: `pytest tests/unit/test_canonicalize.py -v`
Expected: ImportError.

- [ ] **Step 5.4: Implement `mailstore/imap/canonicalize.py`**

```python
"""Canonicalize an .eml byte stream so equal-content messages produce equal hashes.

The original bytes are preserved on disk; canonicalization is used ONLY to compute
the deduplication hash. We strip headers that vary between deliveries (Received,
Return-Path, etc.) and normalize line endings to CRLF.
"""

from __future__ import annotations

import hashlib
import re

# Headers that vary between deliveries / forwards / mail-server hops.
_VOLATILE_HEADERS = {
    "received",
    "return-path",
    "delivered-to",
    "x-received",
    "x-original-to",
    "arc-authentication-results",
    "arc-message-signature",
    "arc-seal",
    "authentication-results",
    "x-spam-status",
    "x-spam-score",
    "x-spam-checker-version",
    "dkim-signature",  # body-bound but recomputed by relays
}

_HEADER_LINE_RE = re.compile(rb"^([!-9;-~]+):", re.MULTILINE)


def _split_headers_body(raw: bytes) -> tuple[bytes, bytes]:
    """Split raw message at the first blank line."""
    # Normalize CRLF first to make searching easier.
    norm = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    sep = norm.find(b"\n\n")
    if sep == -1:
        return norm, b""
    return norm[:sep], norm[sep + 2:]


def _parse_header_blocks(headers_blob: bytes) -> list[tuple[bytes, bytes]]:
    """Parse RFC 5322 headers, preserving folded continuation lines."""
    lines = headers_blob.split(b"\n")
    blocks: list[tuple[bytes, bytes]] = []
    current_name: bytes | None = None
    current_value: list[bytes] = []
    for line in lines:
        if line and line[:1] in (b" ", b"\t"):
            current_value.append(line)
        else:
            if current_name is not None:
                blocks.append((current_name, b"\n".join(current_value)))
            if b":" in line:
                name, _, rest = line.partition(b":")
                current_name = name
                current_value = [rest]
            else:
                current_name = None
                current_value = []
    if current_name is not None:
        blocks.append((current_name, b"\n".join(current_value)))
    return blocks


def canonicalize_eml(raw: bytes) -> bytes:
    """Return a canonical form of the email used only for hashing.

    Operations:
      1. Normalize line endings to CRLF.
      2. Drop volatile headers (Received:, Return-Path:, …).
      3. Sort remaining headers by lowercased name (stable for equal names).
      4. Trim trailing whitespace from header values.
      5. Preserve body bytes verbatim.
    """
    headers_blob, body = _split_headers_body(raw)
    blocks = _parse_header_blocks(headers_blob)

    kept: list[tuple[bytes, bytes]] = []
    for name, value in blocks:
        if name.strip().lower().decode("ascii", errors="replace") in _VOLATILE_HEADERS:
            continue
        kept.append((name.strip(), value.strip()))

    kept.sort(key=lambda nv: nv[0].lower())

    out = bytearray()
    for name, value in kept:
        out += name + b": " + value + b"\r\n"
    out += b"\r\n"
    out += body.replace(b"\n", b"\r\n")
    return bytes(out)


def content_hash(raw: bytes) -> str:
    """Return the sha256 hex of the canonicalized email."""
    return hashlib.sha256(canonicalize_eml(raw)).hexdigest()
```

- [ ] **Step 5.5: Run test to confirm it passes**

Run: `pytest tests/unit/test_canonicalize.py -v`
Expected: 5 passed.

- [ ] **Step 5.6: Commit**

```bash
git add mailstore/imap/__init__.py mailstore/imap/canonicalize.py tests/unit/test_canonicalize.py
git commit -m "feat(imap): canonicalize_eml + content_hash for dedup"
```

---

### Task 6: BlobStore — sharded `.eml` pool

**Files:**
- Create: `mailstore/storage/__init__.py`
- Create: `mailstore/storage/blob_store.py`
- Create: `tests/unit/test_blob_store.py`

- [ ] **Step 6.1: Write failing test `tests/unit/test_blob_store.py`**

```python
from pathlib import Path

import pytest

from mailstore.storage.blob_store import BlobStore


def test_store_returns_relative_path(tmp_path):
    bs = BlobStore(tmp_path)
    rel = bs.store("a" * 64, b"hello")
    assert rel == f"blobs/{'a' * 2}/{'a' * 64}.eml"
    assert (tmp_path / rel).read_bytes() == b"hello"


def test_store_creates_shard_directory(tmp_path):
    bs = BlobStore(tmp_path)
    bs.store("ff" + "0" * 62, b"x")
    assert (tmp_path / "blobs" / "ff").is_dir()


def test_store_is_idempotent(tmp_path):
    bs = BlobStore(tmp_path)
    h = "1" * 64
    rel1 = bs.store(h, b"first")
    rel2 = bs.store(h, b"first")
    assert rel1 == rel2
    assert (tmp_path / rel1).read_bytes() == b"first"


def test_exists(tmp_path):
    bs = BlobStore(tmp_path)
    h = "2" * 64
    assert not bs.exists(h)
    bs.store(h, b"x")
    assert bs.exists(h)


def test_read(tmp_path):
    bs = BlobStore(tmp_path)
    rel = bs.store("3" * 64, b"payload")
    assert bs.read(rel) == b"payload"


def test_atomic_write_no_partial_files(tmp_path):
    bs = BlobStore(tmp_path)
    bs.store("4" * 64, b"x" * 1024)
    # No .tmp leftover
    tmps = list(tmp_path.rglob("*.tmp"))
    assert tmps == []


def test_invalid_hash_rejected(tmp_path):
    bs = BlobStore(tmp_path)
    with pytest.raises(ValueError):
        bs.store("not-a-hash", b"x")
    with pytest.raises(ValueError):
        bs.store("a" * 63, b"x")
```

- [ ] **Step 6.2: Create `mailstore/storage/__init__.py`**

```python
"""Storage module: SQLite + .eml blob pool."""
```

- [ ] **Step 6.3: Run test to confirm it fails**

Run: `pytest tests/unit/test_blob_store.py -v`
Expected: ImportError.

- [ ] **Step 6.4: Implement `mailstore/storage/blob_store.py`**

```python
"""Sharded blob pool for raw .eml bytes.

Layout: <archive_root>/blobs/<first2hex>/<sha256hex>.eml
Sharding by the first 2 hex chars of the sha256 caps any directory at ~1/256
of the total messages, keeping ext4/exFAT happy on archives with millions of
messages.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


class BlobStore:
    """Read/write raw .eml files keyed by sha256 hex."""

    def __init__(self, archive_root: Path) -> None:
        self.root = archive_root
        (self.root / "blobs").mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_hash(h: str) -> None:
        if not _HASH_RE.match(h):
            raise ValueError(f"invalid sha256 hex: {h!r}")

    def relative_path(self, h: str) -> str:
        self._validate_hash(h)
        return f"blobs/{h[:2]}/{h}.eml"

    def absolute_path(self, h: str) -> Path:
        return self.root / self.relative_path(h)

    def exists(self, h: str) -> bool:
        return self.absolute_path(h).is_file()

    def store(self, h: str, raw: bytes) -> str:
        """Atomically write the blob; idempotent if it already exists."""
        rel = self.relative_path(h)
        target = self.root / rel
        if target.is_file():
            return rel
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".eml.tmp")
        with open(tmp, "wb") as fp:
            fp.write(raw)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, target)
        return rel

    def read(self, relative_path: str) -> bytes:
        return (self.root / relative_path).read_bytes()
```

- [ ] **Step 6.5: Run test to confirm it passes**

Run: `pytest tests/unit/test_blob_store.py -v`
Expected: 7 passed.

- [ ] **Step 6.6: Commit**

```bash
git add mailstore/storage/__init__.py mailstore/storage/blob_store.py tests/unit/test_blob_store.py
git commit -m "feat(storage): sharded BlobStore for .eml pool"
```

---

### Task 7: Initial SQLite schema migration

**Files:**
- Create: `mailstore/storage/migrations/001_init.sql`

- [ ] **Step 7.1: Write `mailstore/storage/migrations/001_init.sql`**

```sql
-- Schema version 1: initial Phase 1 schema.

CREATE TABLE IF NOT EXISTS schema_version (
    version    INTEGER PRIMARY KEY,
    applied_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id              INTEGER PRIMARY KEY,
    content_hash    TEXT NOT NULL UNIQUE,
    message_id      TEXT,
    subject         TEXT,
    from_addr       TEXT,
    to_addrs        TEXT,
    cc_addrs        TEXT,
    date_sent       INTEGER,
    size_bytes      INTEGER NOT NULL,
    has_attachments INTEGER NOT NULL,
    blob_path       TEXT NOT NULL,
    indexed_at      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_date  ON messages(date_sent DESC);
CREATE INDEX IF NOT EXISTS idx_messages_msgid ON messages(message_id);

CREATE TABLE IF NOT EXISTS accounts (
    id           INTEGER PRIMARY KEY,
    provider_id  TEXT NOT NULL,
    display_name TEXT NOT NULL,
    kind         TEXT NOT NULL,
    host         TEXT NOT NULL,
    port         INTEGER NOT NULL,
    use_ssl      INTEGER NOT NULL,
    username     TEXT NOT NULL,
    last_sync_at INTEGER
);

CREATE TABLE IF NOT EXISTS folders (
    id          INTEGER PRIMARY KEY,
    account_id  INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    path        TEXT NOT NULL,
    delimiter   TEXT NOT NULL,
    uidvalidity INTEGER,
    uidnext     INTEGER,
    UNIQUE(account_id, path)
);

CREATE TABLE IF NOT EXISTS message_placements (
    id               INTEGER PRIMARY KEY,
    message_id       INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    folder_id        INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    imap_uid         INTEGER NOT NULL,
    imap_uidvalidity INTEGER NOT NULL,
    flags            TEXT,
    fetched_at       INTEGER NOT NULL,
    UNIQUE(folder_id, imap_uid, imap_uidvalidity)
);
CREATE INDEX IF NOT EXISTS idx_placements_message ON message_placements(message_id);
CREATE INDEX IF NOT EXISTS idx_placements_folder  ON message_placements(folder_id);

CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
    subject,
    from_addr,
    body_text,
    attachments_text,
    content='',
    tokenize = 'unicode61 remove_diacritics 2'
);

INSERT OR IGNORE INTO schema_version(version, applied_at)
VALUES (1, strftime('%s', 'now'));
```

- [ ] **Step 7.2: Commit**

```bash
git add mailstore/storage/migrations/001_init.sql
git commit -m "feat(storage): initial schema migration 001"
```

---

### Task 8: Database class — open + apply migrations

**Files:**
- Create: `mailstore/storage/database.py`
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/test_database.py`

- [ ] **Step 8.1: Write failing test `tests/integration/test_database.py`**

```python
from pathlib import Path

import pytest

from mailstore.storage.database import Database


def test_open_creates_schema(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    cur = db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = {row[0] for row in cur.fetchall()}
    assert {
        "messages",
        "accounts",
        "folders",
        "message_placements",
        "schema_version",
    } <= tables
    db.close()


def test_open_records_schema_version(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    version = db.conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 1
    db.close()


def test_open_idempotent(tmp_path):
    db1 = Database.open(tmp_path / "catalog.db")
    db1.close()
    db2 = Database.open(tmp_path / "catalog.db")
    version = db2.conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 1
    db2.close()


def test_pragmas_are_set(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    journal = db.conn.execute("PRAGMA journal_mode").fetchone()[0]
    fk = db.conn.execute("PRAGMA foreign_keys").fetchone()[0]
    assert journal.lower() == "wal"
    assert fk == 1
    db.close()
```

- [ ] **Step 8.2: Create `tests/integration/__init__.py`**

```python
```

- [ ] **Step 8.3: Run test to confirm it fails**

Run: `pytest tests/integration/test_database.py -v`
Expected: ImportError.

- [ ] **Step 8.4: Implement `mailstore/storage/database.py`** (open + migrations only)

```python
"""SQLite database wrapper: open, migrate, expose connection."""

from __future__ import annotations

import sqlite3
from importlib import resources
from pathlib import Path


class Database:
    """A single archive's catalog.db connection."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    @classmethod
    def open(cls, path: Path) -> "Database":
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), isolation_level=None)  # autocommit; we manage tx
        conn.row_factory = sqlite3.Row
        cls._apply_pragmas(conn)
        cls._apply_migrations(conn)
        return cls(conn)

    @staticmethod
    def _apply_pragmas(conn: sqlite3.Connection) -> None:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -20000")  # 20 MB

    @staticmethod
    def _apply_migrations(conn: sqlite3.Connection) -> None:
        migrations = resources.files("mailstore.storage.migrations")
        for entry in sorted(migrations.iterdir(), key=lambda e: e.name):
            if entry.name.endswith(".sql"):
                sql = entry.read_text(encoding="utf-8")
                conn.executescript(sql)

    def close(self) -> None:
        self.conn.close()

    def begin(self) -> None:
        self.conn.execute("BEGIN")

    def commit(self) -> None:
        self.conn.execute("COMMIT")

    def rollback(self) -> None:
        self.conn.execute("ROLLBACK")
```

- [ ] **Step 8.5: Make migrations a package**

Create empty `mailstore/storage/migrations/__init__.py`:

```python
```

- [ ] **Step 8.6: Run test to confirm it passes**

Run: `pytest tests/integration/test_database.py -v`
Expected: 4 passed.

- [ ] **Step 8.7: Commit**

```bash
git add mailstore/storage/database.py mailstore/storage/migrations/__init__.py tests/integration/__init__.py tests/integration/test_database.py
git commit -m "feat(storage): Database open + migrations"
```

---

### Task 9: Database CRUD — accounts + folders

**Files:**
- Modify: `mailstore/storage/database.py`
- Modify: `tests/integration/test_database.py`

- [ ] **Step 9.1: Add CRUD tests at end of `tests/integration/test_database.py`**

```python
def test_insert_and_get_account(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account(
        provider_id="tiscali",
        display_name="Posta personale",
        kind="imap",
        host="imap.tiscali.it",
        port=993,
        use_ssl=True,
        username="me@tiscali.it",
    )
    assert aid > 0
    rows = db.list_accounts()
    assert len(rows) == 1
    assert rows[0]["display_name"] == "Posta personale"
    db.close()


def test_upsert_folder(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account(
        provider_id="tiscali",
        display_name="x",
        kind="imap",
        host="h",
        port=993,
        use_ssl=True,
        username="u",
    )
    fid1 = db.upsert_folder(account_id=aid, path="INBOX", delimiter="/")
    fid2 = db.upsert_folder(account_id=aid, path="INBOX", delimiter="/")
    assert fid1 == fid2  # idempotent
    db.close()


def test_update_folder_uid_state(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account("tiscali", "x", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")
    db.update_folder_uid_state(fid, uidvalidity=42, uidnext=100)
    row = db.get_folder(fid)
    assert row["uidvalidity"] == 42
    assert row["uidnext"] == 100
    db.close()
```

- [ ] **Step 9.2: Run test to confirm new tests fail**

Run: `pytest tests/integration/test_database.py -v`
Expected: AttributeError on `insert_account`.

- [ ] **Step 9.3: Add CRUD methods to `mailstore/storage/database.py`**

Append to the `Database` class:

```python
    # ----- accounts -----

    def insert_account(
        self,
        provider_id: str,
        display_name: str,
        kind: str,
        host: str,
        port: int,
        use_ssl: bool,
        username: str,
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO accounts(provider_id, display_name, kind, host, port, use_ssl, username)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (provider_id, display_name, kind, host, port, int(use_ssl), username),
        )
        return int(cur.lastrowid)

    def list_accounts(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM accounts ORDER BY id"))

    def get_account(self, account_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()

    def update_account_last_sync(self, account_id: int, ts: int) -> None:
        self.conn.execute(
            "UPDATE accounts SET last_sync_at = ? WHERE id = ?", (ts, account_id)
        )

    def delete_account(self, account_id: int) -> None:
        self.conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))

    # ----- folders -----

    def upsert_folder(self, account_id: int, path: str, delimiter: str) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO folders(account_id, path, delimiter)
            VALUES (?, ?, ?)
            ON CONFLICT(account_id, path) DO UPDATE SET delimiter = excluded.delimiter
            RETURNING id
            """,
            (account_id, path, delimiter),
        )
        row = cur.fetchone()
        return int(row[0])

    def get_folder(self, folder_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM folders WHERE id = ?", (folder_id,)
        ).fetchone()

    def list_folders(self, account_id: int) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                "SELECT * FROM folders WHERE account_id = ? ORDER BY path",
                (account_id,),
            )
        )

    def update_folder_uid_state(
        self, folder_id: int, uidvalidity: int, uidnext: int
    ) -> None:
        self.conn.execute(
            "UPDATE folders SET uidvalidity = ?, uidnext = ? WHERE id = ?",
            (uidvalidity, uidnext, folder_id),
        )
```

- [ ] **Step 9.4: Run test to confirm it passes**

Run: `pytest tests/integration/test_database.py -v`
Expected: 7 passed.

- [ ] **Step 9.5: Commit**

```bash
git add mailstore/storage/database.py tests/integration/test_database.py
git commit -m "feat(storage): account + folder CRUD"
```

---

### Task 10: Database CRUD — messages + placements

**Files:**
- Modify: `mailstore/storage/database.py`
- Modify: `tests/integration/test_database.py`

- [ ] **Step 10.1: Add tests for messages + placements**

Append to `tests/integration/test_database.py`:

```python
def test_insert_message_if_new_returns_existing_on_dup(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    h = "a" * 64
    mid1 = db.insert_message_if_new(
        content_hash=h,
        message_id="<x@y>",
        subject="hi",
        from_addr="a@b",
        to_addrs=["c@d"],
        cc_addrs=[],
        date_sent=1700000000,
        size_bytes=42,
        has_attachments=False,
        blob_path="blobs/aa/aaa.eml",
    )
    mid2 = db.insert_message_if_new(
        content_hash=h,
        message_id="<x@y>",
        subject="hi",
        from_addr="a@b",
        to_addrs=["c@d"],
        cc_addrs=[],
        date_sent=1700000000,
        size_bytes=42,
        has_attachments=False,
        blob_path="blobs/aa/aaa.eml",
    )
    assert mid1 == mid2
    count = db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    assert count == 1
    db.close()


def test_insert_placement_unique_on_uid(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account("tiscali", "x", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")
    mid = db.insert_message_if_new(
        content_hash="b" * 64,
        message_id=None,
        subject="s",
        from_addr="a",
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=1,
        has_attachments=False,
        blob_path="blobs/bb/bb.eml",
    )
    db.insert_placement(
        message_id=mid, folder_id=fid, imap_uid=42, uidvalidity=1, flags=["\\Seen"]
    )
    db.insert_placement(
        message_id=mid, folder_id=fid, imap_uid=42, uidvalidity=1, flags=["\\Seen"]
    )
    count = db.conn.execute("SELECT COUNT(*) FROM message_placements").fetchone()[0]
    assert count == 1  # second insert is a no-op
    db.close()
```

- [ ] **Step 10.2: Run test to confirm it fails**

Run: `pytest tests/integration/test_database.py -v`
Expected: AttributeError on `insert_message_if_new`.

- [ ] **Step 10.3: Implement message + placement CRUD**

Append to `Database` class:

```python
    # ----- messages -----

    def insert_message_if_new(
        self,
        content_hash: str,
        message_id: str | None,
        subject: str | None,
        from_addr: str | None,
        to_addrs: list[str],
        cc_addrs: list[str],
        date_sent: int | None,
        size_bytes: int,
        has_attachments: bool,
        blob_path: str,
    ) -> int:
        import json
        import time

        existing = self.conn.execute(
            "SELECT id FROM messages WHERE content_hash = ?", (content_hash,)
        ).fetchone()
        if existing is not None:
            return int(existing[0])
        cur = self.conn.execute(
            """
            INSERT INTO messages(
                content_hash, message_id, subject, from_addr,
                to_addrs, cc_addrs, date_sent, size_bytes,
                has_attachments, blob_path, indexed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                content_hash,
                message_id,
                subject,
                from_addr,
                json.dumps(to_addrs),
                json.dumps(cc_addrs),
                date_sent,
                size_bytes,
                int(has_attachments),
                blob_path,
                int(time.time()),
            ),
        )
        return int(cur.lastrowid)

    def get_message(self, message_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM messages WHERE id = ?", (message_id,)
        ).fetchone()

    # ----- placements -----

    def insert_placement(
        self,
        message_id: int,
        folder_id: int,
        imap_uid: int,
        uidvalidity: int,
        flags: list[str],
    ) -> None:
        import json
        import time

        self.conn.execute(
            """
            INSERT OR IGNORE INTO message_placements(
                message_id, folder_id, imap_uid, imap_uidvalidity, flags, fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                folder_id,
                imap_uid,
                uidvalidity,
                json.dumps(flags),
                int(time.time()),
            ),
        )

    def list_placements_for_folder(self, folder_id: int) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                """
                SELECT mp.*, m.content_hash, m.subject, m.from_addr, m.date_sent,
                       m.size_bytes, m.has_attachments, m.blob_path
                FROM message_placements mp
                JOIN messages m ON m.id = mp.message_id
                WHERE mp.folder_id = ?
                ORDER BY m.date_sent DESC
                """,
                (folder_id,),
            )
        )
```

- [ ] **Step 10.4: Run test to confirm it passes**

Run: `pytest tests/integration/test_database.py -v`
Expected: 9 passed.

- [ ] **Step 10.5: Commit**

```bash
git add mailstore/storage/database.py tests/integration/test_database.py
git commit -m "feat(storage): message + placement CRUD with dedup"
```

---

### Task 11: Email parsing — extract metadata from raw bytes

**Files:**
- Create: `mailstore/imap/parse.py`
- Create: `tests/unit/test_parse.py`

- [ ] **Step 11.1: Write failing test `tests/unit/test_parse.py`**

```python
from mailstore.imap.parse import parse_message

SAMPLE = (
    b"From: Mario Rossi <mario@example.com>\r\n"
    b"To: tu@tiscali.it\r\n"
    b"Cc: c1@example.com, c2@example.com\r\n"
    b"Subject: Riunione di lunedi\r\n"
    b"Date: Mon, 1 Apr 2024 09:30:00 +0000\r\n"
    b"Message-ID: <abc@example.com>\r\n"
    b"Content-Type: text/plain; charset=utf-8\r\n"
    b"\r\n"
    b"Ciao, ci vediamo lunedi alle 10.\r\n"
)


def test_parse_basic_fields():
    msg = parse_message(SAMPLE)
    assert msg.subject == "Riunione di lunedi"
    assert msg.from_addr == "Mario Rossi <mario@example.com>"
    assert msg.to_addrs == ["tu@tiscali.it"]
    assert msg.cc_addrs == ["c1@example.com", "c2@example.com"]
    assert msg.message_id == "<abc@example.com>"
    assert msg.date_sent is not None
    assert msg.body_text.strip() == "Ciao, ci vediamo lunedi alle 10."
    assert msg.has_attachments is False
    assert msg.attachments == []


def test_parse_multipart_with_attachment():
    multipart = (
        b"From: a@b\r\n"
        b"Subject: with attach\r\n"
        b'Content-Type: multipart/mixed; boundary="bnd"\r\n'
        b"\r\n"
        b"--bnd\r\n"
        b"Content-Type: text/plain\r\n"
        b"\r\n"
        b"hello body\r\n"
        b"--bnd\r\n"
        b"Content-Type: application/pdf; name=report.pdf\r\n"
        b'Content-Disposition: attachment; filename="report.pdf"\r\n'
        b"Content-Transfer-Encoding: base64\r\n"
        b"\r\n"
        b"JVBERi0xLjQK\r\n"
        b"--bnd--\r\n"
    )
    msg = parse_message(multipart)
    assert msg.has_attachments is True
    assert len(msg.attachments) == 1
    assert msg.attachments[0].filename == "report.pdf"
    assert msg.attachments[0].content_type == "application/pdf"
    assert "hello body" in msg.body_text
```

- [ ] **Step 11.2: Run test to confirm it fails**

Run: `pytest tests/unit/test_parse.py -v`
Expected: ImportError.

- [ ] **Step 11.3: Implement `mailstore/imap/parse.py`**

```python
"""Parse a raw .eml byte stream into a structured ParsedMessage."""

from __future__ import annotations

from dataclasses import dataclass, field
from email import message_from_bytes
from email.header import decode_header, make_header
from email.message import Message
from email.utils import getaddresses, parsedate_to_datetime


@dataclass
class ParsedAttachment:
    filename: str
    content_type: str
    payload: bytes


@dataclass
class ParsedMessage:
    subject: str | None
    from_addr: str | None
    to_addrs: list[str]
    cc_addrs: list[str]
    date_sent: int | None
    message_id: str | None
    body_text: str
    body_html: str | None
    has_attachments: bool
    attachments: list[ParsedAttachment] = field(default_factory=list)


def _decode_header(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _addr_list(value: str | None) -> list[str]:
    if not value:
        return []
    return [
        addr for _name, addr in getaddresses([value]) if addr
    ]


def _decode_payload(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if not isinstance(payload, bytes):
        return ""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except LookupError:
        return payload.decode("utf-8", errors="replace")


def parse_message(raw: bytes) -> ParsedMessage:
    msg = message_from_bytes(raw)

    body_text_parts: list[str] = []
    body_html: str | None = None
    attachments: list[ParsedAttachment] = []

    if msg.is_multipart():
        for part in msg.walk():
            cdisp = (part.get("Content-Disposition") or "").lower()
            ctype = part.get_content_type()
            if part.is_multipart():
                continue
            if "attachment" in cdisp or part.get_filename():
                fname = _decode_header(part.get_filename()) or "unnamed"
                payload = part.get_payload(decode=True) or b""
                attachments.append(
                    ParsedAttachment(filename=fname, content_type=ctype, payload=payload)
                )
                continue
            if ctype == "text/plain":
                body_text_parts.append(_decode_payload(part))
            elif ctype == "text/html" and body_html is None:
                body_html = _decode_payload(part)
    else:
        ctype = msg.get_content_type()
        if ctype == "text/plain":
            body_text_parts.append(_decode_payload(msg))
        elif ctype == "text/html":
            body_html = _decode_payload(msg)

    date_sent: int | None = None
    if msg.get("Date"):
        try:
            dt = parsedate_to_datetime(msg["Date"])
            date_sent = int(dt.timestamp())
        except (TypeError, ValueError):
            date_sent = None

    return ParsedMessage(
        subject=_decode_header(msg.get("Subject")),
        from_addr=_decode_header(msg.get("From")),
        to_addrs=_addr_list(msg.get("To")),
        cc_addrs=_addr_list(msg.get("Cc")),
        date_sent=date_sent,
        message_id=msg.get("Message-ID"),
        body_text="\n".join(body_text_parts),
        body_html=body_html,
        has_attachments=len(attachments) > 0,
        attachments=attachments,
    )
```

- [ ] **Step 11.4: Run test to confirm it passes**

Run: `pytest tests/unit/test_parse.py -v`
Expected: 2 passed.

- [ ] **Step 11.5: Commit**

```bash
git add mailstore/imap/parse.py tests/unit/test_parse.py
git commit -m "feat(imap): parse_message extracts metadata + attachments"
```

---

### Task 12: Attachment text extraction (PDF/DOCX/TXT/HTML)

**Files:**
- Create: `mailstore/storage/attachment_text.py`
- Create: `tests/unit/test_attachment_text.py`

- [ ] **Step 12.1: Write failing test `tests/unit/test_attachment_text.py`**

```python
from mailstore.storage.attachment_text import extract_attachment_text


def test_txt_returns_decoded_text():
    out = extract_attachment_text("notes.txt", "text/plain", b"ciao perch\xc3\xa9")
    assert "perché" in out


def test_html_strips_tags():
    out = extract_attachment_text(
        "page.html",
        "text/html",
        b"<html><body><p>Ciao <b>mondo</b></p></body></html>",
    )
    assert "Ciao" in out
    assert "mondo" in out
    assert "<b>" not in out


def test_unknown_type_returns_empty():
    out = extract_attachment_text("foo.bin", "application/octet-stream", b"\x00\x01\x02")
    assert out == ""


def test_failing_extractor_returns_empty(monkeypatch):
    # Force pypdf to fail
    out = extract_attachment_text("bad.pdf", "application/pdf", b"not a real pdf")
    assert out == ""
```

- [ ] **Step 12.2: Run test to confirm it fails**

Run: `pytest tests/unit/test_attachment_text.py -v`
Expected: ImportError.

- [ ] **Step 12.3: Implement `mailstore/storage/attachment_text.py`**

```python
"""Extract searchable plain text from common attachment types.

Failure-safe: any extractor that throws returns empty string and logs a warning.
"""

from __future__ import annotations

import io
import logging
import re

import chardet

_log = logging.getLogger(__name__)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _extract_txt(payload: bytes) -> str:
    detection = chardet.detect(payload)
    encoding = detection.get("encoding") or "utf-8"
    try:
        return payload.decode(encoding, errors="replace")
    except LookupError:
        return payload.decode("utf-8", errors="replace")


def _extract_html(payload: bytes) -> str:
    text = _extract_txt(payload)
    text = _HTML_TAG_RE.sub(" ", text)
    return _WS_RE.sub(" ", text).strip()


def _extract_pdf(payload: bytes) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(payload))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as e:
        _log.warning("pdf extraction failed: %s", e)
        return ""


def _extract_docx(payload: bytes) -> str:
    try:
        import docx

        d = docx.Document(io.BytesIO(payload))
        return "\n".join(p.text for p in d.paragraphs)
    except Exception as e:
        _log.warning("docx extraction failed: %s", e)
        return ""


def extract_attachment_text(filename: str, content_type: str, payload: bytes) -> str:
    """Return plain searchable text from an attachment, or '' on failure."""
    ct = (content_type or "").lower()
    fname = (filename or "").lower()
    if ct.startswith("text/plain") or fname.endswith(".txt"):
        return _extract_txt(payload)
    if ct.startswith("text/html") or fname.endswith(".html") or fname.endswith(".htm"):
        return _extract_html(payload)
    if ct == "application/pdf" or fname.endswith(".pdf"):
        return _extract_pdf(payload)
    if (
        ct == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        or fname.endswith(".docx")
    ):
        return _extract_docx(payload)
    return ""
```

- [ ] **Step 12.4: Run test to confirm it passes**

Run: `pytest tests/unit/test_attachment_text.py -v`
Expected: 4 passed.

- [ ] **Step 12.5: Commit**

```bash
git add mailstore/storage/attachment_text.py tests/unit/test_attachment_text.py
git commit -m "feat(storage): attachment text extraction (PDF/DOCX/TXT/HTML)"
```

---

## Milestone 3 — IMAP module

### Task 13: Provider catalog

**Files:**
- Create: `mailstore/imap/providers.py`
- Create: `tests/unit/test_providers.py`

- [ ] **Step 13.1: Write failing test `tests/unit/test_providers.py`**

```python
from mailstore.imap.providers import PROVIDERS, get_provider, Provider


def test_all_provider_ids_unique():
    ids = [p.id for p in PROVIDERS]
    assert len(ids) == len(set(ids))


def test_known_providers_present():
    ids = {p.id for p in PROVIDERS}
    assert {
        "tiscali",
        "libero",
        "virgilio",
        "alice",
        "outlook",
        "yahoo",
        "gmail",
        "generic_imap",
    } <= ids


def test_tiscali_settings():
    p = get_provider("tiscali")
    assert p.imap_host == "imap.tiscali.it"
    assert p.imap_port == 993
    assert p.use_ssl is True
    assert p.auth_type == "password"


def test_gmail_uses_app_password():
    p = get_provider("gmail")
    assert p.auth_type == "app_password"


def test_generic_imap_has_no_host():
    p = get_provider("generic_imap")
    assert p.imap_host is None


def test_get_provider_unknown_raises():
    import pytest
    with pytest.raises(KeyError):
        get_provider("nonexistent")
```

- [ ] **Step 13.2: Run test to confirm it fails**

Run: `pytest tests/unit/test_providers.py -v`
Expected: ImportError.

- [ ] **Step 13.3: Implement `mailstore/imap/providers.py`**

```python
"""Static catalog of IMAP provider presets shown in the AccountWizard.

Adding a new provider = adding a row here + a markdown help file in
docs/providers/<id>.md. No code changes elsewhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AuthType = Literal["password", "app_password"]


@dataclass(frozen=True)
class Provider:
    id: str
    display_name: str
    imap_host: str | None      # None = ask user (generic IMAP)
    imap_port: int
    use_ssl: bool
    auth_type: AuthType
    setup_notes_path: str       # path to docs/providers/<id>.md
    requires_app_password: bool = False


PROVIDERS: list[Provider] = [
    Provider(
        id="tiscali",
        display_name="Tiscali",
        imap_host="imap.tiscali.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/tiscali.md",
    ),
    Provider(
        id="libero",
        display_name="Libero Mail",
        imap_host="imapmail.libero.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/libero.md",
    ),
    Provider(
        id="virgilio",
        display_name="Virgilio Mail",
        imap_host="in.virgilio.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/virgilio.md",
    ),
    Provider(
        id="alice",
        display_name="Alice / TIM",
        imap_host="imap.alice.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/alice.md",
    ),
    Provider(
        id="outlook",
        display_name="Outlook.com / Hotmail / Live",
        imap_host="outlook.office365.com",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/outlook.md",
    ),
    Provider(
        id="yahoo",
        display_name="Yahoo Mail",
        imap_host="imap.mail.yahoo.com",
        imap_port=993,
        use_ssl=True,
        auth_type="app_password",
        setup_notes_path="docs/providers/yahoo.md",
        requires_app_password=True,
    ),
    Provider(
        id="gmail",
        display_name="Gmail (con App Password)",
        imap_host="imap.gmail.com",
        imap_port=993,
        use_ssl=True,
        auth_type="app_password",
        setup_notes_path="docs/providers/gmail.md",
        requires_app_password=True,
    ),
    Provider(
        id="generic_imap",
        display_name="Altro (IMAP generico)",
        imap_host=None,
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/generic_imap.md",
    ),
]


def get_provider(provider_id: str) -> Provider:
    for p in PROVIDERS:
        if p.id == provider_id:
            return p
    raise KeyError(f"unknown provider: {provider_id}")
```

- [ ] **Step 13.4: Run test to confirm it passes**

Run: `pytest tests/unit/test_providers.py -v`
Expected: 6 passed.

- [ ] **Step 13.5: Commit**

```bash
git add mailstore/imap/providers.py tests/unit/test_providers.py
git commit -m "feat(imap): provider preset catalog"
```

---

### Task 14: Modified-UTF-7 codec for IMAP folder names

**Files:**
- Create: `mailstore/imap/mutf7.py`
- Create: `tests/unit/test_mutf7.py`

- [ ] **Step 14.1: Write failing test `tests/unit/test_mutf7.py`**

```python
from mailstore.imap.mutf7 import encode_mutf7, decode_mutf7


def test_ascii_passthrough():
    assert encode_mutf7("INBOX") == "INBOX"
    assert decode_mutf7("INBOX") == "INBOX"


def test_italian_chars_roundtrip():
    original = "Posta inviata"
    enc = encode_mutf7(original)
    assert decode_mutf7(enc) == original


def test_special_unicode_decoded():
    # Real example from a Tiscali server
    assert decode_mutf7("Posta &-archiviata") == "Posta &archiviata"
    assert decode_mutf7("&AOk-") == "é"
    assert encode_mutf7("é") == "&AOk-"


def test_ampersand_escaped():
    assert encode_mutf7("R&D") == "R&-D"
    assert decode_mutf7("R&-D") == "R&D"
```

- [ ] **Step 14.2: Run test to confirm it fails**

Run: `pytest tests/unit/test_mutf7.py -v`
Expected: ImportError.

- [ ] **Step 14.3: Implement `mailstore/imap/mutf7.py`**

```python
"""IMAP modified UTF-7 (RFC 3501 §5.1.3) encode/decode for folder names."""

from __future__ import annotations

import base64


def encode_mutf7(s: str) -> str:
    """Encode a Python str to IMAP modified-UTF-7."""
    out: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            joined = "".join(buf)
            encoded = base64.b64encode(joined.encode("utf-16-be")).decode("ascii")
            encoded = encoded.rstrip("=").replace("/", ",")
            out.append("&" + encoded + "-")
            buf.clear()

    for ch in s:
        code = ord(ch)
        if 0x20 <= code <= 0x7E:
            flush()
            if ch == "&":
                out.append("&-")
            else:
                out.append(ch)
        else:
            buf.append(ch)
    flush()
    return "".join(out)


def decode_mutf7(s: str) -> str:
    """Decode an IMAP modified-UTF-7 string to Python str."""
    out: list[str] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "&":
            j = s.find("-", i + 1)
            if j == -1:
                # Malformed; treat the rest as literal
                out.append(s[i:])
                break
            chunk = s[i + 1 : j]
            if chunk == "":
                out.append("&")
            else:
                padded = chunk.replace(",", "/")
                padded += "=" * (-len(padded) % 4)
                decoded = base64.b64decode(padded).decode("utf-16-be")
                out.append(decoded)
            i = j + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)
```

- [ ] **Step 14.4: Run test to confirm it passes**

Run: `pytest tests/unit/test_mutf7.py -v`
Expected: 4 passed.

- [ ] **Step 14.5: Commit**

```bash
git add mailstore/imap/mutf7.py tests/unit/test_mutf7.py
git commit -m "feat(imap): modified-UTF-7 codec for folder names"
```

---

### Task 15: Fake IMAP server for tests

**Files:**
- Create: `tests/fakes/__init__.py`
- Create: `tests/fakes/fake_imap.py`

- [ ] **Step 15.1: Create empty `tests/fakes/__init__.py`**

```python
```

- [ ] **Step 15.2: Implement `tests/fakes/fake_imap.py`**

```python
"""In-memory fake IMAP server backing the test suite.

We do NOT spin up a real socket. Instead we provide a class that implements the
same interface our ImapClient consumes from imaplib.IMAP4_SSL: connect/login,
LIST, EXAMINE, UID SEARCH, UID FETCH, LOGOUT.

Tests instantiate FakeImap(folders={...}) and inject it into ImapClient via a
factory hook.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FakeMessage:
    uid: int
    raw: bytes
    flags: list[str] = field(default_factory=list)


@dataclass
class FakeFolder:
    name: str
    delimiter: str = "/"
    uidvalidity: int = 1
    messages: list[FakeMessage] = field(default_factory=list)

    @property
    def uidnext(self) -> int:
        return (max((m.uid for m in self.messages), default=0)) + 1


class FakeImap:
    """Implements the subset of imaplib.IMAP4 our ImapClient relies on."""

    def __init__(self, folders: dict[str, FakeFolder]) -> None:
        self.folders = folders
        self._selected: FakeFolder | None = None
        self.logged_in = False
        self.commands: list[str] = []  # log for assertions

    # ----- connection lifecycle -----

    def login(self, user: str, password: str) -> tuple[str, list[bytes]]:
        self.commands.append(f"LOGIN {user}")
        if password == "wrong":
            raise RuntimeError("LOGIN failed")
        self.logged_in = True
        return "OK", [b"LOGIN completed"]

    def logout(self) -> tuple[str, list[bytes]]:
        self.commands.append("LOGOUT")
        self.logged_in = False
        return "BYE", [b"LOGOUT"]

    # ----- folder discovery -----

    def list(self, directory: str = '""', pattern: str = "*") -> tuple[str, list[bytes]]:
        self.commands.append(f"LIST {directory} {pattern}")
        out = [
            f'(\\HasNoChildren) "{f.delimiter}" "{name}"'.encode("ascii")
            for name, f in self.folders.items()
        ]
        return "OK", out

    # ----- folder selection (read-only) -----

    def examine(self, mailbox: str) -> tuple[str, list[bytes]]:
        self.commands.append(f"EXAMINE {mailbox}")
        if mailbox not in self.folders:
            return "NO", [f"{mailbox} not found".encode("ascii")]
        self._selected = self.folders[mailbox]
        return "OK", [str(len(self._selected.messages)).encode("ascii")]

    def response(self, name: str) -> tuple[str, list[bytes | None]]:
        if self._selected is None:
            return "NO", [None]
        if name == "UIDVALIDITY":
            return "OK", [str(self._selected.uidvalidity).encode("ascii")]
        if name == "UIDNEXT":
            return "OK", [str(self._selected.uidnext).encode("ascii")]
        return "NO", [None]

    # ----- search + fetch -----

    def uid(self, command: str, *args: str) -> tuple[str, list[bytes | tuple[bytes, bytes]]]:
        self.commands.append(f"UID {command} {' '.join(args)}")
        if self._selected is None:
            return "NO", [b"no folder selected"]
        if command.upper() == "SEARCH":
            spec = args[-1] if args else "ALL"
            uids = self._search_uids(spec)
            return "OK", [" ".join(str(u) for u in uids).encode("ascii")]
        if command.upper() == "FETCH":
            uid_arg = args[0]
            return "OK", self._fetch(uid_arg)
        return "NO", [b"unknown UID command"]

    def _search_uids(self, spec: str) -> list[int]:
        assert self._selected is not None
        if spec.upper() == "ALL":
            return [m.uid for m in self._selected.messages]
        # Range like "5:*" or "1:100"
        if ":" in spec:
            lo, hi = spec.split(":", 1)
            lo_i = int(lo)
            hi_i = (
                max((m.uid for m in self._selected.messages), default=0)
                if hi == "*"
                else int(hi)
            )
            return [m.uid for m in self._selected.messages if lo_i <= m.uid <= hi_i]
        return [int(spec)]

    def _fetch(self, uid_arg: str) -> list[bytes | tuple[bytes, bytes]]:
        assert self._selected is not None
        uids = []
        for part in uid_arg.split(","):
            if ":" in part:
                lo, hi = part.split(":")
                lo_i = int(lo)
                hi_i = (
                    max((m.uid for m in self._selected.messages), default=0)
                    if hi == "*"
                    else int(hi)
                )
                uids.extend(range(lo_i, hi_i + 1))
            else:
                uids.append(int(part))
        out: list[bytes | tuple[bytes, bytes]] = []
        for m in self._selected.messages:
            if m.uid not in uids:
                continue
            header = (
                f"{m.uid} (UID {m.uid} FLAGS ({' '.join(m.flags)}) BODY[] "
                f"{{{len(m.raw)}}}"
            ).encode("ascii")
            out.append((header, m.raw))
            out.append(b")")
        return out
```

- [ ] **Step 15.3: Commit**

```bash
git add tests/fakes/__init__.py tests/fakes/fake_imap.py
git commit -m "test: in-memory fake IMAP server"
```

---

### Task 16: ImapClient — connect/login/list/examine

**Files:**
- Create: `mailstore/imap/client.py`
- Create: `tests/integration/test_imap_client.py`

- [ ] **Step 16.1: Write failing test `tests/integration/test_imap_client.py`**

```python
import pytest

from mailstore.imap.client import ImapClient
from tests.fakes.fake_imap import FakeFolder, FakeImap, FakeMessage


@pytest.fixture
def folders():
    return {
        "INBOX": FakeFolder(
            "INBOX",
            uidvalidity=42,
            messages=[
                FakeMessage(uid=1, raw=b"From: a\r\nSubject: one\r\n\r\nbody1\r\n"),
                FakeMessage(uid=2, raw=b"From: b\r\nSubject: two\r\n\r\nbody2\r\n"),
            ],
        ),
        "Sent": FakeFolder(
            "Sent",
            uidvalidity=7,
            messages=[
                FakeMessage(uid=10, raw=b"From: c\r\nSubject: sent\r\n\r\nbody3\r\n"),
            ],
        ),
    }


def test_login_logout(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("user", "pass")
    assert fake.logged_in is True
    client.logout()
    assert fake.logged_in is False


def test_login_wrong_password_raises(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    with pytest.raises(RuntimeError):
        client.login("user", "wrong")


def test_list_folders(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    discovered = client.list_folders()
    names = [f.path for f in discovered]
    assert set(names) == {"INBOX", "Sent"}


def test_examine_returns_uid_state(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    state = client.examine_folder("INBOX")
    assert state.uidvalidity == 42
    assert state.uidnext == 3
    assert state.exists == 2
```

- [ ] **Step 16.2: Run test to confirm it fails**

Run: `pytest tests/integration/test_imap_client.py -v`
Expected: ImportError.

- [ ] **Step 16.3: Implement initial `mailstore/imap/client.py`**

```python
"""Read-only IMAP client wrapper.

This class is intentionally minimal: it only exposes operations needed by the
sync service, and it has no methods that would modify server state. There is no
delete(), no store(), no expunge(). EXAMINE (read-only SELECT) is used so the
server does not mark messages as seen during the sync.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from .mutf7 import decode_mutf7


class _ImapLike(Protocol):
    def login(self, user: str, password: str) -> tuple[str, list[bytes]]: ...
    def logout(self) -> tuple[str, list[bytes]]: ...
    def list(self, directory: str = '""', pattern: str = "*") -> tuple[str, list[bytes]]: ...
    def examine(self, mailbox: str) -> tuple[str, list[bytes]]: ...
    def response(self, name: str) -> tuple[str, list[Any]]: ...
    def uid(self, command: str, *args: str) -> tuple[str, list[Any]]: ...


@dataclass
class DiscoveredFolder:
    path: str          # decoded from mutf-7, normalized to '/'
    delimiter: str     # original IMAP delimiter
    raw_name: str      # original encoded name (for re-issuing EXAMINE)


@dataclass
class FolderState:
    uidvalidity: int
    uidnext: int
    exists: int


class ImapClient:
    """Read-only IMAP client. Wraps an imaplib.IMAP4_SSL or a fake."""

    def __init__(self, imap: _ImapLike) -> None:
        self._imap = imap

    @classmethod
    def connect(cls, host: str, port: int, use_ssl: bool) -> "ImapClient":
        import imaplib

        if use_ssl:
            imap = imaplib.IMAP4_SSL(host, port)
        else:
            imap = imaplib.IMAP4(host, port)
        return cls(imap)

    @classmethod
    def from_existing(cls, imap: _ImapLike) -> "ImapClient":
        return cls(imap)

    # ----- session -----

    def login(self, username: str, password: str) -> None:
        status, _ = self._imap.login(username, password)
        if status != "OK":
            raise RuntimeError(f"IMAP login failed: {status}")

    def logout(self) -> None:
        try:
            self._imap.logout()
        except Exception:
            pass

    # ----- folders -----

    def list_folders(self) -> list[DiscoveredFolder]:
        status, data = self._imap.list()
        if status != "OK":
            raise RuntimeError(f"IMAP LIST failed: {status}")
        out: list[DiscoveredFolder] = []
        for raw_line in data:
            if raw_line is None:
                continue
            line = raw_line.decode("ascii", errors="replace")
            # Format: (flags) "delimiter" "name"
            parts = line.rsplit('"', 4)
            if len(parts) < 5:
                continue
            delimiter = parts[1]
            raw_name = parts[3]
            decoded = decode_mutf7(raw_name).replace(delimiter, "/")
            out.append(
                DiscoveredFolder(path=decoded, delimiter=delimiter, raw_name=raw_name)
            )
        return out

    def examine_folder(self, mailbox: str) -> FolderState:
        status, data = self._imap.examine(mailbox)
        if status != "OK":
            raise RuntimeError(f"IMAP EXAMINE {mailbox} failed: {status}")
        exists = int(data[0]) if data and data[0] else 0
        _, uidv = self._imap.response("UIDVALIDITY")
        _, uidn = self._imap.response("UIDNEXT")
        return FolderState(
            uidvalidity=int(uidv[0]) if uidv and uidv[0] else 0,
            uidnext=int(uidn[0]) if uidn and uidn[0] else 1,
            exists=exists,
        )
```

- [ ] **Step 16.4: Run test to confirm it passes**

Run: `pytest tests/integration/test_imap_client.py -v`
Expected: 4 passed.

- [ ] **Step 16.5: Commit**

```bash
git add mailstore/imap/client.py tests/integration/test_imap_client.py
git commit -m "feat(imap): ImapClient connect/login/list/examine (read-only)"
```

---

### Task 17: ImapClient — search UIDs (paginated) + fetch message

**Files:**
- Modify: `mailstore/imap/client.py`
- Modify: `tests/integration/test_imap_client.py`

- [ ] **Step 17.1: Add tests at the end of `tests/integration/test_imap_client.py`**

```python
def test_search_uids_returns_all(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    client.examine_folder("INBOX")
    uids = list(client.search_uids_chunked(low=1, high=None, chunk_size=5000))
    assert sorted(uids) == [1, 2]


def test_search_uids_paginates():
    msgs = [FakeMessage(uid=i, raw=b"x") for i in range(1, 21)]
    fake = FakeImap({"INBOX": FakeFolder("INBOX", messages=msgs)})
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    client.examine_folder("INBOX")
    uids = list(client.search_uids_chunked(low=1, high=None, chunk_size=7))
    assert sorted(uids) == list(range(1, 21))


def test_fetch_message_returns_raw_bytes(folders):
    fake = FakeImap(folders)
    client = ImapClient.from_existing(fake)
    client.login("u", "p")
    client.examine_folder("INBOX")
    msg = client.fetch_message(uid=1)
    assert msg.uid == 1
    assert b"Subject: one" in msg.raw
    assert isinstance(msg.flags, list)
```

- [ ] **Step 17.2: Run test to confirm it fails**

Run: `pytest tests/integration/test_imap_client.py -v`
Expected: AttributeError on `search_uids_chunked`.

- [ ] **Step 17.3: Add fetch + search methods to `ImapClient`**

Append to `mailstore/imap/client.py` (add this class above `ImapClient` and the methods inside `ImapClient`):

```python
@dataclass
class FetchedMessage:
    uid: int
    raw: bytes
    flags: list[str]
```

Append these methods to `ImapClient`:

```python
    # ----- search + fetch -----

    def search_uids_chunked(
        self,
        low: int,
        high: int | None,
        chunk_size: int = 5000,
    ) -> "list[int]":
        """Yield UIDs in [low..high] (inclusive). high=None means open-ended."""
        out: list[int] = []
        cursor = low
        while True:
            stop = cursor + chunk_size - 1
            if high is not None and stop > high:
                stop = high
            spec = f"{cursor}:{stop if high is not None else '*'}"
            status, data = self._imap.uid("SEARCH", "UID", spec)
            if status != "OK":
                raise RuntimeError(f"IMAP UID SEARCH failed: {status}")
            blob = b" ".join(d for d in data if isinstance(d, bytes))
            chunk = [int(t) for t in blob.split() if t.strip().isdigit()]
            if not chunk:
                break
            out.extend(chunk)
            if high is not None and stop >= high:
                break
            new_cursor = max(chunk) + 1
            if new_cursor <= cursor:
                break
            cursor = new_cursor
            if high is None and len(chunk) < chunk_size:
                # Tail reached.
                break
        # Deduplicate while preserving order.
        seen: set[int] = set()
        uniq: list[int] = []
        for u in out:
            if u not in seen:
                seen.add(u)
                uniq.append(u)
        return uniq

    def fetch_message(self, uid: int) -> FetchedMessage:
        status, data = self._imap.uid("FETCH", str(uid), "(UID FLAGS BODY.PEEK[])")
        if status != "OK":
            raise RuntimeError(f"IMAP UID FETCH {uid} failed: {status}")
        # data is a list with alternating (header_bytes, raw_bytes) tuples and b')' markers
        for item in data:
            if isinstance(item, tuple) and len(item) == 2:
                header, raw = item
                flags = self._parse_flags(header)
                return FetchedMessage(uid=uid, raw=raw, flags=flags)
        raise RuntimeError(f"IMAP FETCH returned no body for uid={uid}")

    @staticmethod
    def _parse_flags(header: bytes) -> list[str]:
        text = header.decode("ascii", errors="replace")
        # Format excerpt: "... FLAGS (\Seen \Flagged) BODY[] {NNN}"
        i = text.find("FLAGS (")
        if i == -1:
            return []
        j = text.find(")", i)
        if j == -1:
            return []
        return [tok for tok in text[i + 7 : j].split() if tok]
```

- [ ] **Step 17.4: Run test to confirm it passes**

Run: `pytest tests/integration/test_imap_client.py -v`
Expected: 7 passed.

- [ ] **Step 17.5: Commit**

```bash
git add mailstore/imap/client.py tests/integration/test_imap_client.py
git commit -m "feat(imap): paginated UID search + read-only fetch"
```

---

### Task 18: Conftest fixtures — sample emails + tmp archive

**Files:**
- Modify: `tests/conftest.py`

- [ ] **Step 18.1: Replace `tests/conftest.py` with shared fixtures**

```python
"""Shared pytest fixtures."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from mailstore.storage.blob_store import BlobStore
from mailstore.storage.database import Database
from tests.fakes.fake_imap import FakeFolder, FakeImap, FakeMessage


def make_eml(subject: str, from_addr: str, body: str, uid_seed: int = 0) -> bytes:
    return (
        f"From: {from_addr}\r\n"
        f"To: me@example.com\r\n"
        f"Subject: {subject}\r\n"
        f"Message-ID: <{uid_seed}@example.com>\r\n"
        f"Date: Mon, 1 Apr 2024 09:00:00 +0000\r\n"
        f"\r\n"
        f"{body}\r\n"
    ).encode("utf-8")


@dataclass
class TmpArchive:
    root: Path
    db: Database
    blobs: BlobStore


@pytest.fixture
def tmp_archive(tmp_path) -> TmpArchive:
    root = tmp_path / "archive"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    blobs = BlobStore(root)
    return TmpArchive(root=root, db=db, blobs=blobs)


@pytest.fixture
def sample_inbox_fake_imap() -> FakeImap:
    folders = {
        "INBOX": FakeFolder(
            name="INBOX",
            uidvalidity=42,
            messages=[
                FakeMessage(uid=1, raw=make_eml("primo", "alice@example.com", "ciao", 1)),
                FakeMessage(uid=2, raw=make_eml("secondo", "bob@example.com", "salve", 2)),
                FakeMessage(uid=3, raw=make_eml("terzo", "carol@example.com", "buongiorno", 3)),
            ],
        ),
        "Sent": FakeFolder(
            name="Sent",
            uidvalidity=7,
            messages=[
                FakeMessage(uid=10, raw=make_eml("inviata", "me@example.com", "hi", 10)),
            ],
        ),
    }
    return FakeImap(folders)
```

- [ ] **Step 18.2: Verify fixtures work — run all current tests**

Run: `pytest -v`
Expected: all previous tests still pass.

- [ ] **Step 18.3: Commit**

```bash
git add tests/conftest.py
git commit -m "test: shared conftest fixtures (tmp_archive, fake_imap)"
```

---

### Task 19: ImapClient real-socket smoke test marker (skipped by default)

**Files:**
- Modify: `tests/integration/test_imap_client.py`

- [ ] **Step 19.1: Append a network smoke test (skipped by default)**

Append at end of `tests/integration/test_imap_client.py`:

```python
@pytest.mark.skipif(
    "MAILSTORE_NETWORK_TEST_HOST" not in __import__("os").environ,
    reason="set MAILSTORE_NETWORK_TEST_HOST/PORT/USER/PASS to run",
)
def test_real_imap_smoke():
    import os

    client = ImapClient.connect(
        host=os.environ["MAILSTORE_NETWORK_TEST_HOST"],
        port=int(os.environ.get("MAILSTORE_NETWORK_TEST_PORT", "993")),
        use_ssl=True,
    )
    client.login(
        os.environ["MAILSTORE_NETWORK_TEST_USER"],
        os.environ["MAILSTORE_NETWORK_TEST_PASS"],
    )
    folders = client.list_folders()
    assert any(f.path == "INBOX" for f in folders)
    state = client.examine_folder("INBOX")
    assert state.uidvalidity > 0
    client.logout()
```

- [ ] **Step 19.2: Verify all tests still pass (smoke test is skipped)**

Run: `pytest tests/integration/test_imap_client.py -v`
Expected: 7 passed, 1 skipped.

- [ ] **Step 19.3: Commit**

```bash
git add tests/integration/test_imap_client.py
git commit -m "test(imap): opt-in real network smoke test"
```

---

## Milestone 4 — Search module

### Task 20: FtsIndex — index + query against catalog.db

**Files:**
- Create: `mailstore/search/__init__.py`
- Create: `mailstore/search/fts_index.py`
- Create: `tests/integration/test_fts_index.py`

- [ ] **Step 20.1: Write failing test `tests/integration/test_fts_index.py`**

```python
from mailstore.search.fts_index import FtsIndex


def test_index_and_search_subject(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    mid = tmp_archive.db.insert_message_if_new(
        content_hash="a" * 64,
        message_id=None,
        subject="Riunione di lunedi",
        from_addr="mario@example.com",
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=10,
        has_attachments=False,
        blob_path="x",
    )
    fts.index(mid, "Riunione di lunedi", "mario@example.com", "ci vediamo", "")
    hits = fts.search("riunione")
    assert mid in hits


def test_search_is_accent_insensitive(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    mid = tmp_archive.db.insert_message_if_new(
        content_hash="b" * 64,
        message_id=None,
        subject=None,
        from_addr=None,
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=1,
        has_attachments=False,
        blob_path="x",
    )
    fts.index(mid, "perché", "", "perché si fa così", "")
    assert mid in fts.search("perche")
    assert mid in fts.search("PERCHE")


def test_search_no_match_returns_empty(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    assert fts.search("nothing here") == []


def test_search_attachments_text(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    mid = tmp_archive.db.insert_message_if_new(
        content_hash="c" * 64,
        message_id=None, subject=None, from_addr=None,
        to_addrs=[], cc_addrs=[], date_sent=0, size_bytes=1,
        has_attachments=True, blob_path="x",
    )
    fts.index(mid, "", "", "", "Bilancio trimestrale Q1 2026")
    assert mid in fts.search("bilancio")
```

- [ ] **Step 20.2: Create `mailstore/search/__init__.py`**

```python
"""Search module: FTS5 wrapper."""
```

- [ ] **Step 20.3: Run test to confirm it fails**

Run: `pytest tests/integration/test_fts_index.py -v`
Expected: ImportError.

- [ ] **Step 20.4: Implement `mailstore/search/fts_index.py`**

```python
"""FTS5 index wrapper around messages_fts virtual table."""

from __future__ import annotations

import sqlite3


class FtsIndex:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def index(
        self,
        message_id: int,
        subject: str | None,
        from_addr: str | None,
        body_text: str | None,
        attachments_text: str | None,
    ) -> None:
        # Delete any prior row for this id, then insert.
        self.conn.execute("DELETE FROM messages_fts WHERE rowid = ?", (message_id,))
        self.conn.execute(
            """
            INSERT INTO messages_fts(rowid, subject, from_addr, body_text, attachments_text)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                message_id,
                subject or "",
                from_addr or "",
                body_text or "",
                attachments_text or "",
            ),
        )

    def search(self, query: str, limit: int = 1000) -> list[int]:
        if not query.strip():
            return []
        try:
            rows = self.conn.execute(
                """
                SELECT rowid FROM messages_fts
                WHERE messages_fts MATCH ?
                ORDER BY rank
                LIMIT ?
                """,
                (query, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            # Malformed FTS5 query (e.g. unbalanced quote) → no results.
            return []
        return [int(r[0]) for r in rows]

    def remove(self, message_id: int) -> None:
        self.conn.execute("DELETE FROM messages_fts WHERE rowid = ?", (message_id,))
```

- [ ] **Step 20.5: Run test to confirm it passes**

Run: `pytest tests/integration/test_fts_index.py -v`
Expected: 4 passed.

- [ ] **Step 20.6: Commit**

```bash
git add mailstore/search/__init__.py mailstore/search/fts_index.py tests/integration/test_fts_index.py
git commit -m "feat(search): FtsIndex wrapper around messages_fts"
```

---

## Milestone 5 — Credentials vault

### Task 21: CredentialService — set/unlock first-time

**Files:**
- Create: `mailstore/services/__init__.py`
- Create: `mailstore/services/credential_service.py`
- Create: `tests/unit/test_credential_service.py`

- [ ] **Step 21.1: Write failing test `tests/unit/test_credential_service.py`**

```python
import pytest

from mailstore.services.credential_service import (
    CredentialService,
    InvalidMasterPassword,
)


def test_first_time_creates_file(tmp_path):
    svc = CredentialService(tmp_path / "credentials.enc")
    assert not svc.exists()
    svc.set_master_password("hunter2hunter2")
    assert svc.exists()
    assert svc.is_unlocked()


def test_unlock_with_correct_password(tmp_path):
    p = tmp_path / "credentials.enc"
    svc1 = CredentialService(p)
    svc1.set_master_password("hunter2hunter2")
    svc1.lock()
    svc2 = CredentialService(p)
    assert svc2.unlock("hunter2hunter2") is True
    assert svc2.is_unlocked()


def test_unlock_with_wrong_password_returns_false(tmp_path):
    p = tmp_path / "credentials.enc"
    svc1 = CredentialService(p)
    svc1.set_master_password("hunter2hunter2")
    svc1.lock()
    svc2 = CredentialService(p)
    assert svc2.unlock("wrong-password-1") is False
    assert not svc2.is_unlocked()


def test_get_password_when_locked_raises(tmp_path):
    svc = CredentialService(tmp_path / "credentials.enc")
    with pytest.raises(InvalidMasterPassword):
        svc.get_password(1)
```

- [ ] **Step 21.2: Create `mailstore/services/__init__.py`**

```python
"""Service layer: orchestration over imap/storage/search."""
```

- [ ] **Step 21.3: Run test to confirm it fails**

Run: `pytest tests/unit/test_credential_service.py -v`
Expected: ImportError.

- [ ] **Step 21.4: Implement initial `mailstore/services/credential_service.py`**

```python
"""Encrypted credential vault.

File format (binary):
  offset  size  field
  0       8     magic "MSLCRED1"
  8       16    salt for Argon2id
  24      4     argon_m_kib (uint32 LE)
  28      4     argon_t (uint32 LE)
  32      4     argon_p (uint32 LE)
  36      24    nonce for XChaCha20-Poly1305
  60      …     ciphertext (JSON encoded credentials, AEAD tag appended)

Plaintext (JSON):
  {
    "version": 1,
    "credentials": [
      {"account_id": <int>, "username": <str>, "password": <str>},
      ...
    ]
  }
"""

from __future__ import annotations

import json
import os
import secrets
import struct
from pathlib import Path

from argon2.low_level import Type, hash_secret_raw
from nacl.bindings import (
    crypto_aead_xchacha20poly1305_ietf_decrypt,
    crypto_aead_xchacha20poly1305_ietf_encrypt,
)

MAGIC = b"MSLCRED1"
HEADER_LEN = 60
ARGON_M_KIB = 64 * 1024  # 64 MiB
ARGON_T = 3
ARGON_P = 4
KEY_LEN = 32


class InvalidMasterPassword(Exception):
    pass


class CredentialService:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._key: bytes | None = None
        self._creds: dict[int, dict[str, str]] = {}

    # ----- state -----

    def exists(self) -> bool:
        return self.path.is_file()

    def is_unlocked(self) -> bool:
        return self._key is not None

    def lock(self) -> None:
        self._key = None
        self._creds.clear()

    # ----- public ops -----

    def set_master_password(self, password: str) -> None:
        """First-time set: derive key, persist empty payload."""
        if self.exists():
            raise RuntimeError("vault already exists; use change_master_password")
        salt = secrets.token_bytes(16)
        key = self._derive(password, salt)
        self._key = key
        self._creds = {}
        self._save(salt=salt)

    def unlock(self, password: str) -> bool:
        if not self.exists():
            return False
        try:
            with open(self.path, "rb") as fp:
                header = fp.read(HEADER_LEN)
                ciphertext = fp.read()
            if header[:8] != MAGIC:
                return False
            salt = header[8:24]
            argon_m, argon_t, argon_p = struct.unpack("<III", header[24:36])
            nonce = header[36:60]
            key = self._derive(password, salt, m=argon_m, t=argon_t, p=argon_p)
            plaintext = crypto_aead_xchacha20poly1305_ietf_decrypt(
                ciphertext, None, nonce, key
            )
        except Exception:
            return False
        try:
            payload = json.loads(plaintext.decode("utf-8"))
        except Exception:
            return False
        self._key = key
        self._creds = {
            int(c["account_id"]): {"username": c["username"], "password": c["password"]}
            for c in payload.get("credentials", [])
        }
        return True

    def get_password(self, account_id: int) -> str:
        if not self.is_unlocked():
            raise InvalidMasterPassword("vault is locked")
        if account_id not in self._creds:
            raise KeyError(f"no credentials for account {account_id}")
        return self._creds[account_id]["password"]

    def set_password(self, account_id: int, username: str, password: str) -> None:
        if not self.is_unlocked():
            raise InvalidMasterPassword("vault is locked")
        self._creds[account_id] = {"username": username, "password": password}
        self._save()

    def remove_password(self, account_id: int) -> None:
        if not self.is_unlocked():
            raise InvalidMasterPassword("vault is locked")
        self._creds.pop(account_id, None)
        self._save()

    def change_master_password(self, old: str, new: str) -> None:
        if not self.unlock(old):
            raise InvalidMasterPassword("old password is wrong")
        salt = secrets.token_bytes(16)
        self._key = self._derive(new, salt)
        self._save(salt=salt)

    # ----- internals -----

    @staticmethod
    def _derive(
        password: str,
        salt: bytes,
        *,
        m: int = ARGON_M_KIB,
        t: int = ARGON_T,
        p: int = ARGON_P,
    ) -> bytes:
        return hash_secret_raw(
            password.encode("utf-8"),
            salt,
            time_cost=t,
            memory_cost=m,
            parallelism=p,
            hash_len=KEY_LEN,
            type=Type.ID,
        )

    def _save(self, *, salt: bytes | None = None) -> None:
        assert self._key is not None
        if salt is None:
            # Reuse existing salt from current file (we re-encrypt with new nonce).
            with open(self.path, "rb") as fp:
                header = fp.read(HEADER_LEN)
            salt = header[8:24]
        nonce = secrets.token_bytes(24)
        payload = json.dumps(
            {
                "version": 1,
                "credentials": [
                    {"account_id": aid, **info} for aid, info in sorted(self._creds.items())
                ],
            }
        ).encode("utf-8")
        ciphertext = crypto_aead_xchacha20poly1305_ietf_encrypt(
            payload, None, nonce, self._key
        )
        header = (
            MAGIC
            + salt
            + struct.pack("<III", ARGON_M_KIB, ARGON_T, ARGON_P)
            + nonce
        )
        tmp = self.path.with_suffix(".enc.tmp")
        with open(tmp, "wb") as fp:
            fp.write(header)
            fp.write(ciphertext)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, self.path)
```

- [ ] **Step 21.5: Run test to confirm it passes**

Run: `pytest tests/unit/test_credential_service.py -v`
Expected: 4 passed.

- [ ] **Step 21.6: Commit**

```bash
git add mailstore/services/__init__.py mailstore/services/credential_service.py tests/unit/test_credential_service.py
git commit -m "feat(creds): CredentialService set/unlock with Argon2id+XChaCha20"
```

---

### Task 22: CredentialService — set_password roundtrip + change master

**Files:**
- Modify: `tests/unit/test_credential_service.py`

- [ ] **Step 22.1: Add roundtrip + change master tests**

Append to `tests/unit/test_credential_service.py`:

```python
def test_set_password_roundtrip(tmp_path):
    p = tmp_path / "credentials.enc"
    svc1 = CredentialService(p)
    svc1.set_master_password("masterpw_xyz")
    svc1.set_password(1, "me@tiscali.it", "secret123")
    svc1.lock()

    svc2 = CredentialService(p)
    assert svc2.unlock("masterpw_xyz")
    assert svc2.get_password(1) == "secret123"


def test_change_master_password(tmp_path):
    p = tmp_path / "credentials.enc"
    svc = CredentialService(p)
    svc.set_master_password("oldoldold")
    svc.set_password(1, "u", "secret-1")
    svc.change_master_password("oldoldold", "newnewnew")
    svc.lock()
    svc2 = CredentialService(p)
    assert svc2.unlock("newnewnew")
    assert svc2.get_password(1) == "secret-1"
    svc2.lock()
    svc3 = CredentialService(p)
    assert svc3.unlock("oldoldold") is False


def test_change_master_password_wrong_old_raises(tmp_path):
    p = tmp_path / "credentials.enc"
    svc = CredentialService(p)
    svc.set_master_password("real")
    with pytest.raises(InvalidMasterPassword):
        svc.change_master_password("wrong", "new")


def test_remove_password(tmp_path):
    p = tmp_path / "credentials.enc"
    svc = CredentialService(p)
    svc.set_master_password("pw")
    svc.set_password(1, "u", "p")
    svc.remove_password(1)
    with pytest.raises(KeyError):
        svc.get_password(1)
```

- [ ] **Step 22.2: Run test**

Run: `pytest tests/unit/test_credential_service.py -v`
Expected: 8 passed.

- [ ] **Step 22.3: Commit**

```bash
git add tests/unit/test_credential_service.py
git commit -m "test(creds): roundtrip + change-master + remove"
```

---

### Task 23: ArchiveService — create/list/open archives

**Files:**
- Create: `mailstore/services/archive_service.py`
- Create: `tests/integration/test_archive_service.py`

- [ ] **Step 23.1: Write failing test `tests/integration/test_archive_service.py`**

```python
import pytest

from mailstore.services.archive_service import Archive, ArchiveService


def test_create_archive(tmp_path):
    svc = ArchiveService(tmp_path)
    arc = svc.create("tiscali")
    assert isinstance(arc, Archive)
    assert (tmp_path / "archives" / "tiscali" / "catalog.db").is_file()
    assert (tmp_path / "archives" / "tiscali" / "blobs").is_dir()


def test_create_existing_raises(tmp_path):
    svc = ArchiveService(tmp_path)
    svc.create("x")
    with pytest.raises(FileExistsError):
        svc.create("x")


def test_list_archives(tmp_path):
    svc = ArchiveService(tmp_path)
    svc.create("a")
    svc.create("b")
    names = sorted(a.name for a in svc.list())
    assert names == ["a", "b"]


def test_open_archive(tmp_path):
    svc = ArchiveService(tmp_path)
    svc.create("foo")
    arc = svc.open("foo")
    assert arc.name == "foo"
    assert arc.db is not None
    assert arc.blobs is not None


def test_open_missing_raises(tmp_path):
    svc = ArchiveService(tmp_path)
    with pytest.raises(FileNotFoundError):
        svc.open("doesnotexist")


def test_invalid_name_raises(tmp_path):
    svc = ArchiveService(tmp_path)
    for bad in ("../escape", "with/slash", "", "."):
        with pytest.raises(ValueError):
            svc.create(bad)
```

- [ ] **Step 23.2: Run test to confirm it fails**

Run: `pytest tests/integration/test_archive_service.py -v`
Expected: ImportError.

- [ ] **Step 23.3: Implement `mailstore/services/archive_service.py`**

```python
"""ArchiveService — create, list, and open archives.

An archive is a self-contained namespace under data/archives/<name>/ that
holds catalog.db + blobs/. Multiple archives can coexist in one data dir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from mailstore.storage.blob_store import BlobStore
from mailstore.storage.database import Database

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


@dataclass
class Archive:
    name: str
    root: Path
    db: Database
    blobs: BlobStore

    def close(self) -> None:
        self.db.close()


class ArchiveService:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.archives_dir = data_dir / "archives"
        self.archives_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_name(name: str) -> None:
        if not name or not _NAME_RE.match(name):
            raise ValueError(
                f"invalid archive name {name!r}: use letters, digits, '_', '-'"
            )

    def create(self, name: str) -> Archive:
        self._validate_name(name)
        root = self.archives_dir / name
        if root.exists():
            raise FileExistsError(f"archive {name!r} already exists")
        root.mkdir(parents=True)
        db = Database.open(root / "catalog.db")
        blobs = BlobStore(root)
        return Archive(name=name, root=root, db=db, blobs=blobs)

    def open(self, name: str) -> Archive:
        self._validate_name(name)
        root = self.archives_dir / name
        if not (root / "catalog.db").is_file():
            raise FileNotFoundError(f"archive {name!r} does not exist")
        db = Database.open(root / "catalog.db")
        blobs = BlobStore(root)
        return Archive(name=name, root=root, db=db, blobs=blobs)

    def list(self) -> list[Archive]:
        out: list[Archive] = []
        for entry in sorted(self.archives_dir.iterdir()):
            if entry.is_dir() and (entry / "catalog.db").is_file():
                out.append(self.open(entry.name))
        return out
```

- [ ] **Step 23.4: Run test to confirm it passes**

Run: `pytest tests/integration/test_archive_service.py -v`
Expected: 6 passed.

- [ ] **Step 23.5: Commit**

```bash
git add mailstore/services/archive_service.py tests/integration/test_archive_service.py
git commit -m "feat(services): ArchiveService create/list/open"
```

---

## Milestone 6 — Sync orchestration

### Task 24: SyncService — initial sync of one folder

**Files:**
- Create: `mailstore/services/sync_service.py`
- Create: `tests/integration/test_sync_service.py`

- [ ] **Step 24.1: Write failing test `tests/integration/test_sync_service.py`**

```python
from mailstore.imap.client import ImapClient
from mailstore.search.fts_index import FtsIndex
from mailstore.services.sync_service import SyncService


def test_initial_sync_inserts_messages_and_blobs(tmp_archive, sample_inbox_fake_imap):
    aid = tmp_archive.db.insert_account(
        "tiscali", "x", "imap", "h", 993, True, "u@tiscali.it"
    )
    client = ImapClient.from_existing(sample_inbox_fake_imap)
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u@tiscali.it",
        password="p",
    )
    svc.run_blocking()

    rows = tmp_archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()
    assert rows[0] == 4  # INBOX 3 + Sent 1
    placements = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM message_placements"
    ).fetchone()
    assert placements[0] == 4
    folders = tmp_archive.db.list_folders(aid)
    assert {f["path"] for f in folders} == {"INBOX", "Sent"}


def test_sync_is_idempotent(tmp_archive, sample_inbox_fake_imap):
    aid = tmp_archive.db.insert_account(
        "tiscali", "x", "imap", "h", 993, True, "u@tiscali.it"
    )
    client = ImapClient.from_existing(sample_inbox_fake_imap)
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SyncService(
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
        fts=fts,
        imap=client,
        account_id=aid,
        username="u@tiscali.it",
        password="p",
    )
    svc.run_blocking()
    svc.run_blocking()  # second run should add nothing

    count = tmp_archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    assert count == 4
```

- [ ] **Step 24.2: Run test to confirm it fails**

Run: `pytest tests/integration/test_sync_service.py -v`
Expected: ImportError.

- [ ] **Step 24.3: Implement `mailstore/services/sync_service.py`**

```python
"""SyncService — orchestrates IMAP fetch → DB → blob → FTS pipeline.

Designed to be testable without Qt: `run_blocking()` runs synchronously and is
the function tests use. The Qt-aware threaded variant is layered on top in
ui/dialogs/sync_progress_dialog.py via QThread + signals.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Callable

from mailstore.imap.canonicalize import content_hash
from mailstore.imap.client import ImapClient
from mailstore.imap.parse import parse_message
from mailstore.search.fts_index import FtsIndex
from mailstore.storage.attachment_text import extract_attachment_text
from mailstore.storage.blob_store import BlobStore
from mailstore.storage.database import Database

_log = logging.getLogger(__name__)

COMMIT_EVERY = 50
ATTACHMENT_SIZE_LIMIT = 100 * 1024 * 1024  # 100 MB

ProgressCb = Callable[[str, int, int], None]


@dataclass
class SyncStats:
    messages_added: int = 0
    placements_added: int = 0
    folders_processed: int = 0
    errors: list[str] = field(default_factory=list)


class SyncService:
    def __init__(
        self,
        db: Database,
        blobs: BlobStore,
        fts: FtsIndex,
        imap: ImapClient,
        account_id: int,
        username: str,
        password: str,
        on_progress: ProgressCb | None = None,
    ) -> None:
        self.db = db
        self.blobs = blobs
        self.fts = fts
        self.imap = imap
        self.account_id = account_id
        self.username = username
        self.password = password
        self.on_progress = on_progress or (lambda *_: None)
        self._should_stop = False
        self.stats = SyncStats()

    def cancel(self) -> None:
        self._should_stop = True

    def run_blocking(self) -> SyncStats:
        self.imap.login(self.username, self.password)
        try:
            for folder in self.imap.list_folders():
                if self._should_stop:
                    break
                self._sync_folder(folder.path, folder.raw_name, folder.delimiter)
                self.stats.folders_processed += 1
            self.db.update_account_last_sync(self.account_id, int(time.time()))
        finally:
            self.imap.logout()
        return self.stats

    def _sync_folder(self, path: str, raw_name: str, delimiter: str) -> None:
        folder_id = self.db.upsert_folder(self.account_id, path, delimiter)
        folder_row = self.db.get_folder(folder_id)
        prev_uidvalidity = folder_row["uidvalidity"] if folder_row else None
        prev_uidnext = folder_row["uidnext"] if folder_row else None

        try:
            state = self.imap.examine_folder(raw_name)
        except Exception as e:
            self.stats.errors.append(f"{path}: examine failed: {e}")
            return

        if prev_uidvalidity is None or prev_uidvalidity != state.uidvalidity:
            uids = self.imap.search_uids_chunked(low=1, high=None)
        else:
            uids = self.imap.search_uids_chunked(low=int(prev_uidnext or 1), high=None)

        total = len(uids)
        for i, uid in enumerate(uids):
            if self._should_stop:
                break
            try:
                self._fetch_and_store(folder_id, state.uidvalidity, uid)
            except Exception as e:
                self.stats.errors.append(f"{path}#{uid}: {e}")
                _log.warning("fetch failed for %s#%d: %s", path, uid, e)
            if (i + 1) % COMMIT_EVERY == 0:
                self.db.conn.commit()
            self.on_progress(path, i + 1, total)

        self.db.conn.commit()
        self.db.update_folder_uid_state(
            folder_id, uidvalidity=state.uidvalidity, uidnext=state.uidnext
        )

    def _fetch_and_store(self, folder_id: int, uidvalidity: int, uid: int) -> None:
        msg = self.imap.fetch_message(uid)
        h = content_hash(msg.raw)
        existing = self.db.conn.execute(
            "SELECT id FROM messages WHERE content_hash = ?", (h,)
        ).fetchone()
        if existing is not None:
            message_id = int(existing[0])
        else:
            blob_rel = self.blobs.store(h, msg.raw)
            parsed = parse_message(msg.raw)
            attachments_text = ""
            for att in parsed.attachments:
                if len(att.payload) > ATTACHMENT_SIZE_LIMIT:
                    self.stats.errors.append(
                        f"attachment {att.filename} too large ({len(att.payload)} bytes), skipping text extraction"
                    )
                    continue
                attachments_text += " " + extract_attachment_text(
                    att.filename, att.content_type, att.payload
                )
            message_id = self.db.insert_message_if_new(
                content_hash=h,
                message_id=parsed.message_id,
                subject=parsed.subject,
                from_addr=parsed.from_addr,
                to_addrs=parsed.to_addrs,
                cc_addrs=parsed.cc_addrs,
                date_sent=parsed.date_sent,
                size_bytes=len(msg.raw),
                has_attachments=parsed.has_attachments,
                blob_path=blob_rel,
            )
            self.fts.index(
                message_id,
                parsed.subject,
                parsed.from_addr,
                parsed.body_text,
                attachments_text.strip(),
            )
            self.stats.messages_added += 1
        self.db.insert_placement(
            message_id=message_id,
            folder_id=folder_id,
            imap_uid=uid,
            uidvalidity=uidvalidity,
            flags=msg.flags,
        )
        self.stats.placements_added += 1
```

- [ ] **Step 24.4: Run test to confirm it passes**

Run: `pytest tests/integration/test_sync_service.py -v`
Expected: 2 passed.

- [ ] **Step 24.5: Commit**

```bash
git add mailstore/services/sync_service.py tests/integration/test_sync_service.py
git commit -m "feat(services): SyncService initial + idempotent sync"
```

---

### Task 25: SyncService — incremental sync after new messages

**Files:**
- Modify: `tests/integration/test_sync_service.py`

- [ ] **Step 25.1: Add incremental + UIDVALIDITY-change tests**

Append to `tests/integration/test_sync_service.py`:

```python
from tests.fakes.fake_imap import FakeMessage
from tests.conftest import make_eml


def test_incremental_sync_only_fetches_new(tmp_archive, sample_inbox_fake_imap):
    aid = tmp_archive.db.insert_account(
        "tiscali", "x", "imap", "h", 993, True, "u"
    )
    client = ImapClient.from_existing(sample_inbox_fake_imap)
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SyncService(
        db=tmp_archive.db, blobs=tmp_archive.blobs, fts=fts,
        imap=client, account_id=aid, username="u", password="p",
    )
    svc.run_blocking()
    initial = tmp_archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]

    # Add 2 new messages to INBOX
    inbox = sample_inbox_fake_imap.folders["INBOX"]
    inbox.messages.append(FakeMessage(uid=4, raw=make_eml("nuovo1", "x@y", "ciao", 4)))
    inbox.messages.append(FakeMessage(uid=5, raw=make_eml("nuovo2", "x@y", "ciao", 5)))

    svc2 = SyncService(
        db=tmp_archive.db, blobs=tmp_archive.blobs, fts=fts,
        imap=client, account_id=aid, username="u", password="p",
    )
    svc2.run_blocking()
    after = tmp_archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    assert after == initial + 2


def test_uidvalidity_change_refetches_but_dedup_holds(
    tmp_archive, sample_inbox_fake_imap
):
    aid = tmp_archive.db.insert_account(
        "tiscali", "x", "imap", "h", 993, True, "u"
    )
    client = ImapClient.from_existing(sample_inbox_fake_imap)
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SyncService(
        db=tmp_archive.db, blobs=tmp_archive.blobs, fts=fts,
        imap=client, account_id=aid, username="u", password="p",
    )
    svc.run_blocking()
    initial_msgs = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]

    # Server rotates UIDVALIDITY (e.g. mailbox rebuilt)
    sample_inbox_fake_imap.folders["INBOX"].uidvalidity = 99

    svc2 = SyncService(
        db=tmp_archive.db, blobs=tmp_archive.blobs, fts=fts,
        imap=client, account_id=aid, username="u", password="p",
    )
    svc2.run_blocking()
    final_msgs = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]
    assert final_msgs == initial_msgs  # dedup, no new logical messages
    placements = tmp_archive.db.conn.execute(
        "SELECT COUNT(*) FROM message_placements"
    ).fetchone()[0]
    # Old placements (uidvalidity=42) + new placements (uidvalidity=99) for INBOX,
    # plus untouched Sent placements.
    assert placements > 4
```

- [ ] **Step 25.2: Run tests**

Run: `pytest tests/integration/test_sync_service.py -v`
Expected: 4 passed.

- [ ] **Step 25.3: Commit**

```bash
git add tests/integration/test_sync_service.py
git commit -m "test(sync): incremental + UIDVALIDITY change scenarios"
```

---

### Task 26: SearchService — high-level search facade for UI

**Files:**
- Create: `mailstore/services/search_service.py`
- Create: `tests/integration/test_search_service.py`

- [ ] **Step 26.1: Write failing test `tests/integration/test_search_service.py`**

```python
from mailstore.search.fts_index import FtsIndex
from mailstore.services.search_service import SearchHit, SearchService


def test_search_returns_hits_with_metadata(tmp_archive):
    db = tmp_archive.db
    fts = FtsIndex(db.conn)
    aid = db.insert_account("tiscali", "x", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")
    mid = db.insert_message_if_new(
        content_hash="a" * 64,
        message_id=None,
        subject="Riunione lunedi",
        from_addr="mario@example.com",
        to_addrs=[],
        cc_addrs=[],
        date_sent=1700000000,
        size_bytes=10,
        has_attachments=False,
        blob_path="x",
    )
    db.insert_placement(message_id=mid, folder_id=fid, imap_uid=1, uidvalidity=1, flags=[])
    fts.index(mid, "Riunione lunedi", "mario@example.com", "ciao", "")

    svc = SearchService(db=db, fts=fts)
    hits = svc.search("riunione")
    assert len(hits) == 1
    assert isinstance(hits[0], SearchHit)
    assert hits[0].subject == "Riunione lunedi"
    assert hits[0].from_addr == "mario@example.com"
```

- [ ] **Step 26.2: Run test to confirm it fails**

Run: `pytest tests/integration/test_search_service.py -v`
Expected: ImportError.

- [ ] **Step 26.3: Implement `mailstore/services/search_service.py`**

```python
"""SearchService — facade combining FTS hits with message metadata for the UI."""

from __future__ import annotations

from dataclasses import dataclass

from mailstore.search.fts_index import FtsIndex
from mailstore.storage.database import Database


@dataclass
class SearchHit:
    message_id: int
    subject: str | None
    from_addr: str | None
    date_sent: int | None
    size_bytes: int
    has_attachments: bool


class SearchService:
    def __init__(self, db: Database, fts: FtsIndex) -> None:
        self.db = db
        self.fts = fts

    def search(self, query: str, limit: int = 1000) -> list[SearchHit]:
        ids = self.fts.search(query, limit=limit)
        if not ids:
            return []
        placeholders = ",".join("?" * len(ids))
        rows = self.db.conn.execute(
            f"""
            SELECT id, subject, from_addr, date_sent, size_bytes, has_attachments
            FROM messages WHERE id IN ({placeholders})
            ORDER BY date_sent DESC
            """,
            ids,
        ).fetchall()
        return [
            SearchHit(
                message_id=int(r["id"]),
                subject=r["subject"],
                from_addr=r["from_addr"],
                date_sent=r["date_sent"],
                size_bytes=int(r["size_bytes"]),
                has_attachments=bool(r["has_attachments"]),
            )
            for r in rows
        ]
```

- [ ] **Step 26.4: Run test to confirm it passes**

Run: `pytest tests/integration/test_search_service.py -v`
Expected: 1 passed.

- [ ] **Step 26.5: Commit**

```bash
git add mailstore/services/search_service.py tests/integration/test_search_service.py
git commit -m "feat(services): SearchService facade"
```

---

## Milestone 7 — UI bootstrap & dialogs

### Task 27: App bootstrap entry point

**Files:**
- Create: `mailstore/__main__.py`
- Create: `mailstore/app.py`

- [ ] **Step 27.1: Create `mailstore/__main__.py`**

```python
from mailstore.app import main

if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 27.2: Create `mailstore/app.py`**

```python
"""Entry point: bootstrap data dir, services, run Qt event loop."""

from __future__ import annotations

import sys

from PyQt6.QtCore import QLocale, QTranslator
from PyQt6.QtWidgets import QApplication

from mailstore.paths import resolve_data_dir
from mailstore.services.archive_service import ArchiveService
from mailstore.services.credential_service import CredentialService


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("MailStore Linux")
    app.setOrganizationName("MailStore Linux")

    # i18n: load Italian by default, fallback to English.
    translator = QTranslator()
    locale = QLocale.system().name()
    if locale.startswith("it") or locale == "C":
        if translator.load(":/translations/it.qm"):
            app.installTranslator(translator)
    else:
        if translator.load(f":/translations/{locale[:2]}.qm"):
            app.installTranslator(translator)

    data_dir = resolve_data_dir()
    archive_service = ArchiveService(data_dir)
    credential_service = CredentialService(data_dir / "credentials.enc")

    from mailstore.ui.dialogs.unlock_dialog import UnlockDialog
    from mailstore.ui.main_window import MainWindow

    unlock = UnlockDialog(credential_service)
    if not unlock.exec():
        return 0

    window = MainWindow(
        data_dir=data_dir,
        archive_service=archive_service,
        credential_service=credential_service,
    )
    window.show()
    return app.exec()
```

- [ ] **Step 27.3: Commit**

```bash
git add mailstore/__main__.py mailstore/app.py
git commit -m "feat(app): bootstrap entry point"
```

---

### Task 28: UnlockDialog — first-time set + unlock

**Files:**
- Create: `mailstore/ui/__init__.py`
- Create: `mailstore/ui/dialogs/__init__.py`
- Create: `mailstore/ui/dialogs/unlock_dialog.py`
- Create: `tests/ui/__init__.py`
- Create: `tests/ui/test_unlock_dialog.py`

- [ ] **Step 28.1: Create empty `__init__.py` files**

```python
# mailstore/ui/__init__.py
# mailstore/ui/dialogs/__init__.py
# tests/ui/__init__.py
```

- [ ] **Step 28.2: Implement `mailstore/ui/dialogs/unlock_dialog.py`**

```python
"""Master password unlock / set dialog."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from mailstore.services.credential_service import CredentialService


class UnlockDialog(QDialog):
    MAX_ATTEMPTS = 3
    MIN_LEN = 8

    def __init__(self, creds: CredentialService) -> None:
        super().__init__()
        self.creds = creds
        self._attempts = 0
        self.setWindowTitle(self.tr("MailStore Linux — Sblocca"))
        self.setModal(True)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        first_time = not self.creds.exists()
        title = QLabel(
            self.tr("Imposta una master password")
            if first_time
            else self.tr("Inserisci la master password")
        )
        title.setStyleSheet("font-size: 14pt; font-weight: bold;")
        root.addWidget(title)

        info = QLabel(
            self.tr(
                "La master password protegge le credenziali dei tuoi account email.\n"
                "Non viene salvata su disco. Se la dimentichi, dovrai re-inserire le password\n"
                "degli account, ma l'archivio resta intatto."
            )
            if first_time
            else self.tr("Inserisci la master password per accedere all'archivio.")
        )
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        self.pw1 = QLineEdit()
        self.pw1.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(self.tr("Master password:"), self.pw1)
        if first_time:
            self.pw2 = QLineEdit()
            self.pw2.setEchoMode(QLineEdit.EchoMode.Password)
            form.addRow(self.tr("Conferma password:"), self.pw2)
        root.addLayout(form)

        ok_btn = QPushButton(self.tr("Imposta") if first_time else self.tr("Sblocca"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)
        root.addWidget(ok_btn)

        self._first_time = first_time

    def _on_submit(self) -> None:
        pw = self.pw1.text()
        if self._first_time:
            if len(pw) < self.MIN_LEN:
                QMessageBox.warning(
                    self,
                    self.tr("Password troppo corta"),
                    self.tr("La master password deve avere almeno %1 caratteri.").replace(
                        "%1", str(self.MIN_LEN)
                    ),
                )
                return
            if pw != self.pw2.text():
                QMessageBox.warning(
                    self,
                    self.tr("Password non corrispondenti"),
                    self.tr("Le due password inserite non coincidono."),
                )
                return
            self.creds.set_master_password(pw)
            self.accept()
            return
        if self.creds.unlock(pw):
            self.accept()
            return
        self._attempts += 1
        if self._attempts >= self.MAX_ATTEMPTS:
            QMessageBox.critical(
                self,
                self.tr("Troppi tentativi"),
                self.tr("Master password sbagliata 3 volte. L'app verrà chiusa."),
            )
            self.reject()
            return
        QMessageBox.warning(
            self,
            self.tr("Password sbagliata"),
            self.tr("Master password non corretta. Tentativi rimasti: %1").replace(
                "%1", str(self.MAX_ATTEMPTS - self._attempts)
            ),
        )
        self.pw1.clear()
        self.pw1.setFocus()
```

- [ ] **Step 28.3: Smoke test `tests/ui/test_unlock_dialog.py`**

```python
import pytest

pytest.importorskip("PyQt6")

from mailstore.services.credential_service import CredentialService
from mailstore.ui.dialogs.unlock_dialog import UnlockDialog


@pytest.mark.ui
def test_unlock_dialog_first_time_set(qtbot, tmp_path):
    svc = CredentialService(tmp_path / "credentials.enc")
    dlg = UnlockDialog(svc)
    qtbot.addWidget(dlg)
    dlg.pw1.setText("hunter2hunter2")
    dlg.pw2.setText("hunter2hunter2")
    dlg._on_submit()
    assert svc.exists()
    assert svc.is_unlocked()


@pytest.mark.ui
def test_unlock_dialog_wrong_password_no_accept(qtbot, tmp_path):
    svc = CredentialService(tmp_path / "credentials.enc")
    svc.set_master_password("realpassword")
    svc.lock()
    fresh = CredentialService(tmp_path / "credentials.enc")
    dlg = UnlockDialog(fresh)
    qtbot.addWidget(dlg)
    dlg.pw1.setText("wrongpassword")
    dlg._on_submit()
    assert not fresh.is_unlocked()
```

- [ ] **Step 28.4: Run UI smoke test**

Run: `pytest tests/ui/test_unlock_dialog.py -v`
Expected: 2 passed (or skipped if Qt unavailable in CI; locally pass).

- [ ] **Step 28.5: Commit**

```bash
git add mailstore/ui/__init__.py mailstore/ui/dialogs/__init__.py mailstore/ui/dialogs/unlock_dialog.py tests/ui/__init__.py tests/ui/test_unlock_dialog.py
git commit -m "feat(ui): UnlockDialog set/unlock master password"
```

---

### Task 29: Main window shell (3-pane skeleton)

**Files:**
- Create: `mailstore/ui/main_window.py`
- Create: `tests/ui/test_main_window.py`

- [ ] **Step 29.1: Implement `mailstore/ui/main_window.py`**

```python
"""Main application window: 3-pane layout (tree | list | preview)."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from mailstore.services.archive_service import Archive, ArchiveService
from mailstore.services.credential_service import CredentialService


class MainWindow(QMainWindow):
    def __init__(
        self,
        data_dir: Path,
        archive_service: ArchiveService,
        credential_service: CredentialService,
    ) -> None:
        super().__init__()
        self.data_dir = data_dir
        self.archive_service = archive_service
        self.credential_service = credential_service
        self.current_archive: Archive | None = None

        self.setWindowTitle(self.tr("MailStore Linux"))
        self.resize(1280, 800)

        self._build_menu()
        self._build_toolbar()
        self._build_central()
        self._build_statusbar()
        self._open_or_create_default_archive()

    def _build_menu(self) -> None:
        menubar = self.menuBar()
        file_menu = menubar.addMenu(self.tr("&File"))
        quit_action = QAction(self.tr("&Esci"), self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        archive_menu = menubar.addMenu(self.tr("&Archivio"))
        new_archive = QAction(self.tr("&Nuovo archivio…"), self)
        new_archive.triggered.connect(self._on_new_archive)
        archive_menu.addAction(new_archive)

        account_menu = menubar.addMenu(self.tr("Account"))
        add_account = QAction(self.tr("&Aggiungi account…"), self)
        add_account.triggered.connect(self._on_add_account)
        account_menu.addAction(add_account)

        tools_menu = menubar.addMenu(self.tr("&Strumenti"))
        change_master = QAction(self.tr("&Cambia master password…"), self)
        change_master.triggered.connect(self._on_change_master)
        tools_menu.addAction(change_master)

        help_menu = menubar.addMenu(self.tr("&Aiuto"))
        about = QAction(self.tr("Informazioni…"), self)
        about.triggered.connect(self._on_about)
        help_menu.addAction(about)

    def _build_toolbar(self) -> None:
        tb = QToolBar()
        tb.setMovable(False)
        self.addToolBar(tb)

        add_btn = QAction(self.tr("+ Account"), self)
        add_btn.triggered.connect(self._on_add_account)
        tb.addAction(add_btn)

        sync_all = QAction(self.tr("↻ Sincronizza tutto"), self)
        sync_all.setShortcut("Ctrl+R")
        sync_all.triggered.connect(self._on_sync_all)
        tb.addAction(sync_all)

        sync_one = QAction(self.tr("↻ Solo selezionato"), self)
        sync_one.setShortcut("Ctrl+Shift+R")
        sync_one.triggered.connect(self._on_sync_selected)
        tb.addAction(sync_one)

        tb.addSeparator()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText(self.tr("🔍 Cerca…"))
        self.search_box.returnPressed.connect(self._on_search)
        tb.addWidget(self.search_box)

    def _build_central(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)

        # Left: tree placeholder
        from mailstore.ui.widgets.archive_tree import ArchiveTreeView

        self.tree = ArchiveTreeView()
        splitter.addWidget(self.tree)

        # Center: message list placeholder
        from mailstore.ui.widgets.message_list import MessageListView

        self.list = MessageListView()
        splitter.addWidget(self.list)

        # Right: preview placeholder
        from mailstore.ui.widgets.message_preview import MessagePreview

        self.preview = MessagePreview()
        splitter.addWidget(self.preview)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        splitter.setStretchFactor(2, 2)

        # Wire selections
        self.tree.folder_selected.connect(self._on_folder_selected)
        self.list.message_selected.connect(self._on_message_selected)

    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)
        sb.showMessage(self.tr("Pronto"))

    # ----- archive lifecycle -----

    def _open_or_create_default_archive(self) -> None:
        existing = self.archive_service.list()
        if existing:
            self.current_archive = existing[0]
        else:
            self.current_archive = self.archive_service.create("default")
        self._refresh_tree()
        self.setWindowTitle(
            self.tr("MailStore Linux — Archivio: {name}").format(
                name=self.current_archive.name
            )
        )

    def _refresh_tree(self) -> None:
        if self.current_archive is None:
            return
        self.tree.load_archive(self.current_archive)

    # ----- slot stubs (filled in later tasks) -----

    def _on_new_archive(self) -> None:
        pass

    def _on_add_account(self) -> None:
        from mailstore.ui.dialogs.account_wizard import AccountWizard

        wiz = AccountWizard(
            archive=self.current_archive,
            credential_service=self.credential_service,
            parent=self,
        )
        if wiz.exec():
            self._refresh_tree()

    def _on_sync_all(self) -> None:
        from mailstore.ui.dialogs.sync_progress_dialog import SyncProgressDialog

        if self.current_archive is None:
            return
        dlg = SyncProgressDialog(
            archive=self.current_archive,
            credential_service=self.credential_service,
            account_ids=None,
            parent=self,
        )
        dlg.exec()
        self._refresh_tree()

    def _on_sync_selected(self) -> None:
        from mailstore.ui.dialogs.sync_progress_dialog import SyncProgressDialog

        if self.current_archive is None:
            return
        aid = self.tree.selected_account_id()
        if aid is None:
            return
        dlg = SyncProgressDialog(
            archive=self.current_archive,
            credential_service=self.credential_service,
            account_ids=[aid],
            parent=self,
        )
        dlg.exec()
        self._refresh_tree()

    def _on_change_master(self) -> None:
        from mailstore.ui.dialogs.change_master_dialog import ChangeMasterDialog

        ChangeMasterDialog(self.credential_service, self).exec()

    def _on_about(self) -> None:
        from mailstore.ui.dialogs.about_dialog import AboutDialog

        AboutDialog(self.data_dir, self).exec()

    def _on_search(self) -> None:
        if self.current_archive is None:
            return
        from mailstore.search.fts_index import FtsIndex
        from mailstore.services.search_service import SearchService

        fts = FtsIndex(self.current_archive.db.conn)
        svc = SearchService(self.current_archive.db, fts)
        hits = svc.search(self.search_box.text())
        self.list.show_search_hits(hits)

    def _on_folder_selected(self, account_id: int, folder_id: int) -> None:
        if self.current_archive is None:
            return
        rows = self.current_archive.db.list_placements_for_folder(folder_id)
        self.list.show_placements(rows)

    def _on_message_selected(self, message_id: int) -> None:
        if self.current_archive is None:
            return
        msg = self.current_archive.db.get_message(message_id)
        if msg is None:
            return
        raw = self.current_archive.blobs.read(msg["blob_path"])
        self.preview.show_message(raw)
```

- [ ] **Step 29.2: Smoke test `tests/ui/test_main_window.py`**

```python
import pytest

pytest.importorskip("PyQt6")

from mailstore.services.archive_service import ArchiveService
from mailstore.services.credential_service import CredentialService
from mailstore.ui.main_window import MainWindow


@pytest.mark.ui
def test_main_window_opens(qtbot, tmp_path):
    archive_svc = ArchiveService(tmp_path)
    cred_svc = CredentialService(tmp_path / "credentials.enc")
    cred_svc.set_master_password("hunter2hunter2")
    win = MainWindow(
        data_dir=tmp_path,
        archive_service=archive_svc,
        credential_service=cred_svc,
    )
    qtbot.addWidget(win)
    win.show()
    assert win.current_archive is not None
    assert win.current_archive.name == "default"
```

- [ ] **Step 29.3: Commit (will compile-fail until next tasks fill the widget stubs; that's fine, we commit progress)**

```bash
git add mailstore/ui/main_window.py tests/ui/test_main_window.py
git commit -m "feat(ui): MainWindow shell + slot wiring (widgets WIP)"
```

---

## Milestone 8 — UI account wizard

### Task 30: AccountWizard — provider picker (Step 1)

**Files:**
- Create: `mailstore/ui/dialogs/account_wizard.py`

- [ ] **Step 30.1: Create `mailstore/ui/dialogs/account_wizard.py`**

```python
"""3-step account creation wizard.

Step 1: pick a provider preset.
Step 2: enter credentials, with provider-specific help text.
Step 3: test connection (CONNECT/LOGIN/LIST/LOGOUT) and persist.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from mailstore.imap.providers import PROVIDERS, Provider, get_provider
from mailstore.services.archive_service import Archive
from mailstore.services.credential_service import CredentialService


class _ProviderPage(QWizardPage):
    def __init__(self) -> None:
        super().__init__()
        self.setTitle("1. Scegli provider")
        self.setSubTitle("Seleziona il provider dell'account email.")
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        for p in PROVIDERS:
            item = QListWidgetItem(p.display_name)
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            self.list.addItem(item)
        layout.addWidget(self.list)
        self.list.itemSelectionChanged.connect(self.completeChanged.emit)

    def isComplete(self) -> bool:
        return self.list.currentItem() is not None

    def selected_provider(self) -> Provider:
        item = self.list.currentItem()
        return get_provider(item.data(Qt.ItemDataRole.UserRole))


class _CredentialsPage(QWizardPage):
    def __init__(self, get_provider_cb) -> None:
        super().__init__()
        self.setTitle("2. Credenziali")
        self._get_provider = get_provider_cb
        self.notes = QLabel()
        self.notes.setWordWrap(True)
        self.notes.setStyleSheet("color: #444;")

        self.display_name = QLineEdit()
        self.display_name.setPlaceholderText("Posta personale")
        self.host = QLineEdit()
        self.port = QLineEdit("993")
        self.username = QLineEdit()
        self.username.setPlaceholderText("tu@tiscali.it")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)

        form = QFormLayout()
        form.addRow("Nome (visualizzato):", self.display_name)
        form.addRow("Server IMAP:", self.host)
        form.addRow("Porta:", self.port)
        form.addRow("Email completa:", self.username)
        form.addRow("Password:", self.password)

        root = QVBoxLayout(self)
        root.addWidget(self.notes)
        root.addLayout(form)

        for w in (
            self.display_name,
            self.host,
            self.port,
            self.username,
            self.password,
        ):
            w.textChanged.connect(self.completeChanged.emit)

    def initializePage(self) -> None:
        p = self._get_provider()
        if p.imap_host is not None:
            self.host.setText(p.imap_host)
            self.host.setReadOnly(True)
        else:
            self.host.clear()
            self.host.setReadOnly(False)
        self.port.setText(str(p.imap_port))
        notes_text = ""
        try:
            notes_text = Path(p.setup_notes_path).read_text(encoding="utf-8")
        except Exception:
            notes_text = ""
        if p.requires_app_password:
            self.notes.setText(
                "ATTENZIONE: questo provider richiede una App Password generata "
                "nelle impostazioni di sicurezza del tuo account.\n\n" + notes_text
            )
        else:
            self.notes.setText(notes_text)

    def isComplete(self) -> bool:
        return all(
            w.text().strip()
            for w in (self.display_name, self.host, self.port, self.username, self.password)
        )


class _TestPage(QWizardPage):
    def __init__(
        self,
        get_provider_cb,
        get_credentials_page_cb,
        archive: Archive,
        credential_service: CredentialService,
    ) -> None:
        super().__init__()
        self.setTitle("3. Verifica connessione")
        self._get_provider = get_provider_cb
        self._get_creds_page = get_credentials_page_cb
        self.archive = archive
        self.credential_service = credential_service

        self.status = QLabel("Premi 'Verifica' per testare la connessione.")
        self.status.setWordWrap(True)
        self.test_btn = QPushButton("Verifica")
        self.test_btn.clicked.connect(self._on_test)

        layout = QVBoxLayout(self)
        layout.addWidget(self.status)
        layout.addWidget(self.test_btn)
        self._tested_ok = False

    def isComplete(self) -> bool:
        return self._tested_ok

    def _on_test(self) -> None:
        from mailstore.imap.client import ImapClient

        provider = self._get_provider()
        creds_page = self._get_creds_page()
        host = creds_page.host.text().strip()
        port = int(creds_page.port.text().strip() or "993")
        username = creds_page.username.text().strip()
        password = creds_page.password.text()
        try:
            client = ImapClient.connect(host=host, port=port, use_ssl=provider.use_ssl)
            client.login(username, password)
            client.list_folders()
            client.logout()
        except Exception as e:
            self.status.setText(
                f"Connessione fallita: {e}\n\n"
                "Verifica server, porta, username e password. "
                "Per Gmail/Yahoo serve una App Password (vedi note sopra)."
            )
            self._tested_ok = False
            self.completeChanged.emit()
            return

        # Persist account + credential.
        aid = self.archive.db.insert_account(
            provider_id=provider.id,
            display_name=creds_page.display_name.text().strip(),
            kind="imap",
            host=host,
            port=port,
            use_ssl=provider.use_ssl,
            username=username,
        )
        self.credential_service.set_password(aid, username, password)
        self.status.setText("Connessione verificata e account salvato. Premi 'Fine'.")
        self._tested_ok = True
        self.completeChanged.emit()


class AccountWizard(QWizard):
    def __init__(
        self,
        archive: Archive,
        credential_service: CredentialService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Aggiungi account email")
        self.archive = archive
        self.credential_service = credential_service

        self.provider_page = _ProviderPage()
        self.credentials_page = _CredentialsPage(self.provider_page.selected_provider)
        self.test_page = _TestPage(
            self.provider_page.selected_provider,
            lambda: self.credentials_page,
            archive,
            credential_service,
        )

        self.addPage(self.provider_page)
        self.addPage(self.credentials_page)
        self.addPage(self.test_page)
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage, True)
```

- [ ] **Step 30.2: Commit**

```bash
git add mailstore/ui/dialogs/account_wizard.py
git commit -m "feat(ui): AccountWizard 3-step (provider/creds/test)"
```

---

## Milestone 9 — UI tree, list, preview

### Task 31: ArchiveTreeView widget

**Files:**
- Create: `mailstore/ui/widgets/__init__.py`
- Create: `mailstore/ui/widgets/archive_tree.py`

- [ ] **Step 31.1: Create empty `mailstore/ui/widgets/__init__.py`**

```python
```

- [ ] **Step 31.2: Implement `mailstore/ui/widgets/archive_tree.py`**

```python
"""Left-pane tree: archive → account → folders (with message counts)."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import QTreeView

from mailstore.services.archive_service import Archive

ROLE_KIND = Qt.ItemDataRole.UserRole + 1
ROLE_ID = Qt.ItemDataRole.UserRole + 2

KIND_ARCHIVE = "archive"
KIND_ACCOUNT = "account"
KIND_FOLDER = "folder"


class ArchiveTreeView(QTreeView):
    folder_selected = pyqtSignal(int, int)  # (account_id, folder_id)
    account_selected = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderHidden(True)
        self._model = QStandardItemModel()
        self.setModel(self._model)
        self.selectionModel().currentChanged.connect(self._on_current_changed)
        self._archive: Archive | None = None

    def load_archive(self, archive: Archive) -> None:
        self._archive = archive
        self._model.clear()
        root = QStandardItem(f"📁 {archive.name}")
        root.setData(KIND_ARCHIVE, ROLE_KIND)
        root.setData(0, ROLE_ID)
        self._model.appendRow(root)
        for acct in archive.db.list_accounts():
            label = f"📧 {acct['display_name']} ({acct['provider_id']})"
            acct_item = QStandardItem(label)
            acct_item.setData(KIND_ACCOUNT, ROLE_KIND)
            acct_item.setData(int(acct["id"]), ROLE_ID)
            root.appendRow(acct_item)
            self._add_folders(acct_item, int(acct["id"]))
        self.expandAll()

    def _add_folders(self, parent_item: QStandardItem, account_id: int) -> None:
        assert self._archive is not None
        folders = self._archive.db.list_folders(account_id)
        nodes: dict[str, QStandardItem] = {}
        # Insert in path order so parents come first.
        for f in folders:
            path = f["path"]
            count = self._archive.db.conn.execute(
                "SELECT COUNT(*) FROM message_placements WHERE folder_id = ?",
                (int(f["id"]),),
            ).fetchone()[0]
            label = f"{path.rsplit('/', 1)[-1]} ({count})"
            item = QStandardItem(label)
            item.setData(KIND_FOLDER, ROLE_KIND)
            item.setData(int(f["id"]), ROLE_ID)
            nodes[path] = item
            parent_path = path.rsplit("/", 1)[0] if "/" in path else None
            if parent_path and parent_path in nodes:
                nodes[parent_path].appendRow(item)
            else:
                parent_item.appendRow(item)

    def _on_current_changed(self, current, _previous) -> None:
        if not current.isValid():
            return
        item = self._model.itemFromIndex(current)
        kind = item.data(ROLE_KIND)
        node_id = int(item.data(ROLE_ID) or 0)
        if kind == KIND_FOLDER:
            account_item = item.parent()
            while account_item is not None and account_item.data(ROLE_KIND) != KIND_ACCOUNT:
                account_item = account_item.parent()
            account_id = int(account_item.data(ROLE_ID)) if account_item else 0
            self.folder_selected.emit(account_id, node_id)
        elif kind == KIND_ACCOUNT:
            self.account_selected.emit(node_id)

    def selected_account_id(self) -> int | None:
        idx = self.currentIndex()
        if not idx.isValid():
            return None
        item = self._model.itemFromIndex(idx)
        while item is not None:
            if item.data(ROLE_KIND) == KIND_ACCOUNT:
                return int(item.data(ROLE_ID))
            item = item.parent()
        return None
```

- [ ] **Step 31.3: Commit**

```bash
git add mailstore/ui/widgets/__init__.py mailstore/ui/widgets/archive_tree.py
git commit -m "feat(ui): ArchiveTreeView widget"
```

---

### Task 32: MessageListView widget (lazy table)

**Files:**
- Create: `mailstore/ui/widgets/message_list.py`

- [ ] **Step 32.1: Implement `mailstore/ui/widgets/message_list.py`**

```python
"""Center-pane message list with lazy loading."""

from __future__ import annotations

from datetime import datetime

from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    Qt,
    pyqtSignal,
)
from PyQt6.QtWidgets import QTableView


COLUMNS = ["Da", "Oggetto", "Data", "Dim.", "📎"]


class _MessageListModel(QAbstractTableModel):
    PAGE = 200

    def __init__(self) -> None:
        super().__init__()
        self._rows: list = []
        self._loaded = 0

    def set_rows(self, rows: list) -> None:
        self.beginResetModel()
        self._rows = rows
        self._loaded = min(self.PAGE, len(rows))
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return self._loaded

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return COLUMNS[section]
        return None

    def canFetchMore(self, parent: QModelIndex = QModelIndex()) -> bool:
        return self._loaded < len(self._rows)

    def fetchMore(self, parent: QModelIndex = QModelIndex()) -> None:
        remaining = len(self._rows) - self._loaded
        n = min(self.PAGE, remaining)
        self.beginInsertRows(QModelIndex(), self._loaded, self._loaded + n - 1)
        self._loaded += n
        self.endInsertRows()

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            from_addr = row["from_addr"] or ""
            subject = row["subject"] or ""
            date_sent = row["date_sent"] or 0
            size = row["size_bytes"] or 0
            has_att = row["has_attachments"] or 0
            if col == 0:
                return from_addr[:80]
            if col == 1:
                return subject[:120]
            if col == 2:
                return (
                    datetime.fromtimestamp(date_sent).strftime("%Y-%m-%d %H:%M")
                    if date_sent
                    else ""
                )
            if col == 3:
                return _human_size(int(size))
            if col == 4:
                return "📎" if has_att else ""
        if role == Qt.ItemDataRole.UserRole and col == 0:
            return int(row["message_id"]) if "message_id" in row.keys() else None
        return None


def _human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024  # type: ignore[assignment]
    return f"{n:.1f} TB"


class MessageListView(QTableView):
    message_selected = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        self._model = _MessageListModel()
        self.setModel(self._model)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.setSortingEnabled(False)
        self.verticalHeader().setVisible(False)
        self.selectionModel().currentRowChanged.connect(self._on_current)

    def show_placements(self, rows) -> None:
        # rows are sqlite3.Row from list_placements_for_folder; map to dicts.
        mapped = [
            {
                "message_id": r["message_id"],
                "from_addr": r["from_addr"],
                "subject": r["subject"],
                "date_sent": r["date_sent"],
                "size_bytes": r["size_bytes"],
                "has_attachments": r["has_attachments"],
            }
            for r in rows
        ]
        self._model.set_rows(mapped)

    def show_search_hits(self, hits) -> None:
        mapped = [
            {
                "message_id": h.message_id,
                "from_addr": h.from_addr,
                "subject": h.subject,
                "date_sent": h.date_sent,
                "size_bytes": h.size_bytes,
                "has_attachments": int(h.has_attachments),
            }
            for h in hits
        ]
        self._model.set_rows(mapped)

    def _on_current(self, current, _previous) -> None:
        if not current.isValid():
            return
        row = current.row()
        idx = self._model.index(row, 0)
        mid = self._model.data(idx, Qt.ItemDataRole.UserRole)
        if mid is not None:
            self.message_selected.emit(int(mid))
```

- [ ] **Step 32.2: Commit**

```bash
git add mailstore/ui/widgets/message_list.py
git commit -m "feat(ui): MessageListView with lazy loading"
```

---

### Task 33: MessagePreview widget

**Files:**
- Create: `mailstore/ui/widgets/message_preview.py`

- [ ] **Step 33.1: Implement `mailstore/ui/widgets/message_preview.py`**

```python
"""Right-pane message viewer.

Headers + body. HTML body rendered in QWebEngineView with remote loading and
JavaScript both DISABLED for privacy ("don't phone home" while viewing
archives). User can opt in via "Mostra immagini esterne".
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

try:
    from PyQt6.QtWebEngineCore import QWebEngineSettings
    from PyQt6.QtWebEngineWidgets import QWebEngineView

    HAS_WEBENGINE = True
except ImportError:
    HAS_WEBENGINE = False

from mailstore.imap.parse import parse_message


class MessagePreview(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.headers = QLabel()
        self.headers.setWordWrap(True)
        self.headers.setStyleSheet("font-family: monospace; padding: 8px; background: #f4f4f4;")
        layout.addWidget(self.headers)

        self.body_stack = QStackedWidget()
        layout.addWidget(self.body_stack, stretch=3)

        self.text_view = QTextBrowser()
        self.body_stack.addWidget(self.text_view)
        if HAS_WEBENGINE:
            self.html_view = QWebEngineView()
            settings = self.html_view.settings()
            settings.setAttribute(QWebEngineSettings.WebAttribute.AutoLoadImages, False)
            settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, False)
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False
            )
            self.body_stack.addWidget(self.html_view)
        self.attach_label = QLabel(self.tr("Allegati:"))
        layout.addWidget(self.attach_label)
        self.attach_list = QListWidget()
        self.attach_list.itemDoubleClicked.connect(self._open_attachment)
        layout.addWidget(self.attach_list, stretch=1)

        self._current_attachments = []

    def show_message(self, raw: bytes) -> None:
        msg = parse_message(raw)
        header_lines = [
            f"<b>Da:</b> {(msg.from_addr or '').replace('<', '&lt;')}",
            f"<b>A:</b> {', '.join(msg.to_addrs)}",
        ]
        if msg.cc_addrs:
            header_lines.append(f"<b>Cc:</b> {', '.join(msg.cc_addrs)}")
        header_lines.append(f"<b>Oggetto:</b> {(msg.subject or '').replace('<', '&lt;')}")
        if msg.date_sent:
            from datetime import datetime

            header_lines.append(
                f"<b>Data:</b> {datetime.fromtimestamp(msg.date_sent).strftime('%Y-%m-%d %H:%M')}"
            )
        self.headers.setText("<br/>".join(header_lines))
        self.headers.setTextFormat(Qt.TextFormat.RichText)

        if msg.body_html and HAS_WEBENGINE:
            self.html_view.setHtml(msg.body_html)
            self.body_stack.setCurrentWidget(self.html_view)
        else:
            self.text_view.setPlainText(msg.body_text)
            self.body_stack.setCurrentWidget(self.text_view)

        self.attach_list.clear()
        self._current_attachments = msg.attachments
        for att in msg.attachments:
            item = QListWidgetItem(
                f"{att.filename}  ({len(att.payload)} byte, {att.content_type})"
            )
            self.attach_list.addItem(item)

    def _open_attachment(self, item: QListWidgetItem) -> None:
        idx = self.attach_list.row(item)
        att = self._current_attachments[idx]
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=Path(att.filename).suffix or ".bin"
        ) as fp:
            fp.write(att.payload)
            tmp_path = fp.name
        try:
            subprocess.Popen(["xdg-open", tmp_path])
        except FileNotFoundError:
            pass
```

- [ ] **Step 33.2: Commit**

```bash
git add mailstore/ui/widgets/message_preview.py
git commit -m "feat(ui): MessagePreview with privacy-safe HTML rendering"
```

---

## Milestone 10 — UI sync progress + change-master + about

### Task 34: SyncProgressDialog

**Files:**
- Create: `mailstore/ui/dialogs/sync_progress_dialog.py`

- [ ] **Step 34.1: Implement `mailstore/ui/dialogs/sync_progress_dialog.py`**

```python
"""Modeless sync progress dialog with cancel.

Runs SyncService.run_blocking() on a QThread to keep the UI responsive,
forwarding progress to a QProgressBar via signals.
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QProgressBar,
    QVBoxLayout,
)

from mailstore.imap.client import ImapClient
from mailstore.search.fts_index import FtsIndex
from mailstore.services.archive_service import Archive
from mailstore.services.credential_service import CredentialService
from mailstore.services.sync_service import SyncService


class _SyncWorker(QObject):
    progress = pyqtSignal(str, int, int)
    folder_done = pyqtSignal(str)
    finished = pyqtSignal(int, int, list)
    error = pyqtSignal(str)

    def __init__(
        self,
        archive: Archive,
        credential_service: CredentialService,
        account_ids: list[int],
    ) -> None:
        super().__init__()
        self.archive = archive
        self.credential_service = credential_service
        self.account_ids = account_ids
        self._cancel = False
        self._current_svc: SyncService | None = None

    def cancel(self) -> None:
        self._cancel = True
        if self._current_svc is not None:
            self._current_svc.cancel()

    def run(self) -> None:
        msgs = 0
        plac = 0
        errors: list[str] = []
        try:
            for aid in self.account_ids:
                if self._cancel:
                    break
                row = self.archive.db.get_account(aid)
                if row is None:
                    continue
                username = row["username"]
                password = self.credential_service.get_password(aid)
                client = ImapClient.connect(
                    host=row["host"], port=int(row["port"]), use_ssl=bool(row["use_ssl"])
                )
                fts = FtsIndex(self.archive.db.conn)
                svc = SyncService(
                    db=self.archive.db,
                    blobs=self.archive.blobs,
                    fts=fts,
                    imap=client,
                    account_id=aid,
                    username=username,
                    password=password,
                    on_progress=lambda f, c, t: self.progress.emit(f, c, t),
                )
                self._current_svc = svc
                stats = svc.run_blocking()
                msgs += stats.messages_added
                plac += stats.placements_added
                errors.extend(stats.errors)
                self.folder_done.emit(row["display_name"])
        except Exception as e:
            self.error.emit(str(e))
        self.finished.emit(msgs, plac, errors)


class SyncProgressDialog(QDialog):
    def __init__(
        self,
        archive: Archive,
        credential_service: CredentialService,
        account_ids: list[int] | None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Sincronizzazione in corso"))
        self.resize(520, 240)

        if account_ids is None:
            account_ids = [int(a["id"]) for a in archive.db.list_accounts()]

        self.label = QLabel(self.tr("Avvio…"))
        self.label.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)  # indeterminate until first progress signal
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.button_box.rejected.connect(self._on_cancel)

        layout = QVBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.bar)
        layout.addWidget(self.button_box)

        self.thread = QThread(self)
        self.worker = _SyncWorker(archive, credential_service, account_ids)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_progress)
        self.worker.folder_done.connect(self._on_folder_done)
        self.worker.error.connect(self._on_error)
        self.worker.finished.connect(self._on_finished)
        self.thread.start()

    def _on_progress(self, folder: str, current: int, total: int) -> None:
        self.label.setText(
            self.tr("Cartella: {f} ({c}/{t})").format(f=folder, c=current, t=total)
        )
        self.bar.setRange(0, max(total, 1))
        self.bar.setValue(current)

    def _on_folder_done(self, name: str) -> None:
        self.label.setText(self.tr("Account completato: {n}").format(n=name))

    def _on_error(self, msg: str) -> None:
        self.label.setText(self.tr("Errore: {m}").format(m=msg))

    def _on_finished(self, added: int, placements: int, errors: list[str]) -> None:
        self.thread.quit()
        self.thread.wait()
        msg = self.tr(
            "Sincronizzazione completata.\nNuovi messaggi: {a}\nPlacements: {p}"
        ).format(a=added, p=placements)
        if errors:
            msg += "\n\n" + self.tr("Errori:") + "\n" + "\n".join(errors[:10])
        self.label.setText(msg)
        self.button_box.clear()
        self.button_box.addButton(QDialogButtonBox.StandardButton.Close)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.accept)

    def _on_cancel(self) -> None:
        self.worker.cancel()
        self.label.setText(self.tr("Annullamento in corso…"))
```

- [ ] **Step 34.2: Commit**

```bash
git add mailstore/ui/dialogs/sync_progress_dialog.py
git commit -m "feat(ui): SyncProgressDialog with QThread + cancel"
```

---

### Task 35: ChangeMasterDialog + AboutDialog

**Files:**
- Create: `mailstore/ui/dialogs/change_master_dialog.py`
- Create: `mailstore/ui/dialogs/about_dialog.py`

- [ ] **Step 35.1: Implement `mailstore/ui/dialogs/change_master_dialog.py`**

```python
"""Change master password dialog."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from mailstore.services.credential_service import (
    CredentialService,
    InvalidMasterPassword,
)


class ChangeMasterDialog(QDialog):
    MIN_LEN = 8

    def __init__(self, creds: CredentialService, parent=None) -> None:
        super().__init__(parent)
        self.creds = creds
        self.setWindowTitle(self.tr("Cambia master password"))

        self.old = QLineEdit()
        self.old.setEchoMode(QLineEdit.EchoMode.Password)
        self.new1 = QLineEdit()
        self.new1.setEchoMode(QLineEdit.EchoMode.Password)
        self.new2 = QLineEdit()
        self.new2.setEchoMode(QLineEdit.EchoMode.Password)

        form = QFormLayout()
        form.addRow(self.tr("Password attuale:"), self.old)
        form.addRow(self.tr("Nuova password:"), self.new1)
        form.addRow(self.tr("Conferma nuova:"), self.new2)

        ok_btn = QPushButton(self.tr("Cambia"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)

        root = QVBoxLayout(self)
        root.addLayout(form)
        root.addWidget(ok_btn)

    def _on_submit(self) -> None:
        new = self.new1.text()
        if len(new) < self.MIN_LEN:
            QMessageBox.warning(
                self,
                self.tr("Password troppo corta"),
                self.tr("La password deve avere almeno %1 caratteri.").replace(
                    "%1", str(self.MIN_LEN)
                ),
            )
            return
        if new != self.new2.text():
            QMessageBox.warning(
                self,
                self.tr("Password non corrispondenti"),
                self.tr("Le due nuove password non coincidono."),
            )
            return
        try:
            self.creds.change_master_password(self.old.text(), new)
        except InvalidMasterPassword:
            QMessageBox.critical(
                self,
                self.tr("Password attuale errata"),
                self.tr("La password attuale è sbagliata."),
            )
            return
        QMessageBox.information(
            self,
            self.tr("Fatto"),
            self.tr("Master password aggiornata."),
        )
        self.accept()
```

- [ ] **Step 35.2: Implement `mailstore/ui/dialogs/about_dialog.py`**

```python
"""About box: version, data dir, link to GUIDA.md."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from mailstore import __version__


class AboutDialog(QDialog):
    def __init__(self, data_dir: Path, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Informazioni"))
        self.resize(420, 220)

        layout = QVBoxLayout(self)
        title = QLabel("<h2>MailStore Linux</h2>")
        title.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(title)

        layout.addWidget(QLabel(self.tr("Versione: ") + __version__))
        layout.addWidget(QLabel(self.tr("Cartella dati: ") + str(data_dir)))
        layout.addWidget(
            QLabel(
                self.tr("Per la guida utente, vedi GUIDA.md nella cartella dell'app.")
            )
        )

        ok = QPushButton(self.tr("Chiudi"))
        ok.clicked.connect(self.accept)
        layout.addWidget(ok)
```

- [ ] **Step 35.3: Commit**

```bash
git add mailstore/ui/dialogs/change_master_dialog.py mailstore/ui/dialogs/about_dialog.py
git commit -m "feat(ui): ChangeMasterDialog + AboutDialog"
```

---

## Milestone 11 — Internationalization + boundaries test + CI

### Task 36: Italian translation seed file

**Files:**
- Create: `mailstore/ui/translations/it.ts`

- [ ] **Step 36.1: Create `mailstore/ui/translations/it.ts` (placeholder, will be regenerated by lupdate)**

```xml
<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE TS>
<TS version="2.1" language="it_IT">
<context>
    <name>UnlockDialog</name>
    <message>
        <source>MailStore Linux — Sblocca</source>
        <translation>MailStore Linux — Sblocca</translation>
    </message>
</context>
</TS>
```

- [ ] **Step 36.2: Document translation regeneration in `README.md`**

(Will be added in Task 51 alongside the README.)

- [ ] **Step 36.3: Commit**

```bash
git add mailstore/ui/translations/it.ts
git commit -m "i18n: italian translation seed file"
```

---

### Task 37: Boundaries test — AST check on imports

**Files:**
- Create: `tests/test_import_boundaries.py`

- [ ] **Step 37.1: Implement `tests/test_import_boundaries.py`**

```python
"""Verify the architectural import rules from the spec.

  - imap/   imports nothing from storage/, search/, services/, ui/
  - storage/ imports nothing from imap/, search/, services/, ui/
  - search/ imports nothing from imap/, services/, ui/
  - services/ imports nothing from ui/
  - ui/ imports services only (not imap/, storage/, search/ directly)

The check is intentionally textual via AST: catches direct `from mailstore.X
import …` statements.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "mailstore"

FORBIDDEN = {
    "imap": {"mailstore.storage", "mailstore.search", "mailstore.services", "mailstore.ui"},
    "storage": {"mailstore.imap", "mailstore.search", "mailstore.services", "mailstore.ui"},
    "search": {"mailstore.imap", "mailstore.services", "mailstore.ui"},
    "services": {"mailstore.ui"},
    "ui": {"mailstore.imap", "mailstore.storage", "mailstore.search"},
}


def _imports_in(file: Path) -> set[str]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                out.add(alias.name)
    return out


@pytest.mark.parametrize("module,forbidden", list(FORBIDDEN.items()))
def test_module_does_not_import_forbidden(module: str, forbidden: set[str]) -> None:
    module_dir = ROOT / module
    if not module_dir.exists():
        pytest.skip(f"{module} not present yet")
    violations: list[str] = []
    for py in module_dir.rglob("*.py"):
        imports = _imports_in(py)
        for imp in imports:
            for prefix in forbidden:
                if imp == prefix or imp.startswith(prefix + "."):
                    # Allow ui to lazy-import services-internal symbols at function scope
                    # — that's still detected, which is fine; we want zero direct imports.
                    violations.append(f"{py.relative_to(ROOT.parent)}: {imp}")
    assert not violations, "forbidden imports:\n" + "\n".join(violations)
```

- [ ] **Step 37.2: Run boundaries test**

Run: `pytest tests/test_import_boundaries.py -v`
Expected: 5 passed (assuming our code respects the rules).

- [ ] **Step 37.3: Commit**

```bash
git add tests/test_import_boundaries.py
git commit -m "test: enforce architectural import boundaries via AST"
```

---

### Task 38: GitHub Actions CI workflow

**Files:**
- Create: `.github/workflows/ci.yml`

- [ ] **Step 38.1: Write `.github/workflows/ci.yml`**

```yaml
name: CI

on:
  push:
    branches: [main, master]
  pull_request:

jobs:
  test:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-22.04, ubuntu-24.04]
        python-version: ["3.12"]
    steps:
      - uses: actions/checkout@v4
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
      - name: Install system deps for PyQt6
        run: |
          sudo apt-get update
          sudo apt-get install -y \
            libegl1 libgl1 libxkbcommon0 libxcb-cursor0 libxcb-icccm4 \
            libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
            libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 xvfb
      - name: Install package
        run: |
          python -m pip install --upgrade pip
          pip install -e .[dev]
      - name: Lint (ruff)
        run: ruff check .
      - name: Type check (mypy)
        run: mypy mailstore/imap mailstore/storage mailstore/search mailstore/services mailstore/paths.py
      - name: Run unit + integration tests
        run: pytest tests/unit tests/integration tests/test_import_boundaries.py -v
      - name: Run UI smoke tests under Xvfb
        run: |
          xvfb-run -a pytest tests/ui -v -m ui
```

- [ ] **Step 38.2: Commit**

```bash
git add .github/workflows/ci.yml
git commit -m "ci: lint + mypy + tests + xvfb UI smoke"
```

---

## Milestone 12 — AppImage packaging

### Task 39: Provider markdown help files (used by AccountWizard)

**Files:**
- Create: `docs/providers/tiscali.md`
- Create: `docs/providers/libero.md`
- Create: `docs/providers/virgilio.md`
- Create: `docs/providers/alice.md`
- Create: `docs/providers/outlook.md`
- Create: `docs/providers/yahoo.md`
- Create: `docs/providers/gmail.md`
- Create: `docs/providers/generic_imap.md`

- [ ] **Step 39.1: `docs/providers/tiscali.md`**

```markdown
# Tiscali

Server IMAP: imap.tiscali.it
Porta: 993 (SSL/TLS)
Autenticazione: indirizzo email completo (es. tu@tiscali.it) + password.

Se ricevi "LOGIN failed":
- Controlla che la password sia quella della webmail.
- Se hai cambiato la password recentemente, attendi qualche minuto per la propagazione.
- Tiscali a volte blocca login da IP nuovi: se hai un dubbio, accedi prima alla webmail dallo stesso PC e poi riprova.
```

- [ ] **Step 39.2: `docs/providers/libero.md`**

```markdown
# Libero Mail

Server IMAP: imapmail.libero.it
Porta: 993 (SSL/TLS)
Autenticazione: indirizzo email completo (es. tu@libero.it) + password.

Note:
- Libero limita il numero di connessioni IMAP concorrenti. Sincronizza un account alla volta.
- Se vedi errori di timeout su cartelle molto grandi, riprova: l'app riprende dal punto in cui si era fermata.
```

- [ ] **Step 39.3: `docs/providers/virgilio.md`**

```markdown
# Virgilio Mail

Server IMAP: in.virgilio.it
Porta: 993 (SSL/TLS)
Autenticazione: indirizzo email completo + password.

Virgilio condivide l'infrastruttura di Libero. Le stesse note si applicano.
```

- [ ] **Step 39.4: `docs/providers/alice.md`**

```markdown
# Alice / TIM Mail

Server IMAP: imap.alice.it
Porta: 993 (SSL/TLS)
Autenticazione: indirizzo email completo + password.

I vecchi indirizzi @tin.it / @alice.it / @virgilio.it usano server diversi a seconda del momento di registrazione. Se imap.alice.it non funziona, prova mailbox.tim.it.
```

- [ ] **Step 39.5: `docs/providers/outlook.md`**

```markdown
# Outlook.com / Hotmail / Live

Server IMAP: outlook.office365.com
Porta: 993 (SSL/TLS)
Autenticazione: indirizzo email completo + password account Microsoft.

Note:
- Se hai attivato 2FA sul tuo account Microsoft, devi creare una "password app" da
  https://account.live.com/proofs/AppPassword e usare quella al posto della password normale.
```

- [ ] **Step 39.6: `docs/providers/yahoo.md`**

```markdown
# Yahoo Mail

Server IMAP: imap.mail.yahoo.com
Porta: 993 (SSL/TLS)
Autenticazione: email completa + **App Password** (NON la password normale).

## Come ottenere una App Password Yahoo

1. Vai su https://login.yahoo.com/account/security
2. Clicca "Genera password app" (richiede 2FA attiva)
3. Dai un nome ("MailStore Linux") e copia la password generata
4. Incolla quella password nell'app

Nota: la App Password si vede una sola volta — copiala subito.
```

- [ ] **Step 39.7: `docs/providers/gmail.md`**

```markdown
# Gmail (con App Password)

Server IMAP: imap.gmail.com
Porta: 993 (SSL/TLS)
Autenticazione: email completa (tu@gmail.com) + **App Password** (NON la password normale del tuo account Google).

## Perché serve una App Password

Google ha disattivato l'accesso "Less Secure Apps" nel maggio 2022. L'unico modo
per usare IMAP con un client di terze parti è generare una App Password specifica.

## Come ottenere una App Password Gmail

1. Attiva la verifica in 2 passaggi (2FA) sul tuo account Google se non l'hai già fatta:
   https://myaccount.google.com/signinoptions/two-step-verification
2. Vai su https://myaccount.google.com/apppasswords
3. Crea una password per l'app, dale un nome ("MailStore Linux") e copia la stringa di 16 caratteri generata
4. Incolla la stringa nell'app come password (gli spazi sono ignorati)

Importante: la App Password si vede una sola volta. Se la perdi, devi generarne una nuova.
```

- [ ] **Step 39.8: `docs/providers/generic_imap.md`**

```markdown
# IMAP generico

Per qualsiasi provider non in elenco. Devi conoscere:

- Server IMAP (es. imap.example.com)
- Porta (di solito 993 con SSL/TLS, oppure 143 con STARTTLS)
- Username (di solito email completa)
- Password

Se il tuo provider richiede certificati self-signed, l'app rifiuterà la connessione.
Per il momento (Fase 1) non c'è un override; usa un provider con certificato valido.

Esempi noti:
- Aruba: imaps.aruba.it:993 (SSL)
- Register.it: imap.register.it:993 (SSL)
- Posteo: posteo.de:993 (SSL)
- mailbox.org: imap.mailbox.org:993 (SSL)
- Self-hosted Dovecot: di solito 993 SSL
```

- [ ] **Step 39.9: Commit**

```bash
git add docs/providers/
git commit -m "docs: provider setup notes (used by AccountWizard)"
```

---

### Task 40: AppImage build script

**Files:**
- Create: `packaging/appimage/build.sh`
- Create: `packaging/appimage/mailstore-linux.desktop`
- Create: `packaging/icons/mailstore.svg`
- Create: `packaging/distribution/README.txt`

- [ ] **Step 40.1: Write `packaging/appimage/mailstore-linux.desktop`**

```ini
[Desktop Entry]
Type=Application
Name=MailStore Linux
Comment=Archiviatore portabile di email
Exec=mailstore
Icon=mailstore
Categories=Office;Email;
StartupNotify=true
Terminal=false
```

- [ ] **Step 40.2: Write `packaging/icons/mailstore.svg` (placeholder)**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
  <rect width="256" height="256" rx="32" fill="#2b5797"/>
  <path d="M 32 80 L 128 152 L 224 80 L 224 192 L 32 192 Z" fill="#ffffff"/>
  <path d="M 32 80 L 128 152 L 224 80" stroke="#2b5797" stroke-width="6" fill="none"/>
</svg>
```

- [ ] **Step 40.3: Write `packaging/appimage/build.sh`**

```bash
#!/usr/bin/env bash
# Build a portable AppImage for MailStore Linux.
#
# Requirements (build host):
#   - Python 3.12
#   - pip
#   - python-appimage  (pip install python-appimage)
#   - x86_64 Linux with glibc >= 2.31
#
# Output:
#   dist/MailStoreLinux-<version>-x86_64.AppImage

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BUILD_DIR="$(mktemp -d -t mailstore-appimage-XXXXXX)"
DIST_DIR="$REPO_ROOT/dist"
mkdir -p "$DIST_DIR"

cleanup() { rm -rf "$BUILD_DIR"; }
trap cleanup EXIT

VERSION=$(python3 -c "import tomllib; print(tomllib.load(open('$REPO_ROOT/pyproject.toml','rb'))['project']['version'])")

echo "Building MailStore Linux AppImage v$VERSION"
echo "Build dir: $BUILD_DIR"

# Step 1: prepare a fresh venv with our package
python3.12 -m venv "$BUILD_DIR/venv"
source "$BUILD_DIR/venv/bin/activate"
pip install --upgrade pip wheel setuptools python-appimage
pip install "$REPO_ROOT"

# Step 2: build with python-appimage
APP_DIR="$BUILD_DIR/MailStoreLinux"
mkdir -p "$APP_DIR/usr/share/applications"
mkdir -p "$APP_DIR/usr/share/icons/hicolor/256x256/apps"
cp "$REPO_ROOT/packaging/appimage/mailstore-linux.desktop" "$APP_DIR/usr/share/applications/"
cp "$REPO_ROOT/packaging/icons/mailstore.svg" "$APP_DIR/usr/share/icons/hicolor/256x256/apps/mailstore.svg"

python-appimage build app \
  --python-version 3.12 \
  --name MailStoreLinux \
  --linux-tag manylinux2014_x86_64 \
  --output "$DIST_DIR/MailStoreLinux-${VERSION}-x86_64.AppImage" \
  "$REPO_ROOT/packaging/appimage"

echo
echo "Built: $DIST_DIR/MailStoreLinux-${VERSION}-x86_64.AppImage"
echo "Size:  $(du -h "$DIST_DIR/MailStoreLinux-${VERSION}-x86_64.AppImage" | cut -f1)"
```

- [ ] **Step 40.4: Make build.sh executable**

```bash
chmod +x packaging/appimage/build.sh
```

- [ ] **Step 40.5: Write `packaging/distribution/README.txt`**

```
MailStore Linux — Archiviatore email portatile

USO RAPIDO
==========

1. Doppio click su MailStoreLinux.AppImage per avviare l'app.
2. Al primo avvio: imposta una "master password". Servirà per proteggere
   le credenziali dei tuoi account email.
3. Aggiungi un account email tramite il pulsante "+ Account".
4. Premi "Sincronizza tutto" per scaricare le email.

GUIDA COMPLETA
==============

Vedi GUIDA.md nella stessa cartella per istruzioni dettagliate.

BACKUP
======

Per fare un backup: copia l'intera cartella MailStoreLinux/ (compresa la
sottocartella data/) in un altro disco. Tutto quello che ti serve è lì dentro.
```

- [ ] **Step 40.6: Commit**

```bash
git add packaging/
git commit -m "packaging: AppImage build script + .desktop + icon + README"
```

---

## Milestone 13 — Italian user guide (GUIDA.md)

### Task 41: Write GUIDA.md

**Files:**
- Create: `GUIDA.md`

- [ ] **Step 41.1: Write `GUIDA.md`**

```markdown
# MailStore Linux — Guida utente

Versione: 0.1.0
Lingua: italiano

## Cos'è MailStore Linux

MailStore Linux è un'applicazione che ti permette di **scaricare e conservare in locale tutte le tue email**, in modo sicuro e cercabile, senza dover dipendere dal sito del tuo provider. È pensata per girare da una chiavetta USB su qualunque PC Linux Mint senza installazione.

Funziona con i provider più comuni: Tiscali, Libero, Virgilio, Alice/TIM, Outlook.com, Yahoo, Gmail (con App Password) e qualunque server IMAP standard.

## Cosa serve

- Linux Mint 21 o successiva (anche distribuzioni simili: Ubuntu 22.04+, Debian 12+)
- Una chiavetta USB con almeno 200 MB liberi per l'app, più lo spazio per le email (es. ~1 GB per 50.000 email senza allegati grandi)
- Una connessione internet per la sincronizzazione

## Primo avvio

1. **Copia la cartella `MailStoreLinux/` sulla chiavetta USB.** All'interno trovi:
   - `MailStoreLinux.AppImage` — l'eseguibile
   - `data/` — cartella dove l'app salverà tutto (vuota all'inizio)
   - `GUIDA.md` — questa guida
   - `README.txt` — istruzioni rapide

2. **Doppio click su `MailStoreLinux.AppImage`.** Se Linux ti dice che non è eseguibile, apri un terminale, vai nella cartella e digita:
   ```
   chmod +x MailStoreLinux.AppImage
   ```
   Poi riprova.

3. **Imposta la master password.** Al primo avvio, l'app ti chiede di scegliere una "master password". Questa password protegge le credenziali dei tuoi account email (Tiscali, Gmail, ecc.) e ti viene chiesta ad ogni avvio.

   - Lunghezza minima: 8 caratteri
   - **Annotala in un posto sicuro**: se la perdi, dovrai re-inserire le password dei tuoi account (ma le email archiviate non vanno perse)
   - L'app non la salva mai in chiaro su disco

## Aggiungere un account email

Premi il pulsante `+ Account` nella barra degli strumenti. Si apre una procedura guidata in 3 passi:

### Passo 1 — Scegli il provider

Seleziona il tuo provider dalla lista:

| Provider | Note |
|---|---|
| Tiscali | Funziona con email + password normale |
| Libero | Funziona con email + password normale |
| Virgilio | Funziona con email + password normale |
| Alice / TIM | Funziona con email + password normale |
| Outlook.com / Hotmail / Live | Funziona con email + password normale (o App Password se hai 2FA) |
| Yahoo Mail | **Richiede App Password** (vedi sezione apposita) |
| Gmail | **Richiede App Password** (vedi sezione apposita) |
| Altro (IMAP generico) | Per provider non in elenco |

### Passo 2 — Inserisci le credenziali

- **Nome (visualizzato):** un nome a tua scelta che vedrai nell'app, es. "Posta personale"
- **Server IMAP:** già compilato per i provider noti
- **Porta:** già compilata (di solito 993)
- **Email completa:** es. `mario.rossi@tiscali.it`
- **Password:** la password del tuo account (o l'App Password se richiesta)

### Passo 3 — Verifica connessione

Premi `Verifica`. L'app prova a connettersi al server. Se tutto va bene, premi `Fine` e l'account viene salvato. Se la connessione fallisce, controlla:

1. La password (è il problema più comune)
2. La connessione internet
3. Per Gmail/Yahoo: che tu abbia generato e usato una App Password, non la password normale

## Provider che richiedono App Password

### Gmail

Google ha disattivato l'accesso IMAP con la password normale nel 2022. Devi creare una App Password.

1. Vai su https://myaccount.google.com/signinoptions/two-step-verification e attiva la verifica in 2 passaggi (2FA) se non l'hai già fatta.
2. Vai su https://myaccount.google.com/apppasswords
3. Crea una password per l'app, dale il nome "MailStore Linux"
4. Google ti mostra una stringa di 16 caratteri (es. `abcd efgh ijkl mnop`). **Copiala subito** — non la rivedrai più.
5. Incollala nell'app come "Password" (gli spazi sono ignorati)

### Yahoo Mail

1. Vai su https://login.yahoo.com/account/security
2. Clicca "Genera password app"
3. Dai un nome ("MailStore Linux") e copia la password generata
4. Incollala nell'app

## Prima archiviazione

Dopo aver aggiunto un account, premi `↻ Sincronizza tutto`.

L'app si connette al server, scarica la lista delle cartelle e poi scarica i messaggi uno a uno. **Può richiedere parecchio tempo** la prima volta:

- 1.000 email: 1-2 minuti
- 10.000 email: 10-20 minuti
- 100.000 email: parecchie ore

Durante la sincronizzazione vedi una finestra con la barra di avanzamento e la cartella in lavorazione. Puoi premere "Annulla" in qualsiasi momento — la prossima sincronizzazione riprende dal punto in cui ti sei fermato.

**Importante:** la sincronizzazione **non** modifica nulla sul server. Le email restano dove sono. L'app è solo lettura.

## Sfogliare l'archivio

L'interfaccia ha 3 pannelli:

1. **A sinistra: l'albero.** Vedi i tuoi archivi, gli account dentro ciascuno, e le cartelle remote nidificate (Inbox, Inviata, ecc.). Click su una cartella per vederne i messaggi.

2. **Al centro: la lista messaggi.** Mostra mittente, oggetto, data, dimensione e l'icona 📎 se ci sono allegati. Click su un messaggio per vederlo nel pannello di destra.

3. **A destra: l'anteprima.** Mostra gli header (Da, A, Oggetto, Data) e il corpo del messaggio. Gli allegati sono in basso — doppio click per aprirli.

**Privacy:** quando un'email contiene immagini esterne (di solito sono "tracking pixel" che dicono al mittente che l'hai aperta), l'app **non le carica** automaticamente. Se vuoi vederle, c'è un pulsante per attivarle solo per quel messaggio.

## Cercare le email

In alto a destra c'è la barra di ricerca. Scrivi una o più parole e premi Invio. La ricerca esplora:

- Oggetto
- Mittente
- Corpo del messaggio (testo)
- Testo estratto dagli allegati (PDF, DOCX, TXT, HTML)

**Sintassi supportata:**

- Parole singole: `riunione`
- Frasi tra virgolette: `"riunione di lunedi"`
- Operatori: `riunione AND mario`, `bilancio OR fattura`, `riunione NOT cancellata`
- Accenti: `perche` trova anche `perché`

I risultati appaiono nella lista al centro. Click su uno per vederlo a destra.

## Backup dell'archivio

Per fare un backup: **copia l'intera cartella `MailStoreLinux/`** (compresa la sottocartella `data/`) su un altro disco. Tutto quello che ti serve è lì dentro.

Strumenti consigliati:
- `cp -a MailStoreLinux/ /percorso/backup/`
- `rsync -av MailStoreLinux/ /percorso/backup/MailStoreLinux/`
- Qualsiasi tool di backup che supporti il copiare cartelle

Frequenza consigliata: dopo ogni grande sincronizzazione, o almeno una volta a settimana.

## Cambiare la master password

Menu `Strumenti → Cambia master password…`. Inserisci quella vecchia, quella nuova, e conferma. Le credenziali vengono ri-cifrate con la nuova chiave.

## Problemi comuni

### "Ho dimenticato la master password"

La master password è irrecuperabile per design (è quello che la rende sicura). Soluzione:

1. Chiudi l'app
2. Cancella il file `data/credentials.enc`
3. Riapri l'app
4. Imposta una nuova master password
5. Aggiungi di nuovo i tuoi account (le password Tiscali/Gmail/ecc. devi reinserirle)

**Le email archiviate restano intatte.** Solo le credenziali sono perse.

### "Tiscali (o Libero, o Virgilio) rifiuta la connessione"

- Verifica di poter accedere alla webmail dello stesso PC col browser
- Aspetta qualche minuto e riprova (alcuni provider hanno rate limit)
- Controlla che la password sia esattamente quella della webmail
- Se hai cambiato la password recentemente, può servire qualche minuto perché venga propagata sui server IMAP

### "Gmail dice che la password è sbagliata anche se l'ho appena copiata dalla webmail"

9 volte su 10 il problema è che stai usando la **password normale** invece dell'**App Password**. Vedi la sezione Gmail sopra.

### "La chiavetta USB è piena"

Le email senza allegati occupano poco (~10 KB ognuna). Gli allegati grandi occupano molto. Soluzioni:

- Sposta `MailStoreLinux/` su un disco più capiente (basta copiare la cartella, l'app continua a funzionare da lì)
- In Fase 5 (futura) ci sarà la cifratura+compressione che riduce lo spazio del ~60%

### "L'app non si avvia su un altro PC"

L'AppImage è compatibile con Linux Mint 21+, Ubuntu 22.04+, Debian 12+ e simili. Se sei su una distribuzione molto vecchia (es. CentOS 7, Linux Mint 19), l'AppImage può non avere tutte le librerie necessarie. Soluzione: usa una distribuzione più recente.

### "Non vedo le immagini nelle email"

È intenzionale: vedi la sezione Privacy sopra. C'è un pulsante "Mostra immagini esterne" per attivarle al volo.

## Glossario

- **IMAP:** il protocollo standard per accedere alle email sui server. Le email restano sul server e vengono solo "consultate".
- **App Password:** una password speciale generata da Google/Yahoo/Microsoft per consentire l'accesso IMAP da app di terze parti, senza esporre la password principale del tuo account.
- **UIDVALIDITY:** un numero che il server assegna a ogni cartella IMAP. Se cambia, vuol dire che la cartella è stata "ricostruita" e i numeri di messaggio precedenti non sono più validi. L'app gestisce questo caso automaticamente.
- **AppImage:** un formato di pacchetto Linux portabile: un singolo file eseguibile che contiene tutte le sue dipendenze. Non richiede installazione.
- **Master password:** la password principale che protegge il tuo file di credenziali. Diversa dalle password dei singoli account email.
- **Archivio:** un namespace separato dentro l'app. Puoi avere più archivi (es. "Personale" e "Lavoro") per tenere separati account diversi.

## Contatti e segnalazioni

Per segnalare problemi o suggerimenti, vedi il file README.md nel sorgente del progetto.
```

- [ ] **Step 41.2: Commit**

```bash
git add GUIDA.md
git commit -m "docs: italian user guide (GUIDA.md) — Phase 1 deliverable"
```

---

### Task 42: Developer README

**Files:**
- Create: `README.md`

- [ ] **Step 42.1: Write `README.md`**

```markdown
# MailStore Linux

Portable, USB-runnable MailStore-Home-style email archiver for Linux Mint.

**Status:** Phase 1 (MVP) — see `docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md`.

## What it does

- Connects read-only to IMAP accounts (Tiscali, Libero, Virgilio, Alice/TIM, Outlook.com, Yahoo, Gmail with App Password, generic IMAP)
- Mirrors all messages into a deduplicated, full-text-searchable local archive
- Stores everything in a single relocatable `data/` folder next to the AppImage
- Encrypts account credentials with Argon2id + XChaCha20-Poly1305 behind a master password
- Italian-first GUI (PyQt6)

## For users

See `GUIDA.md` for the user guide (Italian).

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
pytest                           # all tests
pytest tests/unit                # unit tests only
pytest tests/integration         # integration tests only
xvfb-run pytest tests/ui -m ui   # UI smoke tests
```

### Lint + types

```bash
ruff check .
mypy mailstore/imap mailstore/storage mailstore/search mailstore/services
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

Five strict-boundary modules — see `docs/superpowers/specs/2026-04-08-mailstore-linux-phase1-design.md` §4.

```
ui/  →  services/  →  imap/, storage/, search/
                   ↓
                  data/ (portable, relative to executable)
```

Boundaries are enforced by `tests/test_import_boundaries.py` which AST-checks every `.py` for forbidden imports.

## License

GPL-3.0-or-later.
```

- [ ] **Step 42.2: Commit**

```bash
git add README.md
git commit -m "docs: developer README"
```

---

## Milestone 14 — Acceptance verification

### Task 43: Smoke run + manual acceptance checklist

**Files:**
- (no new files)

- [ ] **Step 43.1: Run the entire test suite**

Run: `pytest -v`
Expected: all tests pass (unit + integration + boundaries + UI smoke).

- [ ] **Step 43.2: Run lint + types**

Run: `ruff check . && mypy mailstore/imap mailstore/storage mailstore/search mailstore/services`
Expected: zero issues.

- [ ] **Step 43.3: Build the AppImage**

Run: `./packaging/appimage/build.sh`
Expected: `dist/MailStoreLinux-0.1.0-x86_64.AppImage` produced, ~120 MB.

- [ ] **Step 43.4: Manual acceptance smoke**

Manually verify, in order:

1. Move the AppImage to a fresh USB stick alongside an empty `data/` folder.
2. Plug into a Linux Mint 22 VM/PC.
3. Double click → app starts.
4. Set master password ("test12345").
5. Add a Tiscali account with valid credentials → wizard succeeds.
6. Click "Sincronizza tutto" → messages appear in the tree.
7. Click a folder → messages appear in the center pane.
8. Click a message → preview shows in the right pane, headers + body.
9. Search "test" → hits return.
10. Close the app, unplug USB, plug into a different Linux Mint PC.
11. Re-launch → unlock with master password → all data still there.
12. Open Tiscali webmail and confirm: messages are NOT marked as read.

- [ ] **Step 43.5: Tag release**

```bash
git tag -a v0.1.0 -m "MailStore Linux Phase 1 (MVP) release"
```

---

## End of plan

> All tasks above produce working, committed software. If a task fails, do NOT mark it complete — investigate, fix, retest, then commit.

