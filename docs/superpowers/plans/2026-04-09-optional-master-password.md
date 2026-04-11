# Optional Master Password — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the master password opt-in — credentials stored as plaintext JSON by default, users can enable encryption from settings.

**Architecture:** `CredentialService` gains dual-mode support (plaintext JSON vs encrypted vault). Constructor changes from accepting a file path to accepting a directory. At startup, `app.py` only shows `UnlockDialog` when an encrypted vault exists. `AdminToolsPage` gets dynamic buttons to enable/disable the master password.

**Tech Stack:** Python 3.12, PyQt6, argon2-cffi, PyNaCl (existing deps — no new deps)

**Spec:** `docs/superpowers/specs/2026-04-09-optional-master-password-design.md`

---

## File Map

| File | Action | Responsibility |
|------|--------|----------------|
| `mailstore/services/credential_service.py` | Modify | Dual-mode: plaintext JSON + encrypted vault |
| `mailstore/app.py` | Modify | Conditional UnlockDialog at startup |
| `mailstore/ui/dialogs/unlock_dialog.py` | Modify | Remove "first time" variant |
| `mailstore/ui/pages/admin_tools_page.py` | Modify | Dynamic security section |
| `mailstore/ui/dialogs/set_master_dialog.py` | Create | "Enable master password" dialog |
| `mailstore/ui/dialogs/remove_master_dialog.py` | Create | "Remove master password" dialog |
| `mailstore/ui/dialogs/change_master_dialog.py` | No change | Already works for encrypted mode |
| `tests/unit/test_credential_service.py` | Rewrite | Tests for both modes + migrations |
| `tests/ui/test_unlock_dialog.py` | Modify | Update for unlock-only dialog |
| `README.md` | Modify | Update description |
| `packaging/distribution/README.txt` | Modify | Remove "imposta master password" step |

---

### Task 1: CredentialService — plaintext mode

**Files:**
- Modify: `mailstore/services/credential_service.py`
- Rewrite: `tests/unit/test_credential_service.py`

- [ ] **Step 1: Write failing tests for plaintext mode**

Replace `tests/unit/test_credential_service.py` with:

