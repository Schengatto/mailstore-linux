# Edit/Remove Email Configuration — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow users to edit and remove email account configurations after creation, using the existing wizard in edit mode.

**Architecture:** Extend `Database` with `update_account()`, add edit mode to `BrandedAccountWizard` via optional `account` parameter, wire edit button + double-click in `ArchiveEmailPage`, fix the `delete_password` bug.

**Tech Stack:** Python, PyQt6, SQLite, pytest

---

### Task 1: Database `update_account()` method

**Files:**
- Modify: `mailstore/storage/database.py:79-116`
- Test: `tests/integration/test_database.py`

- [ ] **Step 1: Write the failing test**

In `tests/integration/test_database.py`, add at the end:

```python
def test_update_account(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account(
        provider_id="tiscali",
        display_name="Old Name",
        kind="imap",
        host="imap.tiscali.it",
        port=993,
        use_ssl=True,
        username="old@tiscali.it",
    )
    db.update_account(
        account_id=aid,
        display_name="New Name",
        host="imap.new.it",
        port=143,
        use_ssl=False,
        username="new@tiscali.it",
    )
    row = db.get_account(aid)
    assert row["display_name"] == "New Name"
    assert row["host"] == "imap.new.it"
    assert row["port"] == 143
    assert row["use_ssl"] == 0
    assert row["username"] == "new@tiscali.it"
    # immutable fields unchanged
    assert row["provider_id"] == "tiscali"
    assert row["kind"] == "imap"
    db.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/integration/test_database.py::test_update_account -v`
Expected: FAIL with `AttributeError: 'Database' object has no attribute 'update_account'`

- [ ] **Step 3: Write minimal implementation**

In `mailstore/storage/database.py`, add after `delete_account` (line 116):

```python
def update_account(
    self,
    account_id: int,
    display_name: str,
    host: str,
    port: int,
    use_ssl: bool,
    username: str,
) -> None:
    self.conn.execute(
        """
        UPDATE accounts
        SET display_name = ?, host = ?, port = ?, use_ssl = ?, username = ?
        WHERE id = ?
        """,
        (display_name, host, port, int(use_ssl), username, account_id),
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/integration/test_database.py::test_update_account -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore/storage/database.py tests/integration/test_database.py
git commit -m "feat(db): add update_account method"
```

---

### Task 2: BrandedAccountWizard edit mode

**Files:**
- Modify: `mailstore/ui/dialogs/branded_account_wizard.py`
- Test: `tests/unit/ui/test_branded_wizard.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/unit/ui/test_branded_wizard.py`:

```python
@pytest.mark.ui
def test_branded_wizard_edit_mode_preloads_fields(qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    archive = MagicMock()
    creds = MagicMock()
    account = {
        "id": 42,
        "display_name": "Posta vecchia",
        "host": "imap.tiscali.it",
        "port": 993,
        "use_ssl": 1,
        "username": "me@tiscali.it",
        "provider_id": "tiscali",
    }
    w = BrandedAccountWizard(
        get_provider("tiscali"), archive, creds,
        account=account, password="secret123",
    )
    qtbot.addWidget(w)

    assert w.display_name_edit.text() == "Posta vecchia"
    assert w.username_edit.text() == "me@tiscali.it"
    assert w.password_edit.text() == "secret123"
    assert w.windowTitle().startswith("Modifica account")


@pytest.mark.ui
def test_branded_wizard_edit_mode_calls_update(monkeypatch, qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs import branded_account_wizard as mod
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    class _FakeImap:
        @classmethod
        def connect(cls, *_a, **_kw):
            return cls()
        def login(self, _u, _p):
            return None
        def list_folders(self):
            return [MagicMock(path="INBOX")]
        def logout(self):
            pass

    monkeypatch.setattr(mod, "ImapClient", _FakeImap)

    archive = MagicMock()
    creds = MagicMock()
    account = {
        "id": 42,
        "display_name": "Old",
        "host": "imap.tiscali.it",
        "port": 993,
        "use_ssl": 1,
        "username": "me@tiscali.it",
        "provider_id": "tiscali",
    }
    w = BrandedAccountWizard(
        get_provider("tiscali"), archive, creds,
        account=account, password="secret",
    )
    qtbot.addWidget(w)

    w.display_name_edit.setText("New Name")
    w.password_edit.setText("newsecret")
    w._on_save()

    archive.db.update_account.assert_called_once_with(
        account_id=42,
        display_name="New Name",
        host="imap.tiscali.it",
        port=993,
        use_ssl=True,
        username="me@tiscali.it",
    )
    creds.set_password.assert_called_once_with(42, "me@tiscali.it", "newsecret")
    archive.db.insert_account.assert_not_called()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/unit/ui/test_branded_wizard.py::test_branded_wizard_edit_mode_preloads_fields tests/unit/ui/test_branded_wizard.py::test_branded_wizard_edit_mode_calls_update -v`
Expected: FAIL with `TypeError` (unexpected keyword argument `account`)

- [ ] **Step 3: Write minimal implementation**

Modify `mailstore/ui/dialogs/branded_account_wizard.py`:

**3a. Update constructor signature** (line 39-49):

```python
class BrandedAccountWizard(QDialog):
    """Single-dialog account creation/edit with branded header."""

    def __init__(
        self,
        provider: Provider,
        archive: Archive,
        credential_service: CredentialService,
        parent: QWidget | None = None,
        *,
        account: dict | None = None,
        password: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._provider = provider
        self._archive = archive
        self._credential_service = credential_service
        self._account = account
```

**3b. Update window title** (replace line 51):

```python
if account is not None:
    self.setWindowTitle(f"Modifica account - {provider.display_name}")
else:
    self.setWindowTitle(f"Aggiungi account - {provider.display_name}")
```

**3c. Pre-fill fields** — add after `self._body.setCurrentIndex(0)` (line 152), before the closing of `__init__`:

```python
# Pre-fill fields in edit mode
if account is not None:
    self.display_name_edit.setText(account["display_name"])
    self.host_edit.setText(account["host"])
    self.host_edit.setReadOnly(False)
    self.port_edit.setText(str(account["port"]))
    self.username_edit.setText(account["username"])
if password is not None:
    self.password_edit.setText(password)
```

**3d. Update `_on_save` method** — replace the persist block (lines 204-220):

```python
# --- persist ---
try:
    if self._account is not None:
        self._archive.db.update_account(
            account_id=self._account["id"],
            display_name=display_name,
            host=host,
            port=port,
            use_ssl=self._provider.use_ssl,
            username=username,
        )
        account_id = self._account["id"]
    else:
        account_id = self._archive.db.insert_account(
            provider_id=self._provider.id,
            display_name=display_name,
            kind="imap",
            host=host,
            port=port,
            use_ssl=self._provider.use_ssl,
            username=username,
        )
    self._credential_service.set_password(account_id, username, password)
except Exception as exc:
    self._show_error(f"Errore nel salvataggio: {exc}")
    return

self.accept()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/ui/test_branded_wizard.py -v`
Expected: ALL PASS (including existing tests)

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/dialogs/branded_account_wizard.py tests/unit/ui/test_branded_wizard.py
git commit -m "feat(ui): add edit mode to BrandedAccountWizard"
```

---

### Task 3: ArchiveEmailPage — edit button, double-click, and bugfix

**Files:**
- Modify: `mailstore/ui/pages/archive_email_page.py`

- [ ] **Step 1: Fix the `delete_password` bug**

In `mailstore/ui/pages/archive_email_page.py`, line 170, change:

```python
# Old:
self._credential_service.delete_password(account_id)
# New:
self._credential_service.remove_password(account_id)
```

- [ ] **Step 2: Add edit button to each row**

In `refresh_profiles_table()`, inside the loop (after the sync_btn block, before remove_btn), add an edit button:

```python
edit_btn = QPushButton("Modifica")
if style is not None:
    edit_btn.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))
edit_btn.clicked.connect(lambda _checked, aid=account_id: self._on_edit(aid))
cell_layout.addWidget(edit_btn)
```

- [ ] **Step 3: Enable double-click on rows**

After `self.profiles_table.setEditTriggers(...)` (line 90), add:

```python
self.profiles_table.cellDoubleClicked.connect(self._on_row_double_clicked)
```

- [ ] **Step 4: Add `_on_row_double_clicked` slot**

Add to the Slots section of `ArchiveEmailPage`:

```python
def _on_row_double_clicked(self, row: int, _column: int) -> None:
    accounts = self._archive.db.list_accounts()
    if row < len(accounts):
        self._on_edit(accounts[row]["id"])
```

- [ ] **Step 5: Add `_on_edit` slot**

Add to the Slots section of `ArchiveEmailPage`:

```python
def _on_edit(self, account_id: int) -> None:
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    if self._credential_service is None:
        return
    account = self._archive.db.get_account(account_id)
    if account is None:
        return
    try:
        password = self._credential_service.get_password(account_id)
    except (KeyError, Exception):
        password = None
    try:
        provider = get_provider(account["provider_id"])
    except KeyError:
        return
    wizard = BrandedAccountWizard(
        provider=provider,
        archive=self._archive,
        credential_service=self._credential_service,
        parent=self,
        account=dict(account),
        password=password or "",
    )
    if wizard.exec() == BrandedAccountWizard.DialogCode.Accepted:
        self.refresh_profiles_table()
        self.accounts_changed.emit()
```

- [ ] **Step 6: Run all tests**

Run: `python -m pytest -v`
Expected: ALL PASS

- [ ] **Step 7: Commit**

```bash
git add mailstore/ui/pages/archive_email_page.py
git commit -m "feat(ui): add edit button and double-click to ArchiveEmailPage, fix remove bug"
```

---

### Task 4: Final verification

- [ ] **Step 1: Run the full test suite**

Run: `python -m pytest -v`
Expected: ALL PASS

- [ ] **Step 2: Manual smoke test (optional)**

Launch the app and verify:
1. Edit button appears in each profile row
2. Clicking it opens the wizard pre-filled with current data
3. Double-clicking a row also opens the wizard
4. Saving with modified values updates the account
5. Remove still works correctly