```python
"""Tests for CredentialService — plaintext and encrypted modes."""

from __future__ import annotations

import json

import pytest

from mailstore.services.credential_service import (
    CredentialService,
    InvalidMasterPassword,
)


# ── Plaintext mode ──────────────────────────────────────────────


def test_plaintext_new_service_is_unlocked(tmp_path):
    """A fresh service with no files is in plaintext mode and unlocked."""
    svc = CredentialService(tmp_path)
    assert not svc.is_encrypted
    assert svc.is_unlocked()


def test_plaintext_exists_false_when_no_files(tmp_path):
    svc = CredentialService(tmp_path)
    assert not svc.exists()


def test_plaintext_set_get_password(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_password(1, "user@tiscali.it", "secret123")
    assert svc.get_password(1) == "secret123"
    assert svc.exists()


def test_plaintext_persists_across_instances(tmp_path):
    svc1 = CredentialService(tmp_path)
    svc1.set_password(1, "u", "p1")
    svc2 = CredentialService(tmp_path)
    svc2.load()
    assert svc2.get_password(1) == "p1"


def test_plaintext_remove_password(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_password(1, "u", "p")
    svc.remove_password(1)
    with pytest.raises(KeyError):
        svc.get_password(1)


def test_plaintext_json_format(tmp_path):
    """The plaintext file is valid JSON with the expected schema."""
    svc = CredentialService(tmp_path)
    svc.set_password(1, "u@x.it", "pw")
    data = json.loads((tmp_path / "credentials.json").read_text())
    assert data["version"] == 1
    assert len(data["credentials"]) == 1
    assert data["credentials"][0]["account_id"] == 1


# ── Encrypted mode (existing behaviour) ────────────────────────


def test_encrypted_set_master_creates_enc(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("hunter2hunter2")
    assert svc.is_encrypted
    assert svc.exists()
    assert svc.is_unlocked()
    assert (tmp_path / "credentials.enc").is_file()


def test_encrypted_unlock_correct(tmp_path):
    svc1 = CredentialService(tmp_path)
    svc1.set_master_password("hunter2hunter2")
    svc1.lock()
    svc2 = CredentialService(tmp_path)
    assert svc2.unlock("hunter2hunter2") is True
    assert svc2.is_unlocked()


def test_encrypted_unlock_wrong(tmp_path):
    svc1 = CredentialService(tmp_path)
    svc1.set_master_password("hunter2hunter2")
    svc1.lock()
    svc2 = CredentialService(tmp_path)
    assert svc2.unlock("wrong-password") is False


def test_encrypted_get_password_when_locked_raises(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("pw12345678")
    svc.lock()
    svc2 = CredentialService(tmp_path)
    with pytest.raises(InvalidMasterPassword):
        svc2.get_password(1)


def test_encrypted_set_get_roundtrip(tmp_path):
    svc1 = CredentialService(tmp_path)
    svc1.set_master_password("masterpw_xyz")
    svc1.set_password(1, "me@tiscali.it", "secret123")
    svc1.lock()
    svc2 = CredentialService(tmp_path)
    assert svc2.unlock("masterpw_xyz")
    assert svc2.get_password(1) == "secret123"


def test_encrypted_change_master_password(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("oldoldold")
    svc.set_password(1, "u", "secret-1")
    svc.change_master_password("oldoldold", "newnewnew")
    svc.lock()
    svc2 = CredentialService(tmp_path)
    assert svc2.unlock("newnewnew")
    assert svc2.get_password(1) == "secret-1"
    svc2.lock()
    svc3 = CredentialService(tmp_path)
    assert svc3.unlock("oldoldold") is False


def test_encrypted_change_master_wrong_old_raises(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("realreal")
    with pytest.raises(InvalidMasterPassword):
        svc.change_master_password("wrong123", "new12345")


def test_encrypted_remove_password(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("pw12345678")
    svc.set_password(1, "u", "p")
    svc.remove_password(1)
    with pytest.raises(KeyError):
        svc.get_password(1)


# ── Migration: plaintext → encrypted ───────────────────────────


def test_migrate_plaintext_to_encrypted(tmp_path):
    """set_master_password migrates existing plaintext creds to encrypted."""
    svc = CredentialService(tmp_path)
    svc.set_password(1, "u@x.it", "pw1")
    svc.set_master_password("newmaster1")
    assert svc.is_encrypted
    assert not (tmp_path / "credentials.json").exists()
    assert (tmp_path / "credentials.enc").is_file()
    assert svc.get_password(1) == "pw1"


# ── Migration: encrypted → plaintext ───────────────────────────


def test_migrate_encrypted_to_plaintext(tmp_path):
    """remove_master_password decrypts vault back to plaintext JSON."""
    svc = CredentialService(tmp_path)
    svc.set_master_password("master123")
    svc.set_password(1, "u@x.it", "pw1")
    svc.remove_master_password("master123")
    assert not svc.is_encrypted
    assert not (tmp_path / "credentials.enc").exists()
    assert (tmp_path / "credentials.json").is_file()
    assert svc.get_password(1) == "pw1"


def test_remove_master_password_wrong_raises(tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("realreal")
    with pytest.raises(InvalidMasterPassword):
        svc.remove_master_password("wrong123")


# ── Priority: encrypted wins if both files exist ────────────────


def test_encrypted_takes_priority(tmp_path):
    """If both files exist, encrypted mode takes priority."""
    svc = CredentialService(tmp_path)
    svc.set_password(1, "u", "plain_pw")
    # Now also create an encrypted vault
    svc2 = CredentialService(tmp_path)
    svc2.set_master_password("enc12345")
    svc2.set_password(2, "u2", "enc_pw")
    # Plaintext file may still be around
    (tmp_path / "credentials.json").write_text('{"version":1,"credentials":[]}')
    svc3 = CredentialService(tmp_path)
    assert svc3.is_encrypted
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/unit/test_credential_service.py -v`
Expected: most tests FAIL because `CredentialService` still takes a file path, not a directory, and lacks `is_encrypted`, `load()`, `remove_master_password()`.

- [ ] **Step 3: Implement dual-mode CredentialService**

Replace `mailstore/services/credential_service.py` with:

```python
"""Encrypted credential vault with optional master password.

Dual mode:
  - Plaintext: credentials.json (no encryption, always unlocked)
  - Encrypted: credentials.enc (Argon2id + XChaCha20-Poly1305)

File format for credentials.enc (binary):
  offset  size  field
  0       8     magic "MSLCRED1"
  8       16    salt for Argon2id
  24      4     argon_m_kib (uint32 LE)
  28      4     argon_t (uint32 LE)
  32      4     argon_p (uint32 LE)
  36      24    nonce for XChaCha20-Poly1305
  60      ...   ciphertext (JSON encoded credentials, AEAD tag appended)

Plaintext JSON (credentials.json):
  {
    "version": 1,
    "credentials": [
      {"account_id": <int>, "username": <str>, "password": <str>},
      ...
    ]
  }
"""

from __future__ import annotations

import contextlib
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


class InvalidMasterPassword(Exception):  # noqa: N818
    pass


class CredentialService:
    def __init__(self, data_dir: Path) -> None:
        self._data_dir = Path(data_dir)
        self._enc_path = self._data_dir / "credentials.enc"
        self._json_path = self._data_dir / "credentials.json"
        self._key: bytes | None = None
        self._creds: dict[int, dict[str, str]] = {}
        self._encrypted = self._enc_path.is_file()
        # Auto-load plaintext credentials if available
        if not self._encrypted and self._json_path.is_file():
            self._load_json()

    # ----- state -----

    @property
    def is_encrypted(self) -> bool:
        return self._encrypted

    def exists(self) -> bool:
        return self._enc_path.is_file() or self._json_path.is_file()

    def is_unlocked(self) -> bool:
        if self._encrypted:
            return self._key is not None
        return True

    def lock(self) -> None:
        self._key = None
        self._creds.clear()

    def load(self) -> None:
        """Load plaintext credentials from disk. No-op if encrypted or no file."""
        if not self._encrypted and self._json_path.is_file():
            self._load_json()

    # ----- public ops: credentials -----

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

    # ----- public ops: master password -----

    def unlock(self, password: str) -> bool:
        if not self._enc_path.is_file():
            return False
        try:
            with open(self._enc_path, "rb") as fp:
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
            int(c["account_id"]): {
                "username": c["username"],
                "password": c["password"],
            }
            for c in payload.get("credentials", [])
        }
        self._encrypted = True
        return True

    def set_master_password(self, password: str) -> None:
        """Enable encryption. Migrates existing plaintext creds to encrypted vault."""
        if self._enc_path.is_file():
            raise RuntimeError("encrypted vault already exists; use change_master_password")
        salt = secrets.token_bytes(16)
        key = self._derive(password, salt)
        self._key = key
        self._encrypted = True
        self._save_enc(salt=salt)
        # Remove plaintext file if it exists
        with contextlib.suppress(FileNotFoundError):
            self._json_path.unlink()

    def remove_master_password(self, password: str) -> None:
        """Disable encryption. Decrypts vault to plaintext JSON."""
        if not self._encrypted:
            return
        if not self.is_unlocked():
            if not self.unlock(password):
                raise InvalidMasterPassword("password is wrong")
        else:
            # Verify password is correct by trying to unlock a fresh instance
            test = CredentialService.__new__(CredentialService)
            test._data_dir = self._data_dir
            test._enc_path = self._enc_path
            test._json_path = self._json_path
            test._key = None
            test._creds = {}
            test._encrypted = True
            if not test.unlock(password):
                raise InvalidMasterPassword("password is wrong")
        self._key = None
        self._encrypted = False
        self._save_json()
        with contextlib.suppress(FileNotFoundError):
            self._enc_path.unlink()

    def change_master_password(self, old: str, new: str) -> None:
        if not self.unlock(old):
            raise InvalidMasterPassword("old password is wrong")
        salt = secrets.token_bytes(16)
        self._key = self._derive(new, salt)
        self._save_enc(salt=salt)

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

    def _payload_dict(self) -> dict:
        return {
            "version": 1,
            "credentials": [
                {"account_id": aid, **info}
                for aid, info in sorted(self._creds.items())
            ],
        }

    def _save(self) -> None:
        if self._encrypted:
            self._save_enc()
        else:
            self._save_json()

    def _save_json(self) -> None:
        tmp = self._json_path.with_suffix(".json.tmp")
        with open(tmp, "w") as fp:
            json.dump(self._payload_dict(), fp, indent=2)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, self._json_path)
        with contextlib.suppress(FileNotFoundError):
            tmp.unlink()

    def _save_enc(self, *, salt: bytes | None = None) -> None:
        assert self._key is not None
        if salt is None:
            with open(self._enc_path, "rb") as fp:
                header = fp.read(HEADER_LEN)
            salt = header[8:24]
        nonce = secrets.token_bytes(24)
        payload = json.dumps(self._payload_dict()).encode("utf-8")
        ciphertext = crypto_aead_xchacha20poly1305_ietf_encrypt(
            payload, None, nonce, self._key
        )
        header = (
            MAGIC
            + salt
            + struct.pack("<III", ARGON_M_KIB, ARGON_T, ARGON_P)
            + nonce
        )
        tmp = self._enc_path.with_suffix(".enc.tmp")
        with open(tmp, "wb") as fp:
            fp.write(header)
            fp.write(ciphertext)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, self._enc_path)
        with contextlib.suppress(FileNotFoundError):
            tmp.unlink()

    def _load_json(self) -> None:
        try:
            data = json.loads(self._json_path.read_text())
            self._creds = {
                int(c["account_id"]): {
                    "username": c["username"],
                    "password": c["password"],
                }
                for c in data.get("credentials", [])
            }
        except Exception:
            self._creds = {}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_credential_service.py -v`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore/services/credential_service.py tests/unit/test_credential_service.py
git commit -m "feat(credentials): dual-mode CredentialService with optional master password

Plaintext JSON by default, encrypted vault when master password enabled.
Supports migration in both directions."
```

---

### Task 2: Update app.py startup flow

**Files:**
- Modify: `mailstore/app.py`

- [ ] **Step 1: Update app.py to conditionally show UnlockDialog**

In `mailstore/app.py`, replace lines 33–38:

```python
    from mailstore.ui.dialogs.unlock_dialog import UnlockDialog
    from mailstore.ui.main_window import MainWindow

    unlock = UnlockDialog(credential_service)
    if not unlock.exec():
        return 0
```

with:

```python
    from mailstore.ui.main_window import MainWindow

    if credential_service.is_encrypted:
        from mailstore.ui.dialogs.unlock_dialog import UnlockDialog

        unlock = UnlockDialog(credential_service)
        if not unlock.exec():
            return 0
    else:
        credential_service.load()
```

- [ ] **Step 2: Update CredentialService constructor call**

In `mailstore/app.py`, change line 31:

```python
    credential_service = CredentialService(data_dir / "credentials.enc")
```

to:

```python
    credential_service = CredentialService(data_dir)
```

- [ ] **Step 3: Run the existing app test to verify no regression**

Run: `python -m pytest tests/ui/test_main_window.py tests/integration/test_main_window_shell.py -v`
Expected: may fail because tests still pass file path to `CredentialService`. Fix in Task 3.

- [ ] **Step 4: Commit**

```bash
git add mailstore/app.py
git commit -m "feat(app): skip UnlockDialog when no master password is set"
```

---

### Task 3: Update all callers to pass directory

**Files:**
- Modify: `tests/ui/test_main_window.py`
- Modify: `tests/integration/test_main_window_shell.py`
- Modify: `tests/ui/test_unlock_dialog.py`

- [ ] **Step 1: Fix test_main_window.py**

Change all `CredentialService(data_dir / "vault.bin")` to `CredentialService(data_dir)` in `tests/ui/test_main_window.py`. Each test still calls `creds.set_master_password(...)` which creates the encrypted vault.

- [ ] **Step 2: Fix test_main_window_shell.py**

Same change: `CredentialService(data_dir / "vault.bin")` → `CredentialService(data_dir)` in `tests/integration/test_main_window_shell.py` (lines 19, 44).

- [ ] **Step 3: Fix test_unlock_dialog.py**

Change `CredentialService(tmp_path / "credentials.enc")` → `CredentialService(tmp_path)` in `tests/ui/test_unlock_dialog.py` (lines 33, 45, 48).

- [ ] **Step 4: Run all tests**

Run: `python -m pytest tests/ -v --timeout=30`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add tests/ui/test_main_window.py tests/integration/test_main_window_shell.py tests/ui/test_unlock_dialog.py
git commit -m "fix(tests): update CredentialService calls to pass directory"
```

---

### Task 4: Simplify UnlockDialog (remove first-time variant)

**Files:**
- Modify: `mailstore/ui/dialogs/unlock_dialog.py`
- Modify: `tests/ui/test_unlock_dialog.py`

- [ ] **Step 1: Update test — remove first-time test, keep unlock test**

In `tests/ui/test_unlock_dialog.py`, remove `test_unlock_dialog_first_time_set` entirely. The remaining test `test_unlock_dialog_wrong_password_no_accept` stays, but needs the setup updated: use `set_master_password` on a fresh `CredentialService(tmp_path)`.

Updated `tests/ui/test_unlock_dialog.py`:

```python
"""UI smoke tests for UnlockDialog."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import QMessageBox

from mailstore.services.credential_service import CredentialService
from mailstore.ui.dialogs import unlock_dialog as _ud
from mailstore.ui.dialogs.unlock_dialog import UnlockDialog


@pytest.fixture(autouse=True)
def _silence_messageboxes(monkeypatch):
    monkeypatch.setattr(
        _ud.QMessageBox,
        "warning",
        lambda *a, **k: QMessageBox.StandardButton.Ok,
    )
    monkeypatch.setattr(
        _ud.QMessageBox,
        "critical",
        lambda *a, **k: QMessageBox.StandardButton.Ok,
    )


@pytest.mark.ui
def test_unlock_dialog_wrong_password_no_accept(qtbot, tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("realpassword")
    svc.lock()
    fresh = CredentialService(tmp_path)
    dlg = UnlockDialog(fresh)
    qtbot.addWidget(dlg)
    dlg.pw1.setText("wrongpassword")
    dlg._on_submit()
    assert not fresh.is_unlocked()
```

- [ ] **Step 2: Simplify UnlockDialog — unlock only**

Replace `mailstore/ui/dialogs/unlock_dialog.py`:

```python
"""Master password unlock dialog."""

from __future__ import annotations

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

    def __init__(self, creds: CredentialService) -> None:
        super().__init__()
        self.creds = creds
        self._attempts = 0
        self.setWindowTitle(self.tr("MailStore Linux - Sblocca"))
        self.setModal(True)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        title = QLabel(self.tr("Inserisci la master password"))
        title.setStyleSheet("font-size: 14pt; font-weight: bold;")
        root.addWidget(title)

        info = QLabel(
            self.tr("Inserisci la master password per accedere all'archivio.")
        )
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        self.pw1 = QLineEdit()
        self.pw1.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(self.tr("Master password:"), self.pw1)
        root.addLayout(form)

        ok_btn = QPushButton(self.tr("Sblocca"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)
        root.addWidget(ok_btn)

    def _on_submit(self) -> None:
        pw = self.pw1.text()
        if self.creds.unlock(pw):
            self.accept()
            return
        self._attempts += 1
        if self._attempts >= self.MAX_ATTEMPTS:
            QMessageBox.critical(
                self,
                self.tr("Troppi tentativi"),
                self.tr("Master password sbagliata 3 volte. L'app verra' chiusa."),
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

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/ui/test_unlock_dialog.py -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add mailstore/ui/dialogs/unlock_dialog.py tests/ui/test_unlock_dialog.py
git commit -m "refactor(ui): simplify UnlockDialog to unlock-only mode"
```

---

### Task 5: SetMasterDialog — enable master password from settings

**Files:**
- Create: `mailstore/ui/dialogs/set_master_dialog.py`

- [ ] **Step 1: Create SetMasterDialog**

```python
"""Dialog to enable master password (migrate plaintext → encrypted)."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mailstore.services.credential_service import CredentialService


class SetMasterDialog(QDialog):
    MIN_LEN = 8

    def __init__(self, creds: CredentialService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.creds = creds
        self.setWindowTitle(self.tr("Attiva master password"))

        root = QVBoxLayout(self)

        info = QLabel(
            self.tr(
                "Imposta una master password per cifrare le credenziali "
                "dei tuoi account email.\n"
                "Non viene salvata su disco. Se la dimentichi, dovrai "
                "re-inserire le password degli account."
            )
        )
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        self.pw1 = QLineEdit()
        self.pw1.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw2 = QLineEdit()
        self.pw2.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(self.tr("Nuova password:"), self.pw1)
        form.addRow(self.tr("Conferma password:"), self.pw2)
        root.addLayout(form)

        ok_btn = QPushButton(self.tr("Attiva"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)
        root.addWidget(ok_btn)

    def _on_submit(self) -> None:
        pw = self.pw1.text()
        if len(pw) < self.MIN_LEN:
            QMessageBox.warning(
                self,
                self.tr("Password troppo corta"),
                self.tr(
                    "La master password deve avere almeno %1 caratteri."
                ).replace("%1", str(self.MIN_LEN)),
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
        QMessageBox.information(
            self,
            self.tr("Fatto"),
            self.tr(
                "Master password attivata. Al prossimo avvio dovrai inserirla."
            ),
        )
        self.accept()
```

- [ ] **Step 2: Commit**

```bash
git add mailstore/ui/dialogs/set_master_dialog.py
git commit -m "feat(ui): add SetMasterDialog for enabling master password"
```

---

### Task 6: RemoveMasterDialog — disable master password from settings

**Files:**
- Create: `mailstore/ui/dialogs/remove_master_dialog.py`

- [ ] **Step 1: Create RemoveMasterDialog**

```python
"""Dialog to remove master password (migrate encrypted → plaintext)."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mailstore.services.credential_service import (
    CredentialService,
    InvalidMasterPassword,
)


class RemoveMasterDialog(QDialog):
    def __init__(self, creds: CredentialService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.creds = creds
        self.setWindowTitle(self.tr("Rimuovi master password"))

        root = QVBoxLayout(self)

        info = QLabel(
            self.tr(
                "Le credenziali verranno salvate in chiaro.\n"
                "Chiunque abbia accesso al filesystem potrà leggerle."
            )
        )
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(self.tr("Password attuale:"), self.pw)
        root.addLayout(form)

        ok_btn = QPushButton(self.tr("Rimuovi"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)
        root.addWidget(ok_btn)

    def _on_submit(self) -> None:
        try:
            self.creds.remove_master_password(self.pw.text())
        except InvalidMasterPassword:
            QMessageBox.critical(
                self,
                self.tr("Password errata"),
                self.tr("La password inserita non e' corretta."),
            )
            return
        QMessageBox.information(
            self,
            self.tr("Fatto"),
            self.tr("Master password rimossa. Le credenziali sono ora in chiaro."),
        )
        self.accept()
```

- [ ] **Step 2: Commit**

```bash
git add mailstore/ui/dialogs/remove_master_dialog.py
git commit -m "feat(ui): add RemoveMasterDialog for disabling master password"
```

---

### Task 7: AdminToolsPage — dynamic security section

**Files:**
- Modify: `mailstore/ui/pages/admin_tools_page.py`

- [ ] **Step 1: Update the security section to be dynamic**

Replace lines 74–81 in `mailstore/ui/pages/admin_tools_page.py` (the `# --- Sicurezza ---` section) with:

```python
        # --- Sicurezza ---
        sec_group = QGroupBox("Sicurezza")
        self._sec_layout = QHBoxLayout(sec_group)
        self._sec_layout.addStretch()
        root.addWidget(sec_group)
        self._rebuild_security_buttons()
```

Add new method `_rebuild_security_buttons`:

```python
    def _rebuild_security_buttons(self) -> None:
        """Rebuild security buttons based on current encryption state."""
        # Clear existing buttons (keep the stretch)
        while self._sec_layout.count() > 1:
            item = self._sec_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if self._credential_service is None:
            return

        if self._credential_service.is_encrypted:
            change_btn = QPushButton("Cambia master password")
            change_btn.clicked.connect(self._on_change_master)
            self._sec_layout.insertWidget(0, change_btn)

            remove_btn = QPushButton("Rimuovi master password")
            remove_btn.clicked.connect(self._on_remove_master)
            self._sec_layout.insertWidget(1, remove_btn)
        else:
            enable_btn = QPushButton("Attiva master password")
            enable_btn.clicked.connect(self._on_enable_master)
            self._sec_layout.insertWidget(0, enable_btn)
```

Add new slot methods:

```python
    def _on_enable_master(self) -> None:
        if self._credential_service is None:
            return
        from mailstore.ui.dialogs.set_master_dialog import SetMasterDialog

        if SetMasterDialog(self._credential_service, self).exec():
            self._rebuild_security_buttons()

    def _on_remove_master(self) -> None:
        if self._credential_service is None:
            return
        from mailstore.ui.dialogs.remove_master_dialog import RemoveMasterDialog

        if RemoveMasterDialog(self._credential_service, self).exec():
            self._rebuild_security_buttons()
```

- [ ] **Step 2: Run tests**

Run: `python -m pytest tests/ -v --timeout=30`
Expected: all PASS

- [ ] **Step 3: Commit**

```bash
git add mailstore/ui/pages/admin_tools_page.py
git commit -m "feat(ui): dynamic security section in AdminToolsPage

Shows 'Attiva master password' in plaintext mode, or
'Cambia/Rimuovi master password' in encrypted mode."
```

---

### Task 8: Update documentation

**Files:**
- Modify: `README.md`
- Modify: `packaging/distribution/README.txt`

- [ ] **Step 1: Update README.md**

Change line 12:

```
- Encrypts account credentials with Argon2id + XChaCha20-Poly1305 behind a master password
```

to:

```
- Optional master password: credentials stored in plaintext by default, can be encrypted with Argon2id + XChaCha20-Poly1305
```

- [ ] **Step 2: Update packaging/distribution/README.txt**

Change lines 6–8:

```
1. Doppio click su MailStoreLinux.AppImage per avviare l'app.
2. Al primo avvio: imposta una "master password". Servira' per proteggere
   le credenziali dei tuoi account email.
3. Aggiungi un account email tramite il pulsante "+ Account".
```

to:

```
1. Doppio click su MailStoreLinux.AppImage per avviare l'app.
2. Aggiungi un account email tramite il pulsante "+ Account".
```

- [ ] **Step 3: Commit**

```bash
git add README.md packaging/distribution/README.txt
git commit -m "docs: update for optional master password"
```

---

### Task 9: Final verification

- [ ] **Step 1: Run full test suite**

Run: `python -m pytest tests/ -v --timeout=60`
Expected: all PASS

- [ ] **Step 2: Run linter**

Run: `python -m ruff check mailstore/ tests/`
Expected: no errors

- [ ] **Step 3: Commit any lint fixes if needed**
