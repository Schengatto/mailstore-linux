# MailStore Home UI Alignment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refactor the Qt UI into a navigator-plus-stacked-pages shell matching MailStore Home v10, preserving all currently working functionality (archive, IMAP sync, search, master password, account add/remove).

**Architecture:** Replace the monolithic `MainWindow` three-pane splitter with a two-pane shell: a `NavigatorWidget` (search box + unified `QTreeView`) on the left and a `QStackedWidget` of focused page widgets on the right. Pages are standalone `QWidget`s that receive services via explicit constructor injection. Navigation flows through a single `navigation_requested(page_id: str, context: dict)` signal the shell dispatches to `stack.setCurrentWidget` + per-page context calls. The legacy three-pane view becomes one page (`ArchiveBrowserPage`).

**Tech Stack:** PyQt6, pytest-qt, SQLite (read-only DB calls from UI), existing `mailstore.services.*` layer.

**Spec:** [docs/superpowers/specs/2026-04-09-mailstore-home-ui-alignment-design.md](../specs/2026-04-09-mailstore-home-ui-alignment-design.md)

---

## File structure

### New files
- `mailstore/ui/navigator/__init__.py`
- `mailstore/ui/navigator/navigator_model.py` — `NavigatorModel` + `build_account_subtree` helper + role constants
- `mailstore/ui/navigator/navigator_widget.py` — `NavigatorWidget` composing search box, tabs, tree, signal
- `mailstore/ui/pages/__init__.py`
- `mailstore/ui/pages/start_page.py`
- `mailstore/ui/pages/archive_browser_page.py`
- `mailstore/ui/pages/search_page.py`
- `mailstore/ui/pages/archive_email_page.py`
- `mailstore/ui/pages/admin_tools_page.py`
- `mailstore/ui/pages/about_page.py`
- `mailstore/ui/widgets/provider_card.py`
- `mailstore/ui/dialogs/branded_account_wizard.py`
- `mailstore/ui/assets/providers/.gitkeep`
- `tests/unit/ui/__init__.py`
- `tests/unit/ui/test_navigator_model.py`
- `tests/unit/ui/test_branded_wizard.py`
- `tests/unit/ui/test_pages_smoke.py`
- `tests/integration/test_main_window_shell.py`

### Renamed files
- `mailstore/ui/widgets/archive_tree.py` → `mailstore/ui/widgets/folder_tree.py` (class `ArchiveTreeView` → `FolderTreeView`)

### Rewritten files
- `mailstore/ui/main_window.py` — shell only; no embedded 3-pane logic

### Removed files
- `mailstore/ui/dialogs/account_wizard.py`
- `mailstore/ui/dialogs/about_dialog.py`

### Modified files
- `mailstore/imap/providers.py` — add optional `brand_color: str | None = None`
- `tests/ui/test_main_window.py` — update to new shell structure

---

## Task 1: Add `brand_color` field to `Provider`

**Files:**
- Modify: `mailstore/imap/providers.py`
- Test: `tests/unit/test_providers.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_providers.py`:

```python
def test_provider_brand_color_optional_defaults_none():
    from mailstore.imap.providers import Provider

    p = Provider(
        id="x",
        display_name="X",
        imap_host="h",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/x.md",
    )
    assert p.brand_color is None


def test_provider_brand_color_can_be_set():
    from mailstore.imap.providers import Provider

    p = Provider(
        id="y",
        display_name="Y",
        imap_host="h",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/y.md",
        brand_color="#DB4437",
    )
    assert p.brand_color == "#DB4437"
```

- [ ] **Step 2: Run test, verify failure**

Run: `pytest tests/unit/test_providers.py -v`
Expected: FAIL — unexpected keyword argument `brand_color`.

- [ ] **Step 3: Add field to `Provider`**

In `mailstore/imap/providers.py`, add after `requires_app_password`:

```python
    requires_app_password: bool = False
    brand_color: str | None = None
```

- [ ] **Step 4: Run test, verify pass**

Run: `pytest tests/unit/test_providers.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/imap/providers.py tests/unit/test_providers.py
git commit -m "feat(providers): add optional brand_color field"
```

---

## Task 2: Rename `ArchiveTreeView` → `FolderTreeView`

**Files:**
- Create: `mailstore/ui/widgets/folder_tree.py`
- Delete: `mailstore/ui/widgets/archive_tree.py`
- Modify: `mailstore/ui/main_window.py` (import site only, temporary)

- [ ] **Step 1: Copy file with rename**

Create `mailstore/ui/widgets/folder_tree.py` with the identical content of `archive_tree.py` but with the class renamed:

```python
"""Inner folder tree for the ArchiveBrowserPage: archive -> account -> folders."""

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


class FolderTreeView(QTreeView):
    folder_selected = pyqtSignal(int, int)  # (account_id, folder_id)
    account_selected = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderHidden(True)
        self._model = QStandardItemModel()
        self.setModel(self._model)
        sel = self.selectionModel()
        if sel is not None:
            sel.currentChanged.connect(self._on_current_changed)
        self._archive: Archive | None = None

    def load_archive(self, archive: Archive) -> None:
        self._archive = archive
        self._model.clear()
        root = QStandardItem(f"[A] {archive.name}")
        root.setData(KIND_ARCHIVE, ROLE_KIND)
        root.setData(0, ROLE_ID)
        self._model.appendRow(root)
        for acct in archive.db.list_accounts():
            label = f"[M] {acct['display_name']} ({acct['provider_id']})"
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
        if item is None:
            return
        kind = item.data(ROLE_KIND)
        node_id = int(item.data(ROLE_ID) or 0)
        if kind == KIND_FOLDER:
            account_item = item.parent()
            while (
                account_item is not None
                and account_item.data(ROLE_KIND) != KIND_ACCOUNT
            ):
                account_item = account_item.parent()
            account_id = (
                int(account_item.data(ROLE_ID)) if account_item is not None else 0
            )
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

- [ ] **Step 2: Update `main_window.py` import**

In `mailstore/ui/main_window.py`, replace:

```python
from mailstore.ui.widgets.archive_tree import ArchiveTreeView
```

with:

```python
from mailstore.ui.widgets.folder_tree import FolderTreeView
```

Replace every `ArchiveTreeView` with `FolderTreeView` in the same file (field type hints and `self.tree = ArchiveTreeView()` construction).

- [ ] **Step 3: Delete old file**

```bash
rm mailstore/ui/widgets/archive_tree.py
```

- [ ] **Step 4: Run existing UI test to verify import chain**

Run: `pytest tests/ui/test_main_window.py -v`
Expected: PASS (behaviour unchanged).

- [ ] **Step 5: Run full suite**

Run: `pytest -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add mailstore/ui/widgets/folder_tree.py mailstore/ui/main_window.py
git add -u mailstore/ui/widgets/archive_tree.py
git commit -m "refactor(ui): rename ArchiveTreeView to FolderTreeView"
```

---

## Task 3: Navigator model + `build_account_subtree` helper

**Files:**
- Create: `mailstore/ui/navigator/__init__.py`
- Create: `mailstore/ui/navigator/navigator_model.py`
- Create: `tests/unit/ui/__init__.py`
- Create: `tests/unit/ui/test_navigator_model.py`

- [ ] **Step 1: Create test**

Create `tests/unit/ui/__init__.py` as empty file.

Create `tests/unit/ui/test_navigator_model.py`:

```python
"""Unit tests for NavigatorModel."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")

from mailstore.ui.navigator.navigator_model import (  # noqa: E402
    NavigatorModel,
    ROLE_ACCOUNT_ID,
    ROLE_FOLDER_ID,
    ROLE_KIND,
    ROLE_PAGE,
    KIND_PAGE,
    KIND_ARCHIVE_ROOT,
    KIND_ACCOUNT,
    KIND_FOLDER,
)


class _FakeDb:
    def __init__(self, accounts, folders_by_account):
        self._accounts = accounts
        self._folders = folders_by_account

    def list_accounts(self):
        return self._accounts

    def list_folders(self, account_id):
        return self._folders.get(account_id, [])

    @property
    def conn(self):
        class _C:
            def execute(self_inner, *_args, **_kw):
                class _R:
                    def fetchone(_self):
                        return (0,)
                return _R()
        return _C()


class _FakeArchive:
    def __init__(self, name, db):
        self.name = name
        self.db = db


def _archive_with(accounts, folders):
    return _FakeArchive("default", _FakeDb(accounts, folders))


@pytest.mark.ui
def test_navigator_model_builds_action_entries(qtbot):
    m = NavigatorModel()
    m.populate(_archive_with([], {}))
    root = m.invisibleRootItem()
    labels = [root.child(i).text() for i in range(root.rowCount())]
    # Five action entries + one archive-root subtree
    assert "Start Page" in labels[0]
    assert any("archivio" in label.lower() for label in labels)
    assert any("cerca email" in label.lower() for label in labels)
    assert any("archivia email" in label.lower() for label in labels)
    assert any("strumenti" in label.lower() for label in labels)
    assert any("informazioni" in label.lower() for label in labels)


@pytest.mark.ui
def test_navigator_model_action_entries_have_page_role(qtbot):
    m = NavigatorModel()
    m.populate(_archive_with([], {}))
    root = m.invisibleRootItem()
    for i in range(root.rowCount()):
        item = root.child(i)
        kind = item.data(ROLE_KIND)
        if kind == KIND_PAGE:
            assert item.data(ROLE_PAGE) in {
                "start",
                "search",
                "archive_email",
                "admin",
                "about",
            }
        elif kind == KIND_ARCHIVE_ROOT:
            assert item.data(ROLE_PAGE) == "browser"


@pytest.mark.ui
def test_navigator_model_populates_account_folder_subtree(qtbot):
    accounts = [
        {"id": 1, "display_name": "A1", "provider_id": "gmail"},
        {"id": 2, "display_name": "A2", "provider_id": "tiscali"},
    ]
    folders = {
        1: [
            {"id": 10, "path": "INBOX"},
            {"id": 11, "path": "INBOX/Sub"},
            {"id": 12, "path": "Sent"},
        ],
        2: [
            {"id": 20, "path": "INBOX"},
            {"id": 21, "path": "Trash"},
            {"id": 22, "path": "Junk"},
        ],
    }
    m = NavigatorModel()
    m.populate(_archive_with(accounts, folders))

    # Find archive root
    root = m.invisibleRootItem()
    archive_root = None
    for i in range(root.rowCount()):
        if root.child(i).data(ROLE_KIND) == KIND_ARCHIVE_ROOT:
            archive_root = root.child(i)
            break
    assert archive_root is not None
    assert archive_root.rowCount() == 2  # 2 accounts

    acct1 = archive_root.child(0)
    assert acct1.data(ROLE_KIND) == KIND_ACCOUNT
    assert acct1.data(ROLE_ACCOUNT_ID) == 1
    assert acct1.rowCount() == 2  # INBOX + Sent (INBOX/Sub is nested)

    inbox = acct1.child(0)
    assert inbox.data(ROLE_KIND) == KIND_FOLDER
    assert inbox.data(ROLE_FOLDER_ID) == 10
    assert inbox.rowCount() == 1  # nested Sub


@pytest.mark.ui
def test_navigator_model_refresh_rebuilds_archive_subtree_only(qtbot):
    m = NavigatorModel()
    m.populate(_archive_with([], {}))
    action_count_before = m.invisibleRootItem().rowCount()

    m.refresh_archive_subtree(
        _archive_with(
            [{"id": 1, "display_name": "A1", "provider_id": "gmail"}],
            {1: [{"id": 10, "path": "INBOX"}]},
        )
    )
    assert m.invisibleRootItem().rowCount() == action_count_before
    # Find archive root and assert it has the new account
    root = m.invisibleRootItem()
    for i in range(root.rowCount()):
        if root.child(i).data(ROLE_KIND) == KIND_ARCHIVE_ROOT:
            assert root.child(i).rowCount() == 1
            return
    raise AssertionError("archive root not found")
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/unit/ui/test_navigator_model.py -v`
Expected: FAIL — import error.

- [ ] **Step 3: Create `navigator/__init__.py`**

Create empty `mailstore/ui/navigator/__init__.py`.

- [ ] **Step 4: Create `navigator_model.py`**

Create `mailstore/ui/navigator/navigator_model.py`:

```python
"""Unified tree model for the left-side navigator.

Holds both action entries (Start Page, Search, etc.) and the live
"Il mio archivio" subtree (archive -> accounts -> folders) in one model.
"""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QStandardItem, QStandardItemModel

from mailstore.services.archive_service import Archive

ROLE_KIND = Qt.ItemDataRole.UserRole + 1
ROLE_PAGE = Qt.ItemDataRole.UserRole + 2
ROLE_ACCOUNT_ID = Qt.ItemDataRole.UserRole + 3
ROLE_FOLDER_ID = Qt.ItemDataRole.UserRole + 4

KIND_PAGE = "page"
KIND_ARCHIVE_ROOT = "archive_root"
KIND_ACCOUNT = "account"
KIND_FOLDER = "folder"


def _make_page_item(label: str, page_id: str) -> QStandardItem:
    item = QStandardItem(label)
    item.setData(KIND_PAGE, ROLE_KIND)
    item.setData(page_id, ROLE_PAGE)
    item.setEditable(False)
    return item


def build_account_subtree(parent_item: QStandardItem, archive: Archive, account_id: int) -> None:
    """Populate `parent_item` with folder items for one account.

    Shared between the navigator and the in-page folder tree.
    """
    folders = archive.db.list_folders(account_id)
    nodes: dict[str, QStandardItem] = {}
    for f in folders:
        path = f["path"]
        try:
            count_row = archive.db.conn.execute(
                "SELECT COUNT(*) FROM message_placements WHERE folder_id = ?",
                (int(f["id"]),),
            ).fetchone()
            count = int(count_row[0]) if count_row is not None else 0
        except Exception:
            count = 0
        label = f"{path.rsplit('/', 1)[-1]} ({count})"
        item = QStandardItem(label)
        item.setData(KIND_FOLDER, ROLE_KIND)
        item.setData(int(f["id"]), ROLE_FOLDER_ID)
        item.setData(account_id, ROLE_ACCOUNT_ID)
        item.setData("browser", ROLE_PAGE)
        item.setEditable(False)
        nodes[path] = item
        parent_path = path.rsplit("/", 1)[0] if "/" in path else None
        if parent_path and parent_path in nodes:
            nodes[parent_path].appendRow(item)
        else:
            parent_item.appendRow(item)


class NavigatorModel(QStandardItemModel):
    """Single unified model for the navigator tree."""

    def populate(self, archive: Archive | None) -> None:
        self.clear()
        root = self.invisibleRootItem()

        root.appendRow(_make_page_item(self.tr("Start Page"), "start"))

        archive_root = QStandardItem(self.tr("Il mio archivio"))
        archive_root.setData(KIND_ARCHIVE_ROOT, ROLE_KIND)
        archive_root.setData("browser", ROLE_PAGE)
        archive_root.setEditable(False)
        root.appendRow(archive_root)
        self._archive_root_item = archive_root

        root.appendRow(_make_page_item(self.tr("Cerca email"), "search"))
        root.appendRow(_make_page_item(self.tr("Archivia email"), "archive_email"))
        root.appendRow(_make_page_item(self.tr("Strumenti amministrativi"), "admin"))
        root.appendRow(_make_page_item(self.tr("Informazioni"), "about"))

        if archive is not None:
            self._populate_archive_subtree(archive_root, archive)

    def refresh_archive_subtree(self, archive: Archive | None) -> None:
        if not hasattr(self, "_archive_root_item"):
            self.populate(archive)
            return
        archive_root = self._archive_root_item
        archive_root.removeRows(0, archive_root.rowCount())
        if archive is not None:
            self._populate_archive_subtree(archive_root, archive)

    def _populate_archive_subtree(self, archive_root: QStandardItem, archive: Archive) -> None:
        try:
            accounts: list[Any] = list(archive.db.list_accounts())
        except Exception as exc:
            err = QStandardItem(self.tr("Errore: ") + str(exc))
            err.setEditable(False)
            archive_root.appendRow(err)
            return
        for acct in accounts:
            label = f"{acct['display_name']} ({acct['provider_id']})"
            acct_item = QStandardItem(label)
            acct_item.setData(KIND_ACCOUNT, ROLE_KIND)
            acct_item.setData(int(acct["id"]), ROLE_ACCOUNT_ID)
            acct_item.setData("browser", ROLE_PAGE)
            acct_item.setEditable(False)
            archive_root.appendRow(acct_item)
            build_account_subtree(acct_item, archive, int(acct["id"]))
```

- [ ] **Step 5: Run test, verify pass**

Run: `pytest tests/unit/ui/test_navigator_model.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add mailstore/ui/navigator/ tests/unit/ui/__init__.py tests/unit/ui/test_navigator_model.py
git commit -m "feat(ui/navigator): NavigatorModel with action entries and archive subtree"
```

---

## Task 4: NavigatorWidget

**Files:**
- Create: `mailstore/ui/navigator/navigator_widget.py`
- Modify: `tests/unit/ui/test_navigator_model.py` (add navigation_requested tests)

- [ ] **Step 1: Add failing tests**

Append to `tests/unit/ui/test_navigator_model.py`:

```python
@pytest.mark.ui
def test_navigator_widget_emits_page_signal_on_action_entry(qtbot):
    from mailstore.ui.navigator.navigator_widget import NavigatorWidget

    w = NavigatorWidget()
    qtbot.addWidget(w)
    w.populate(_archive_with([], {}))

    received: list[tuple[str, dict]] = []
    w.navigation_requested.connect(lambda pid, ctx: received.append((pid, ctx)))

    # Select the "Start Page" row (first child of root)
    model = w.tree.model()
    start_index = model.index(0, 0)
    w.tree.setCurrentIndex(start_index)

    assert received, "expected at least one navigation_requested emission"
    assert received[-1][0] == "start"
    assert received[-1][1] == {}


@pytest.mark.ui
def test_navigator_widget_emits_browser_context_on_folder_click(qtbot):
    from mailstore.ui.navigator.navigator_widget import NavigatorWidget

    accounts = [{"id": 7, "display_name": "A", "provider_id": "gmail"}]
    folders = {7: [{"id": 42, "path": "INBOX"}]}
    w = NavigatorWidget()
    qtbot.addWidget(w)
    w.populate(_archive_with(accounts, folders))

    received: list[tuple[str, dict]] = []
    w.navigation_requested.connect(lambda pid, ctx: received.append((pid, ctx)))

    model = w.tree.model()
    # archive root is row 1 in our populate() ordering
    archive_root_idx = model.index(1, 0)
    acct_idx = model.index(0, 0, archive_root_idx)
    folder_idx = model.index(0, 0, acct_idx)
    w.tree.setCurrentIndex(folder_idx)

    match = [r for r in received if r[0] == "browser"]
    assert match
    assert match[-1][1] == {"account_id": 7, "folder_id": 42}


@pytest.mark.ui
def test_navigator_widget_search_box_emits_query(qtbot):
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest

    from mailstore.ui.navigator.navigator_widget import NavigatorWidget

    w = NavigatorWidget()
    qtbot.addWidget(w)
    w.populate(_archive_with([], {}))

    received: list[tuple[str, dict]] = []
    w.navigation_requested.connect(lambda pid, ctx: received.append((pid, ctx)))

    w.search_box.setText("hello world")
    QTest.keyClick(w.search_box, Qt.Key.Key_Return)

    match = [r for r in received if r[0] == "search"]
    assert match
    assert match[-1][1] == {"query": "hello world"}
```

- [ ] **Step 2: Run tests, verify failure**

Run: `pytest tests/unit/ui/test_navigator_model.py -v`
Expected: FAIL — `navigator_widget` import error.

- [ ] **Step 3: Create widget**

Create `mailstore/ui/navigator/navigator_widget.py`:

```python
"""Left-side navigator: search box + tree view (actions + archive subtree)."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QLineEdit, QTreeView, QVBoxLayout, QWidget

from mailstore.services.archive_service import Archive

from .navigator_model import (
    KIND_ACCOUNT,
    KIND_ARCHIVE_ROOT,
    KIND_FOLDER,
    KIND_PAGE,
    NavigatorModel,
    ROLE_ACCOUNT_ID,
    ROLE_FOLDER_ID,
    ROLE_KIND,
    ROLE_PAGE,
)


class NavigatorWidget(QWidget):
    """Composes a search box and a QTreeView over NavigatorModel."""

    navigation_requested = pyqtSignal(str, dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._model = NavigatorModel()

        self.search_box = QLineEdit(self)
        self.search_box.setPlaceholderText(self.tr("Cerca nell'archivio"))
        self.search_box.returnPressed.connect(self._on_search_enter)

        self.tree = QTreeView(self)
        self.tree.setHeaderHidden(True)
        self.tree.setModel(self._model)
        sel = self.tree.selectionModel()
        if sel is not None:
            sel.currentChanged.connect(self._on_current_changed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self.search_box)
        layout.addWidget(self.tree, stretch=1)

    def populate(self, archive: Archive | None) -> None:
        self._model.populate(archive)
        self.tree.expandAll()

    def refresh_archive_subtree(self, archive: Archive | None) -> None:
        selected = self.tree.currentIndex()
        selected_path: list[int] = []
        idx = selected
        while idx.isValid():
            selected_path.insert(0, idx.row())
            idx = idx.parent()

        self._model.refresh_archive_subtree(archive)
        self.tree.expandAll()

        # Best-effort: restore if the path still resolves
        restored = self._model.invisibleRootItem().index()
        cur = None
        for row in selected_path:
            candidate = self._model.index(row, 0, cur if cur is not None else restored.parent())
            if not candidate.isValid():
                return
            cur = candidate
        if cur is not None and cur.isValid():
            self.tree.setCurrentIndex(cur)

    def _on_search_enter(self) -> None:
        text = self.search_box.text().strip()
        if not text:
            return
        self.navigation_requested.emit("search", {"query": text})

    def _on_current_changed(self, current, _previous) -> None:
        if not current.isValid():
            return
        item = self._model.itemFromIndex(current)
        if item is None:
            return
        kind = item.data(ROLE_KIND)
        page_id = item.data(ROLE_PAGE)
        if page_id is None:
            return

        if kind == KIND_FOLDER:
            account_id = int(item.data(ROLE_ACCOUNT_ID) or 0)
            folder_id = int(item.data(ROLE_FOLDER_ID) or 0)
            self.navigation_requested.emit(page_id, {"account_id": account_id, "folder_id": folder_id})
        elif kind == KIND_ACCOUNT:
            account_id = int(item.data(ROLE_ACCOUNT_ID) or 0)
            self.navigation_requested.emit(page_id, {"account_id": account_id})
        elif kind in (KIND_PAGE, KIND_ARCHIVE_ROOT):
            self.navigation_requested.emit(page_id, {})
```

- [ ] **Step 4: Run tests, verify pass**

Run: `pytest tests/unit/ui/test_navigator_model.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/navigator/navigator_widget.py tests/unit/ui/test_navigator_model.py
git commit -m "feat(ui/navigator): NavigatorWidget with search box and navigation signal"
```

---

## Task 5: `provider_card` widget

**Files:**
- Create: `mailstore/ui/widgets/provider_card.py`
- Create: `mailstore/ui/assets/providers/.gitkeep`
- Test: `tests/unit/ui/test_pages_smoke.py` (first test)

- [ ] **Step 1: Create assets placeholder**

Create `mailstore/ui/assets/providers/.gitkeep` as empty file.

- [ ] **Step 2: Write the failing test**

Create `tests/unit/ui/test_pages_smoke.py`:

```python
"""Smoke tests for UI pages and widgets."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_provider_card_emits_provider_on_click(qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.widgets.provider_card import ProviderCard

    provider = get_provider("gmail")
    card = ProviderCard(provider)
    qtbot.addWidget(card)

    received = []
    card.provider_clicked.connect(lambda p: received.append(p))
    card.click()

    assert received == [provider]


@pytest.mark.ui
def test_provider_card_size_is_fixed(qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.widgets.provider_card import ProviderCard

    card = ProviderCard(get_provider("tiscali"))
    qtbot.addWidget(card)
    assert card.minimumWidth() >= 140
    assert card.minimumHeight() >= 100
```

- [ ] **Step 3: Run test, verify failure**

Run: `pytest tests/unit/ui/test_pages_smoke.py -v`
Expected: FAIL — `ProviderCard` import error.

- [ ] **Step 4: Create widget**

Create `mailstore/ui/widgets/provider_card.py`:

```python
"""ProviderCard: a clickable tile representing an IMAP provider."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QStyle, QToolButton

from mailstore.imap.providers import Provider

_ASSETS_ROOT = Path(__file__).resolve().parent.parent / "assets" / "providers"


class ProviderCard(QToolButton):
    """Large icon-over-label button for a single provider."""

    provider_clicked = pyqtSignal(object)  # emits Provider

    def __init__(self, provider: Provider, parent=None) -> None:
        super().__init__(parent)
        self._provider = provider
        self.setText(provider.display_name)
        self.setToolButtonStyle(
            # icon above text
            # use the enum value; ToolButtonTextUnderIcon == 2
            self.toolButtonStyle().__class__.ToolButtonTextUnderIcon
        )
        self.setIcon(self._load_icon())
        self.setIconSize(QSize(48, 48))
        self.setMinimumSize(160, 120)
        self.setAutoRaise(False)
        self.clicked.connect(self._on_clicked)

    @property
    def provider(self) -> Provider:
        return self._provider

    def _load_icon(self) -> QIcon:
        asset = _ASSETS_ROOT / f"{self._provider.id}.png"
        if asset.exists():
            return QIcon(str(asset))
        style = self.style()
        if style is not None:
            return style.standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation)
        return QIcon()

    def _on_clicked(self) -> None:
        self.provider_clicked.emit(self._provider)
```

- [ ] **Step 5: Run test, verify pass**

Run: `pytest tests/unit/ui/test_pages_smoke.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add mailstore/ui/widgets/provider_card.py mailstore/ui/assets/ tests/unit/ui/test_pages_smoke.py
git commit -m "feat(ui/widgets): ProviderCard tile with icon fallback"
```

---

## Task 6: BrandedAccountWizard

**Files:**
- Create: `mailstore/ui/dialogs/branded_account_wizard.py`
- Create: `tests/unit/ui/test_branded_wizard.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/ui/test_branded_wizard.py`:

```python
"""Unit tests for BrandedAccountWizard."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_branded_wizard_header_uses_brand_color(qtbot):
    from mailstore.imap.providers import Provider
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    p = Provider(
        id="test",
        display_name="Test",
        imap_host="imap.test",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/generic_imap.md",
        brand_color="#123456",
    )
    archive = MagicMock()
    creds = MagicMock()
    w = BrandedAccountWizard(p, archive, creds)
    qtbot.addWidget(w)

    assert w.header_color() == "#123456"


@pytest.mark.ui
def test_branded_wizard_header_default_color_when_none(qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    p = get_provider("tiscali")  # no brand_color
    archive = MagicMock()
    creds = MagicMock()
    w = BrandedAccountWizard(p, archive, creds)
    qtbot.addWidget(w)

    assert w.header_color() == "#2C5282"


@pytest.mark.ui
def test_branded_wizard_save_writes_db_and_credentials(monkeypatch, qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs import branded_account_wizard as mod
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    class _FakeImap:
        def __init__(self):
            self.closed = False

        @classmethod
        def connect(cls, *_a, **_kw):
            return cls()

        def login(self, _user, _pw):
            return None

        def list_folders(self):
            return [MagicMock(path="INBOX")]

        def logout(self):
            self.closed = True

    monkeypatch.setattr(mod, "ImapClient", _FakeImap)

    archive = MagicMock()
    archive.db.insert_account.return_value = 99
    creds = MagicMock()

    w = BrandedAccountWizard(get_provider("tiscali"), archive, creds)
    qtbot.addWidget(w)

    w.display_name_edit.setText("Posta")
    w.username_edit.setText("me@tiscali.it")
    w.password_edit.setText("secret")

    w._on_save()  # direct invocation bypasses event loop

    assert archive.db.insert_account.call_count == 1
    assert creds.set_password.call_count == 1
    creds.set_password.assert_called_with(99, "me@tiscali.it", "secret")
```

- [ ] **Step 2: Run tests, verify failure**

Run: `pytest tests/unit/ui/test_branded_wizard.py -v`
Expected: FAIL — module not found.

- [ ] **Step 3: Create wizard**

Create `mailstore/ui/dialogs/branded_account_wizard.py`:

```python
"""BrandedAccountWizard: per-provider branded dialog for adding accounts."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from mailstore.imap.client import ImapClient
from mailstore.imap.providers import Provider
from mailstore.services.archive_service import Archive
from mailstore.services.credential_service import CredentialService

_DEFAULT_BRAND_COLOR = "#2C5282"


class BrandedAccountWizard(QDialog):
    """Dialog with a colored header and basic/advanced body pages."""

    def __init__(
        self,
        provider: Provider,
        archive: Archive,
        credential_service: CredentialService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._provider = provider
        self._archive = archive
        self._credential_service = credential_service
        self._saved_account_id: int | None = None

        self.setWindowTitle(self.tr("Archivia {name}").format(name=provider.display_name))
        self.setMinimumSize(520, 420)

        self._header = self._build_header()
        self._body = QStackedWidget(self)
        self._body.addWidget(self._build_basic_page())
        self._body.addWidget(self._build_advanced_page())

        self._status = QLabel(self)
        self._status.setWordWrap(True)
        self._status.setStyleSheet("color: #B03030;")

        self._advanced_button = QDialogButtonBox.StandardButton.Help  # placeholder slot
        self._buttons = QDialogButtonBox(self)
        self._advanced_btn = self._buttons.addButton(
            self.tr("< Impostazioni avanzate"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self._save_btn = self._buttons.addButton(
            self.tr("Salva"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self._cancel_btn = self._buttons.addButton(
            self.tr("Annulla"), QDialogButtonBox.ButtonRole.RejectRole
        )
        self._advanced_btn.clicked.connect(self._toggle_advanced)
        self._save_btn.clicked.connect(self._on_save)
        self._cancel_btn.clicked.connect(self.reject)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 8)
        root.setSpacing(0)
        root.addWidget(self._header)
        root.addWidget(self._body, stretch=1)
        root.addWidget(self._status)
        root.addWidget(self._buttons)

    # ----- public API -----

    def header_color(self) -> str:
        return self._provider.brand_color or _DEFAULT_BRAND_COLOR

    def saved_account_id(self) -> int | None:
        return self._saved_account_id

    # ----- UI builders -----

    def _build_header(self) -> QWidget:
        header = QWidget(self)
        header.setAutoFillBackground(True)
        palette = header.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(self.header_color()))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#FFFFFF"))
        header.setPalette(palette)
        header.setMinimumHeight(64)

        title = QLabel(self.tr("Archivia {name}").format(name=self._provider.display_name), header)
        title.setStyleSheet("color: white; font-size: 16pt; font-weight: bold;")

        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.addWidget(title)
        layout.addStretch(1)
        return header

    def _build_basic_page(self) -> QWidget:
        w = QWidget(self)
        form = QFormLayout(w)

        self.display_name_edit = QLineEdit(w)
        self.display_name_edit.setPlaceholderText(self.tr("Posta personale"))
        self.host_edit = QLineEdit(w)
        self.port_edit = QLineEdit(w)
        self.port_edit.setText(str(self._provider.imap_port))
        self.username_edit = QLineEdit(w)
        self.username_edit.setPlaceholderText("you@example.com")
        self.password_edit = QLineEdit(w)
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)

        if self._provider.imap_host:
            self.host_edit.setText(self._provider.imap_host)
            self.host_edit.setReadOnly(True)

        form.addRow(self.tr("Nome"), self.display_name_edit)
        form.addRow(self.tr("Server IMAP"), self.host_edit)
        form.addRow(self.tr("Porta"), self.port_edit)
        form.addRow(self.tr("Email"), self.username_edit)
        form.addRow(self.tr("Password"), self.password_edit)

        notes = QLabel(w)
        notes.setWordWrap(True)
        notes_path = Path(self._provider.setup_notes_path)
        if notes_path.exists():
            try:
                notes.setText(notes_path.read_text(encoding="utf-8"))
            except Exception:
                notes.setText("")
        if self._provider.requires_app_password:
            notes.setText(
                (notes.text() or "")
                + "\n\n"
                + self.tr("Questo provider richiede una App Password dedicata.")
            )
        form.addRow(notes)

        return w

    def _build_advanced_page(self) -> QWidget:
        w = QWidget(self)
        layout = QVBoxLayout(w)

        filter_box = QGroupBox(self.tr("Filtro"), w)
        filter_form = QFormLayout(filter_box)
        self.unread_only_edit = QLabel(self.tr("(non ancora supportato)"), filter_box)
        filter_form.addRow(self.tr("Solo non letti"), self.unread_only_edit)
        layout.addWidget(filter_box)

        conn_box = QGroupBox(self.tr("Connessione"), w)
        conn_form = QFormLayout(conn_box)
        self.timeout_edit = QLineEdit(conn_box)
        self.timeout_edit.setText("30")
        conn_form.addRow(self.tr("Timeout (sec)"), self.timeout_edit)
        layout.addWidget(conn_box)
        layout.addStretch(1)
        return w

    # ----- slots -----

    def _toggle_advanced(self) -> None:
        new_index = 1 if self._body.currentIndex() == 0 else 0
        self._body.setCurrentIndex(new_index)
        self._advanced_btn.setText(
            self.tr("< Impostazioni avanzate") if new_index == 0 else self.tr("Impostazioni avanzate >")
        )

    def _on_save(self) -> None:
        display_name = self.display_name_edit.text().strip() or self._provider.display_name
        host = self.host_edit.text().strip()
        try:
            port = int(self.port_edit.text().strip() or self._provider.imap_port)
        except ValueError:
            self._status.setText(self.tr("Porta non valida."))
            return
        username = self.username_edit.text().strip()
        password = self.password_edit.text()

        if not host or not username or not password:
            self._status.setText(self.tr("Compila tutti i campi obbligatori."))
            return

        try:
            client = ImapClient.connect(host=host, port=port, use_ssl=self._provider.use_ssl)
            client.login(username, password)
            client.list_folders()
            client.logout()
        except Exception as exc:
            self._status.setText(self.tr("Errore IMAP: {err}").format(err=str(exc)))
            return

        try:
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
            self._status.setText(self.tr("Errore salvataggio: {err}").format(err=str(exc)))
            return

        self._saved_account_id = int(account_id)
        self.accept()
```

- [ ] **Step 4: Run tests, verify pass**

Run: `pytest tests/unit/ui/test_branded_wizard.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/dialogs/branded_account_wizard.py tests/unit/ui/test_branded_wizard.py
git commit -m "feat(ui/dialogs): BrandedAccountWizard replaces AccountWizard"
```

---

## Task 7: StartPage

**Files:**
- Create: `mailstore/ui/pages/__init__.py`
- Create: `mailstore/ui/pages/start_page.py`
- Modify: `tests/unit/ui/test_pages_smoke.py`

- [ ] **Step 1: Add failing test**

Append to `tests/unit/ui/test_pages_smoke.py`:

```python
@pytest.mark.ui
def test_start_page_emits_navigate_on_card_click(qtbot):
    from mailstore.ui.pages.start_page import StartPage

    page = StartPage(data_dir=None, archive=None)
    qtbot.addWidget(page)

    received: list[str] = []
    page.navigate_to.connect(lambda pid: received.append(pid))
    page.archive_button.click()
    assert received[-1] == "archive_email"

    page.search_button.click()
    assert received[-1] == "search"

    page.admin_button.click()
    assert received[-1] == "admin"

    page.about_button.click()
    assert received[-1] == "about"
```

- [ ] **Step 2: Run test, verify failure**

Run: `pytest tests/unit/ui/test_pages_smoke.py -v`
Expected: FAIL — `StartPage` import error.

- [ ] **Step 3: Create pages package and StartPage**

Create empty `mailstore/ui/pages/__init__.py`.

Create `mailstore/ui/pages/start_page.py`:

```python
"""StartPage: quick-access tiles and a dashboard column."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from mailstore import __version__ as app_version


def _make_tile(label: str, icon: QIcon) -> QToolButton:
    btn = QToolButton()
    btn.setText(label)
    btn.setIcon(icon)
    btn.setIconSize(QSize(48, 48))
    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    btn.setMinimumSize(96, 96)
    return btn


class StartPage(QWidget):
    """Two-column: Quick access + Dashboard."""

    navigate_to = pyqtSignal(str)

    def __init__(self, data_dir: Path | None, archive: Any | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data_dir = data_dir
        self._archive = archive

        layout = QHBoxLayout(self)
        layout.addWidget(self._build_quick_access(), stretch=1)
        layout.addWidget(self._build_dashboard(), stretch=1)

    def _build_quick_access(self) -> QWidget:
        box = QGroupBox(self.tr("Accesso rapido"), self)
        grid = QGridLayout(box)
        style = self.style()

        def icon(pix: QStyle.StandardPixmap) -> QIcon:
            return style.standardIcon(pix) if style else QIcon()

        self.archive_button = _make_tile(
            self.tr("Archivia email"), icon(QStyle.StandardPixmap.SP_FileDialogNewFolder)
        )
        self.search_button = _make_tile(
            self.tr("Cerca email"), icon(QStyle.StandardPixmap.SP_FileDialogContentsView)
        )
        self.admin_button = _make_tile(
            self.tr("Strumenti"), icon(QStyle.StandardPixmap.SP_ComputerIcon)
        )
        self.about_button = _make_tile(
            self.tr("Informazioni"), icon(QStyle.StandardPixmap.SP_MessageBoxInformation)
        )

        self.archive_button.clicked.connect(lambda: self.navigate_to.emit("archive_email"))
        self.search_button.clicked.connect(lambda: self.navigate_to.emit("search"))
        self.admin_button.clicked.connect(lambda: self.navigate_to.emit("admin"))
        self.about_button.clicked.connect(lambda: self.navigate_to.emit("about"))

        grid.addWidget(self.archive_button, 0, 0)
        grid.addWidget(self.search_button, 0, 1)
        grid.addWidget(self.admin_button, 1, 0)
        grid.addWidget(self.about_button, 1, 1)
        return box

    def _build_dashboard(self) -> QWidget:
        box = QGroupBox(self.tr("Dashboard"), self)
        layout = QVBoxLayout(box)
        form = QFormLayout()

        form.addRow(self.tr("Versione"), QLabel(app_version))
        form.addRow(
            self.tr("Archivio"),
            QLabel(self._archive.name if self._archive is not None else "—"),
        )
        form.addRow(
            self.tr("Path"),
            QLabel(str(self._data_dir) if self._data_dir is not None else "—"),
        )

        n_accounts = 0
        n_messages = 0
        if self._archive is not None:
            try:
                n_accounts = len(list(self._archive.db.list_accounts()))
                row = self._archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()
                n_messages = int(row[0]) if row is not None else 0
            except Exception:
                pass
        form.addRow(self.tr("Account"), QLabel(str(n_accounts)))
        form.addRow(self.tr("Messaggi"), QLabel(str(n_messages)))

        layout.addLayout(form)
        layout.addStretch(1)
        return box
```

- [ ] **Step 4: Run test, verify pass**

Run: `pytest tests/unit/ui/test_pages_smoke.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/pages/__init__.py mailstore/ui/pages/start_page.py tests/unit/ui/test_pages_smoke.py
git commit -m "feat(ui/pages): StartPage with quick-access tiles and dashboard"
```

---

## Task 8: ArchiveBrowserPage (extract legacy three-pane)

**Files:**
- Create: `mailstore/ui/pages/archive_browser_page.py`
- Modify: `tests/unit/ui/test_pages_smoke.py`

- [ ] **Step 1: Add failing test**

Append to `tests/unit/ui/test_pages_smoke.py`:

```python
@pytest.mark.ui
def test_archive_browser_page_smoke(qtbot, tmp_archive):
    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage

    page = ArchiveBrowserPage(archive=tmp_archive.archive)
    qtbot.addWidget(page)
    page.show()
    assert page.tree is not None
    assert page.list is not None
    assert page.preview is not None
```

(Assumes the existing `tmp_archive` fixture in `tests/conftest.py` exposes an `.archive` attribute — if not, use `tmp_archive` directly and adapt.)

- [ ] **Step 2: Run test, verify failure**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_archive_browser_page_smoke -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Create page**

Create `mailstore/ui/pages/archive_browser_page.py`:

```python
"""ArchiveBrowserPage: legacy 3-pane (folder tree | message list | preview)."""

from __future__ import annotations

from mailstore.imap.parse import parse_message
from mailstore.services.archive_service import Archive
from mailstore.ui.widgets.folder_tree import FolderTreeView
from mailstore.ui.widgets.message_list import MessageListView
from mailstore.ui.widgets.message_preview import MessagePreview

from PyQt6.QtWidgets import QHBoxLayout, QSplitter, QWidget


class ArchiveBrowserPage(QWidget):
    def __init__(self, archive: Archive, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._archive = archive

        self.tree = FolderTreeView()
        self.list = MessageListView()
        self.preview = MessagePreview()

        splitter = QSplitter()
        splitter.addWidget(self.tree)
        splitter.addWidget(self.list)
        splitter.addWidget(self.preview)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        splitter.setStretchFactor(2, 2)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)

        self.tree.folder_selected.connect(self._on_folder_selected)
        self.list.message_selected.connect(self._on_message_selected)

        self.tree.load_archive(archive)

    def refresh(self, archive: Archive | None = None) -> None:
        if archive is not None:
            self._archive = archive
        self.tree.load_archive(self._archive)

    def show_folder(self, account_id: int, folder_id: int) -> None:
        # Drive internal selection; fallback to direct query if the tree
        # does not expose the folder yet.
        self._on_folder_selected(account_id, folder_id)

    def _on_folder_selected(self, _account_id: int, folder_id: int) -> None:
        rows = self._archive.db.list_placements_for_folder(folder_id)
        self.list.show_placements(rows)

    def _on_message_selected(self, message_id: int) -> None:
        msg = self._archive.db.get_message(message_id)
        if msg is None:
            return
        blob_path = msg["blob_path"]
        raw = self._archive.blobs.read(blob_path)
        self.preview.show_message(raw)
```

- [ ] **Step 4: Run test, verify pass**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_archive_browser_page_smoke -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/pages/archive_browser_page.py tests/unit/ui/test_pages_smoke.py
git commit -m "feat(ui/pages): ArchiveBrowserPage extracts the legacy 3-pane view"
```

---

## Task 9: SearchPage

**Files:**
- Create: `mailstore/ui/pages/search_page.py`
- Modify: `tests/unit/ui/test_pages_smoke.py`

- [ ] **Step 1: Add failing test**

Append to `tests/unit/ui/test_pages_smoke.py`:

```python
@pytest.mark.ui
def test_search_page_run_query_populates_field(qtbot, tmp_archive):
    from mailstore.search.fts_index import FtsIndex
    from mailstore.services.search_service import SearchService
    from mailstore.ui.pages.search_page import SearchPage

    fts = FtsIndex(tmp_archive.archive.db.conn)
    svc = SearchService(tmp_archive.archive.db, fts)

    page = SearchPage(archive=tmp_archive.archive, search_service=svc)
    qtbot.addWidget(page)
    page.run_query("hello")
    assert page.query_edit.text() == "hello"
```

- [ ] **Step 2: Run test, verify failure**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_search_page_run_query_populates_field -v`
Expected: FAIL.

- [ ] **Step 3: Create page**

Create `mailstore/ui/pages/search_page.py`:

```python
"""SearchPage: structured search form + results table."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mailstore.services.archive_service import Archive
from mailstore.services.search_service import SearchService
from mailstore.ui.widgets.message_list import MessageListView
from mailstore.ui.widgets.message_preview import MessagePreview


class SearchPage(QWidget):
    def __init__(
        self,
        archive: Archive,
        search_service: SearchService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._archive = archive
        self._svc = search_service

        self.query_edit = QLineEdit(self)
        self.query_edit.setPlaceholderText(self.tr("Testo da cercare"))

        self.run_button = QPushButton(self.tr("Cerca"), self)
        self.new_query_button = QPushButton(self.tr("Nuova query"), self)
        self.run_button.clicked.connect(self._on_search)
        self.new_query_button.clicked.connect(self._on_new_query)
        self.query_edit.returnPressed.connect(self._on_search)

        # Scopes (some disabled as not-yet-supported)
        self.scope_subject = QCheckBox(self.tr("Oggetto"))
        self.scope_from = QCheckBox(self.tr("Mittente"))
        self.scope_to = QCheckBox(self.tr("Destinatari"))
        self.scope_body = QCheckBox(self.tr("Corpo"))
        self.scope_attach = QCheckBox(self.tr("Allegati"))
        for cb in (self.scope_subject, self.scope_from, self.scope_to, self.scope_body):
            cb.setChecked(True)
        self.scope_attach.setEnabled(False)
        self.scope_attach.setToolTip(self.tr("Non ancora supportato"))

        scope_box = QGroupBox(self.tr("Ricerca"), self)
        scope_layout = QHBoxLayout(scope_box)
        scope_layout.addWidget(self.query_edit, stretch=1)
        scope_layout.addWidget(self.scope_subject)
        scope_layout.addWidget(self.scope_from)
        scope_layout.addWidget(self.scope_to)
        scope_layout.addWidget(self.scope_body)
        scope_layout.addWidget(self.scope_attach)
        scope_layout.addWidget(self.run_button)
        scope_layout.addWidget(self.new_query_button)

        general_box = QGroupBox(self.tr("Generale"), self)
        general_form = QFormLayout(general_box)
        self.folder_edit = QLineEdit(general_box)
        self.from_edit = QLineEdit(general_box)
        self.to_edit = QLineEdit(general_box)
        self.date_edit = QLineEdit(general_box)
        for edit in (self.folder_edit, self.from_edit, self.to_edit, self.date_edit):
            edit.setEnabled(False)
            edit.setToolTip(self.tr("Non ancora supportato"))
        general_form.addRow(self.tr("Cartella"), self.folder_edit)
        general_form.addRow(self.tr("Da"), self.from_edit)
        general_form.addRow(self.tr("A / Cc"), self.to_edit)
        general_form.addRow(self.tr("Data"), self.date_edit)

        advanced_box = QGroupBox(self.tr("Avanzate"), self)
        advanced_form = QFormLayout(advanced_box)
        self.with_attach = QCheckBox(self.tr("Con allegati"))
        self.without_attach = QCheckBox(self.tr("Senza allegati"))
        self.size_edit = QLineEdit(advanced_box)
        self.priority_edit = QLineEdit(advanced_box)
        for w in (self.with_attach, self.without_attach, self.size_edit, self.priority_edit):
            w.setEnabled(False)
            w.setToolTip(self.tr("Non ancora supportato"))
        advanced_form.addRow(self.with_attach)
        advanced_form.addRow(self.without_attach)
        advanced_form.addRow(self.tr("Dimensione"), self.size_edit)
        advanced_form.addRow(self.tr("Priorità"), self.priority_edit)

        self.results = MessageListView()
        self.preview = MessagePreview()
        self.error_label = QLabel(self)
        self.error_label.setStyleSheet("color: #B03030;")

        self.results.message_selected.connect(self._on_message_selected)

        layout = QVBoxLayout(self)
        layout.addWidget(scope_box)
        layout.addWidget(general_box)
        layout.addWidget(advanced_box)
        layout.addWidget(self.results, stretch=1)
        layout.addWidget(self.preview, stretch=1)
        layout.addWidget(self.error_label)

    # ----- public API -----

    def run_query(self, query: str) -> None:
        self.query_edit.setText(query)
        self._on_search()

    # ----- slots -----

    def _on_new_query(self) -> None:
        self.query_edit.clear()
        self.error_label.clear()

    def _on_search(self) -> None:
        query = self.query_edit.text().strip()
        if not query:
            return
        self.error_label.clear()
        try:
            hits = self._svc.search(query)
        except Exception as exc:
            self.error_label.setText(self.tr("Errore ricerca: {err}").format(err=str(exc)))
            return
        self.results.show_search_hits(hits)

    def _on_message_selected(self, message_id: int) -> None:
        msg = self._archive.db.get_message(message_id)
        if msg is None:
            return
        raw = self._archive.blobs.read(msg["blob_path"])
        self.preview.show_message(raw)
```

- [ ] **Step 4: Run test, verify pass**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_search_page_run_query_populates_field -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/pages/search_page.py tests/unit/ui/test_pages_smoke.py
git commit -m "feat(ui/pages): SearchPage with structured form and results view"
```

---

## Task 10: ArchiveEmailPage

**Files:**
- Create: `mailstore/ui/pages/archive_email_page.py`
- Modify: `tests/unit/ui/test_pages_smoke.py`

- [ ] **Step 1: Add failing test**

Append to `tests/unit/ui/test_pages_smoke.py`:

```python
@pytest.mark.ui
def test_archive_email_page_has_provider_cards_and_profiles_table(qtbot, tmp_archive):
    from mailstore.imap.providers import PROVIDERS
    from mailstore.ui.pages.archive_email_page import ArchiveEmailPage

    page = ArchiveEmailPage(
        archive=tmp_archive.archive,
        credential_service=None,  # not invoked in smoke test
    )
    qtbot.addWidget(page)
    assert len(page.provider_cards) == len(PROVIDERS)
    assert page.profiles_table is not None
    assert page.sync_all_button is not None
```

- [ ] **Step 2: Run test, verify failure**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_archive_email_page_has_provider_cards_and_profiles_table -v`
Expected: FAIL.

- [ ] **Step 3: Create page**

Create `mailstore/ui/pages/archive_email_page.py`:

```python
"""ArchiveEmailPage: provider tiles + configured profiles table."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mailstore.imap.providers import PROVIDERS, Provider
from mailstore.services.archive_service import Archive
from mailstore.services.credential_service import CredentialService
from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard
from mailstore.ui.widgets.provider_card import ProviderCard


_PROFILE_COLUMNS = ["Nome", "Email", "Server", "Ultima sincro", "Stato", ""]


class ArchiveEmailPage(QWidget):
    accounts_changed = pyqtSignal()
    sync_all_requested = pyqtSignal()
    sync_one_requested = pyqtSignal(int)  # account_id
    account_removed = pyqtSignal(int)

    def __init__(
        self,
        archive: Archive,
        credential_service: CredentialService | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._archive = archive
        self._credential_service = credential_service
        self.provider_cards: list[ProviderCard] = []

        layout = QVBoxLayout(self)
        layout.addWidget(self._build_provider_group())
        layout.addLayout(self._build_action_row())
        layout.addWidget(self._build_profiles_group(), stretch=1)

        self.refresh_profiles_table()

    # ----- builders -----

    def _build_provider_group(self) -> QWidget:
        box = QGroupBox(self.tr("Aggiungi nuovo archivio email"), self)
        grid = QGridLayout(box)
        per_row = 4
        for i, provider in enumerate(PROVIDERS):
            card = ProviderCard(provider)
            card.provider_clicked.connect(self._on_provider_clicked)
            grid.addWidget(card, i // per_row, i % per_row)
            self.provider_cards.append(card)
        return box

    def _build_action_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.sync_all_button = QPushButton(self.tr("Sincronizza tutti gli account"), self)
        self.sync_all_button.clicked.connect(self.sync_all_requested.emit)
        row.addStretch(1)
        row.addWidget(self.sync_all_button)
        return row

    def _build_profiles_group(self) -> QWidget:
        box = QGroupBox(self.tr("Profili configurati"), self)
        layout = QVBoxLayout(box)
        self.profiles_table = QTableWidget(0, len(_PROFILE_COLUMNS), box)
        self.profiles_table.setHorizontalHeaderLabels([self.tr(c) for c in _PROFILE_COLUMNS])
        header = self.profiles_table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.profiles_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.profiles_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.profiles_table)
        return box

    # ----- public API -----

    def refresh_profiles_table(self) -> None:
        self.profiles_table.setRowCount(0)
        try:
            accounts = list(self._archive.db.list_accounts())
        except Exception as exc:
            QMessageBox.warning(self, self.tr("Errore"), str(exc))
            return
        for row_idx, acct in enumerate(accounts):
            self.profiles_table.insertRow(row_idx)
            items = [
                str(acct["display_name"]),
                str(acct["username"]),
                f"{acct['host']}:{acct['port']}",
                str(acct["last_sync_at"] or ""),
                "",
            ]
            for col, val in enumerate(items):
                item = QTableWidgetItem(val)
                item.setData(Qt.ItemDataRole.UserRole, int(acct["id"]))
                self.profiles_table.setItem(row_idx, col, item)

            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(0, 0, 0, 0)
            sync_btn = QPushButton(self.tr("Sincronizza ora"))
            remove_btn = QPushButton(self.tr("Rimuovi"))
            account_id = int(acct["id"])
            sync_btn.clicked.connect(lambda _=False, aid=account_id: self.sync_one_requested.emit(aid))
            remove_btn.clicked.connect(lambda _=False, aid=account_id: self._on_remove(aid))
            action_layout.addWidget(sync_btn)
            action_layout.addWidget(remove_btn)
            self.profiles_table.setCellWidget(row_idx, len(_PROFILE_COLUMNS) - 1, action_widget)

    # ----- slots -----

    def _on_provider_clicked(self, provider: Provider) -> None:
        if self._credential_service is None:
            QMessageBox.warning(self, self.tr("Errore"), self.tr("Servizio credenziali non disponibile."))
            return
        dlg = BrandedAccountWizard(provider, self._archive, self._credential_service, self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            self.refresh_profiles_table()
            self.accounts_changed.emit()

    def _on_remove(self, account_id: int) -> None:
        reply = QMessageBox.question(
            self,
            self.tr("Rimuovi account"),
            self.tr("Confermi la rimozione dell'account?"),
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self._archive.db.delete_account(account_id)
            if self._credential_service is not None:
                try:
                    self._credential_service.remove_password(account_id)
                except Exception:
                    pass
        except Exception as exc:
            QMessageBox.warning(self, self.tr("Errore"), str(exc))
            return
        self.refresh_profiles_table()
        self.account_removed.emit(account_id)
        self.accounts_changed.emit()
```

- [ ] **Step 4: Run test, verify pass**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_archive_email_page_has_provider_cards_and_profiles_table -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/pages/archive_email_page.py tests/unit/ui/test_pages_smoke.py
git commit -m "feat(ui/pages): ArchiveEmailPage with provider tiles and profiles table"
```

---

## Task 11: AdminToolsPage

**Files:**
- Create: `mailstore/ui/pages/admin_tools_page.py`
- Modify: `tests/unit/ui/test_pages_smoke.py`

- [ ] **Step 1: Add failing test**

Append to `tests/unit/ui/test_pages_smoke.py`:

```python
@pytest.mark.ui
def test_admin_tools_page_integrity_check_logs(qtbot, tmp_archive):
    from mailstore.ui.pages.admin_tools_page import AdminToolsPage

    page = AdminToolsPage(
        archive=tmp_archive.archive,
        credential_service=None,
    )
    qtbot.addWidget(page)
    page.run_integrity_check()
    assert "ok" in page.log.toPlainText().lower() or "integrity" in page.log.toPlainText().lower()
```

- [ ] **Step 2: Run test, verify failure**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_admin_tools_page_integrity_check_logs -v`
Expected: FAIL.

- [ ] **Step 3: Create page**

Create `mailstore/ui/pages/admin_tools_page.py`:

```python
"""AdminToolsPage: archive stats + maintenance actions + security."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from mailstore.services.archive_service import Archive
from mailstore.services.credential_service import CredentialService
from mailstore.ui.dialogs.change_master_dialog import ChangeMasterDialog


class AdminToolsPage(QWidget):
    def __init__(
        self,
        archive: Archive,
        credential_service: CredentialService | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._archive = archive
        self._credential_service = credential_service

        layout = QVBoxLayout(self)
        layout.addWidget(self._build_archive_box())
        layout.addWidget(self._build_index_box())
        layout.addWidget(self._build_maintenance_box())
        layout.addWidget(self._build_security_box())

        self.log = QTextEdit(self)
        self.log.setReadOnly(True)
        layout.addWidget(self.log, stretch=1)

        self._populate_archive_stats()

    # ----- builders -----

    def _build_archive_box(self) -> QWidget:
        box = QGroupBox(self.tr("Archivio"), self)
        form = QFormLayout(box)
        self.path_label = QLabel("—", box)
        self.size_label = QLabel("—", box)
        self.msgs_label = QLabel("—", box)
        self.blobs_label = QLabel("—", box)
        form.addRow(self.tr("Percorso"), self.path_label)
        form.addRow(self.tr("Dimensione"), self.size_label)
        form.addRow(self.tr("Messaggi"), self.msgs_label)
        form.addRow(self.tr("Blob"), self.blobs_label)
        return box

    def _build_index_box(self) -> QWidget:
        box = QGroupBox(self.tr("Indice ricerca"), self)
        layout = QHBoxLayout(box)
        self.fts_status_label = QLabel(self.tr("Stato: OK"), box)
        self.rebuild_index_btn = QPushButton(self.tr("Ricostruisci indice"), box)
        self.rebuild_index_btn.clicked.connect(self._on_rebuild_index)
        layout.addWidget(self.fts_status_label)
        layout.addStretch(1)
        layout.addWidget(self.rebuild_index_btn)
        return box

    def _build_maintenance_box(self) -> QWidget:
        box = QGroupBox(self.tr("Manutenzione"), self)
        layout = QHBoxLayout(box)
        self.integrity_btn = QPushButton(self.tr("Verifica integrità DB"), box)
        self.vacuum_btn = QPushButton(self.tr("Compatta archivio"), box)
        self.integrity_btn.clicked.connect(self.run_integrity_check)
        self.vacuum_btn.clicked.connect(self._on_vacuum)
        layout.addWidget(self.integrity_btn)
        layout.addWidget(self.vacuum_btn)
        layout.addStretch(1)
        return box

    def _build_security_box(self) -> QWidget:
        box = QGroupBox(self.tr("Sicurezza"), self)
        layout = QHBoxLayout(box)
        self.change_master_btn = QPushButton(self.tr("Cambia master password"), box)
        self.change_master_btn.clicked.connect(self._on_change_master)
        layout.addWidget(self.change_master_btn)
        layout.addStretch(1)
        return box

    # ----- public API -----

    def run_integrity_check(self) -> None:
        try:
            row = self._archive.db.conn.execute("PRAGMA integrity_check").fetchone()
            result = row[0] if row is not None else "(no result)"
            self.log.append(self.tr("Integrity check: ") + str(result))
        except Exception as exc:
            self.log.append(self.tr("Errore integrity check: ") + str(exc))

    # ----- slots -----

    def _populate_archive_stats(self) -> None:
        try:
            self.path_label.setText(str(self._archive.root))
            msg_row = self._archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()
            self.msgs_label.setText(str(int(msg_row[0])) if msg_row else "0")
        except Exception as exc:
            self.log.append(self.tr("Errore stats: ") + str(exc))

    def _on_rebuild_index(self) -> None:
        self.log.append(self.tr("Ricostruzione indice non ancora supportata."))

    def _on_vacuum(self) -> None:
        try:
            self._archive.db.conn.execute("VACUUM")
            self.log.append(self.tr("VACUUM completato."))
        except Exception as exc:
            self.log.append(self.tr("Errore VACUUM: ") + str(exc))

    def _on_change_master(self) -> None:
        if self._credential_service is None:
            self.log.append(self.tr("Servizio credenziali non disponibile."))
            return
        dlg = ChangeMasterDialog(self._credential_service, self)
        dlg.exec()
```

- [ ] **Step 4: Run test, verify pass**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_admin_tools_page_integrity_check_logs -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/pages/admin_tools_page.py tests/unit/ui/test_pages_smoke.py
git commit -m "feat(ui/pages): AdminToolsPage with stats and maintenance actions"
```

---

## Task 12: AboutPage (and remove old AboutDialog)

**Files:**
- Create: `mailstore/ui/pages/about_page.py`
- Delete: `mailstore/ui/dialogs/about_dialog.py`
- Modify: `tests/unit/ui/test_pages_smoke.py`

- [ ] **Step 1: Add failing test**

Append to `tests/unit/ui/test_pages_smoke.py`:

```python
@pytest.mark.ui
def test_about_page_displays_version(qtbot, tmp_path):
    from mailstore import __version__ as app_version
    from mailstore.ui.pages.about_page import AboutPage

    page = AboutPage(data_dir=tmp_path)
    qtbot.addWidget(page)
    assert app_version in page.version_label.text()
```

- [ ] **Step 2: Run test, verify failure**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_about_page_displays_version -v`
Expected: FAIL.

- [ ] **Step 3: Create page**

Create `mailstore/ui/pages/about_page.py`:

```python
"""AboutPage: version, paths, credits, links."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFormLayout, QLabel, QVBoxLayout, QWidget

from mailstore import __version__ as app_version


class AboutPage(QWidget):
    def __init__(self, data_dir: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        title = QLabel("<h1>MailStore Linux</h1>", self)
        title.setTextFormat(Qt.TextFormat.RichText)

        self.version_label = QLabel(self.tr("Versione: ") + app_version, self)

        form = QFormLayout()
        form.addRow(self.tr("Dati"), QLabel(str(data_dir)))
        form.addRow(
            self.tr("Documenti"),
            QLabel("GUIDA.md · README.md · docs/"),
        )

        credits = QLabel(
            self.tr("Sviluppato come alternativa libera a MailStore Home."),
            self,
        )
        credits.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(self.version_label)
        layout.addLayout(form)
        layout.addWidget(credits)
        layout.addStretch(1)
```

- [ ] **Step 4: Delete old dialog**

```bash
rm mailstore/ui/dialogs/about_dialog.py
```

- [ ] **Step 5: Run test, verify pass**

Run: `pytest tests/unit/ui/test_pages_smoke.py::test_about_page_displays_version -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add mailstore/ui/pages/about_page.py tests/unit/ui/test_pages_smoke.py
git add -u mailstore/ui/dialogs/about_dialog.py
git commit -m "feat(ui/pages): AboutPage replaces legacy AboutDialog"
```

---

## Task 13: Rewrite `main_window.py` as shell

**Files:**
- Rewrite: `mailstore/ui/main_window.py`
- Delete: `mailstore/ui/dialogs/account_wizard.py`
- Create: `tests/integration/test_main_window_shell.py`

- [ ] **Step 1: Write the failing integration test**

Create `tests/integration/test_main_window_shell.py`:

```python
"""Integration tests for MainWindow shell (navigator + stack)."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_main_window_shell_boots_and_shows_start_page(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow
    from mailstore.ui.pages.start_page import StartPage

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir / "vault.bin")
    creds.set_master_password("unittest123")
    archive_svc = ArchiveService(data_dir)

    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)
    win.show()

    assert isinstance(win.stack.currentWidget(), StartPage)


@pytest.mark.ui
def test_main_window_navigator_switches_pages(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow
    from mailstore.ui.pages.about_page import AboutPage
    from mailstore.ui.pages.admin_tools_page import AdminToolsPage
    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage
    from mailstore.ui.pages.archive_email_page import ArchiveEmailPage
    from mailstore.ui.pages.search_page import SearchPage
    from mailstore.ui.pages.start_page import StartPage

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir / "vault.bin")
    creds.set_master_password("unittest123")
    archive_svc = ArchiveService(data_dir)
    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)
    win.show()

    expectations = {
        "start": StartPage,
        "browser": ArchiveBrowserPage,
        "search": SearchPage,
        "archive_email": ArchiveEmailPage,
        "admin": AdminToolsPage,
        "about": AboutPage,
    }
    for page_id, cls in expectations.items():
        win.navigate(page_id, {})
        assert isinstance(win.stack.currentWidget(), cls), f"page_id={page_id}"
```

- [ ] **Step 2: Run test, verify failure**

Run: `pytest tests/integration/test_main_window_shell.py -v`
Expected: FAIL — `navigate` / `stack` attributes not present on current MainWindow.

- [ ] **Step 3: Rewrite `main_window.py`**

Replace the entire content of `mailstore/ui/main_window.py` with:

```python
"""Main window: navigator + stacked pages shell."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtGui import QAction, QKeySequence
from PyQt6.QtWidgets import (
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStackedWidget,
    QWidget,
)

from mailstore.search.fts_index import FtsIndex
from mailstore.services.archive_service import Archive, ArchiveService
from mailstore.services.credential_service import CredentialService
from mailstore.services.search_service import SearchService
from mailstore.ui.dialogs.sync_progress_dialog import SyncProgressDialog
from mailstore.ui.navigator.navigator_widget import NavigatorWidget
from mailstore.ui.pages.about_page import AboutPage
from mailstore.ui.pages.admin_tools_page import AdminToolsPage
from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage
from mailstore.ui.pages.archive_email_page import ArchiveEmailPage
from mailstore.ui.pages.search_page import SearchPage
from mailstore.ui.pages.start_page import StartPage


_DEFAULT_ARCHIVE_NAME = "default"


class MainWindow(QMainWindow):
    def __init__(
        self,
        data_dir: Path,
        archive_service: ArchiveService,
        credential_service: CredentialService,
    ) -> None:
        super().__init__()
        self.setWindowTitle(self.tr("MailStore Linux"))
        self.resize(1200, 780)

        self.data_dir = data_dir
        self.archive_service = archive_service
        self.credential_service = credential_service
        self.current_archive: Archive | None = None

        self._open_or_create_default_archive()

        self._build_menu()
        self._build_central()
        self.statusBar().showMessage(self.tr("Pronto"))

        self.navigate("start", {})

    # ----- setup -----

    def _open_or_create_default_archive(self) -> None:
        try:
            self.current_archive = self.archive_service.open(_DEFAULT_ARCHIVE_NAME)
        except Exception:
            self.current_archive = self.archive_service.create(_DEFAULT_ARCHIVE_NAME)

    def _build_menu(self) -> None:
        bar = self.menuBar()
        file_menu = bar.addMenu(self.tr("&File"))
        quit_act = QAction(self.tr("&Esci"), self)
        quit_act.setShortcut(QKeySequence("Ctrl+Q"))
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

        help_menu = bar.addMenu(self.tr("&Aiuto"))
        about_act = QAction(self.tr("&Informazioni"), self)
        about_act.triggered.connect(lambda: self.navigate("about", {}))
        help_menu.addAction(about_act)

    def _build_central(self) -> None:
        archive = self.current_archive
        assert archive is not None

        fts = FtsIndex(archive.db.conn)
        search_service = SearchService(archive.db, fts)

        self.navigator = NavigatorWidget(self)
        self.navigator.populate(archive)
        self.navigator.navigation_requested.connect(self._on_navigation_requested)

        self.stack = QStackedWidget(self)

        self._pages: dict[str, QWidget] = {}

        start = StartPage(self.data_dir, archive)
        start.navigate_to.connect(lambda pid: self.navigate(pid, {}))
        self._pages["start"] = start

        browser = ArchiveBrowserPage(archive)
        self._pages["browser"] = browser

        search = SearchPage(archive, search_service)
        self._pages["search"] = search

        archive_email = ArchiveEmailPage(archive, self.credential_service)
        archive_email.accounts_changed.connect(self._on_accounts_changed)
        archive_email.sync_all_requested.connect(self._on_sync_all)
        archive_email.sync_one_requested.connect(self._on_sync_one)
        self._pages["archive_email"] = archive_email

        admin = AdminToolsPage(archive, self.credential_service)
        self._pages["admin"] = admin

        about = AboutPage(self.data_dir)
        self._pages["about"] = about

        for page in self._pages.values():
            self.stack.addWidget(page)

        splitter = QSplitter(self)
        splitter.addWidget(self.navigator)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([240, 960])
        self.setCentralWidget(splitter)

    # ----- navigation dispatcher -----

    def navigate(self, page_id: str, context: dict) -> None:
        page = self._pages.get(page_id)
        if page is None:
            return
        if self.stack.currentWidget() is not page:
            self.stack.setCurrentWidget(page)
        if page_id == "browser" and "account_id" in context and "folder_id" in context:
            browser = self._pages["browser"]
            assert isinstance(browser, ArchiveBrowserPage)
            browser.show_folder(int(context["account_id"]), int(context["folder_id"]))
        elif page_id == "search" and "query" in context:
            search = self._pages["search"]
            assert isinstance(search, SearchPage)
            search.run_query(str(context["query"]))

    def _on_navigation_requested(self, page_id: str, context: dict) -> None:
        self.navigate(page_id, context)

    # ----- callbacks -----

    def _on_accounts_changed(self) -> None:
        self.navigator.refresh_archive_subtree(self.current_archive)
        browser = self._pages.get("browser")
        if isinstance(browser, ArchiveBrowserPage):
            browser.refresh(self.current_archive)

    def _on_sync_all(self) -> None:
        if self.current_archive is None:
            return
        dlg = SyncProgressDialog(
            archive=self.current_archive,
            credential_service=self.credential_service,
            account_ids=None,
            parent=self,
        )
        dlg.exec()
        self._on_accounts_changed()

    def _on_sync_one(self, account_id: int) -> None:
        if self.current_archive is None:
            return
        dlg = SyncProgressDialog(
            archive=self.current_archive,
            credential_service=self.credential_service,
            account_ids=[account_id],
            parent=self,
        )
        dlg.exec()
        self._on_accounts_changed()
```

- [ ] **Step 4: Delete old wizard**

```bash
rm mailstore/ui/dialogs/account_wizard.py
```

- [ ] **Step 5: Run new integration tests**

Run: `pytest tests/integration/test_main_window_shell.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add mailstore/ui/main_window.py tests/integration/test_main_window_shell.py
git add -u mailstore/ui/dialogs/account_wizard.py
git commit -m "refactor(ui): rewrite MainWindow as navigator+stack shell"
```

---

## Task 14: Update legacy UI test + full-suite green

**Files:**
- Modify: `tests/ui/test_main_window.py`

- [ ] **Step 1: Read current test**

Run: open `tests/ui/test_main_window.py` and confirm it references the legacy toolbar / tree layout. It should be rewritten to assert the new shell surface only.

- [ ] **Step 2: Rewrite the test**

Replace the content of `tests/ui/test_main_window.py` with:

```python
"""Smoke test for the rewritten MainWindow shell."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_main_window_opens(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow
    from mailstore.ui.pages.start_page import StartPage

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir / "vault.bin")
    creds.set_master_password("unittest123")
    archive_svc = ArchiveService(data_dir)

    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)
    win.show()

    assert win.current_archive is not None
    assert isinstance(win.stack.currentWidget(), StartPage)
    assert win.navigator is not None
```

- [ ] **Step 3: Run the full suite**

Run: `pytest -q`
Expected: PASS across unit, integration, UI tests.

- [ ] **Step 4: Commit**

```bash
git add tests/ui/test_main_window.py
git commit -m "test(ui): update main_window test for new shell surface"
```

---

## Task 15: Verification pass

- [ ] **Step 1: Ruff + mypy (if configured)**

Run:
```bash
ruff check mailstore tests
mypy mailstore
```
Expected: no new errors introduced by the refactor. Fix any new diagnostics inline before shipping.

- [ ] **Step 2: Full suite one more time**

Run: `pytest -q`
Expected: PASS.

- [ ] **Step 3: Manual smoke run**

Run:
```bash
python -m mailstore
```
Expected: app launches, master-password prompt, then the new shell with Start Page selected. Click each navigator entry; add an account via a provider tile → BrandedAccountWizard; run "Sincronizza tutti gli account". Quit via File → Esci.

- [ ] **Step 4: If manual smoke reveals regressions, file follow-up tasks**

Do not hot-patch without a failing test first — extend the failing test set, then fix. Commit separately.

---

## Spec coverage check

| Spec section | Task |
|---|---|
| Goal 1 — align with MailStore Home v10 | 3, 4, 13 |
| Goal 2 — preserve archive/IMAP/search/master/add/remove | 8, 9, 10, 11, 13 |
| Goal 3 — decomposed page widgets | 7–12 |
| Goal 4 — hide unimplemented feature entries | 3 (navigator only has implemented entries) |
| Minimal menubar (File → Esci, Aiuto → Informazioni) | 13 |
| Provider tile page + branded dialog | 5, 6, 10 |
| Start Page quick access + dashboard | 7 |
| Unified QTreeView navigator | 3, 4 |
| `navigation_requested(page_id, context)` contract | 4, 13 |
| Per-page isolation principle | 7–12 |
| Quick search from navigator box | 4, 13 |
| `build_account_subtree` extracted helper | 3 |
| NavigatorModel roles (`ROLE_KIND/PAGE/ACCOUNT_ID/FOLDER_ID`) | 3 |
| `Provider.brand_color` field | 1 |
| Folder-tree rename | 2 |
| Error handling per page | 9, 10, 11 |
| Tests: `test_navigator_model.py` | 3, 4 |
| Tests: `test_main_window_shell.py` | 13 |
| Tests: `test_branded_wizard.py` | 6 |
| Tests: `test_pages_smoke.py` | 5, 7, 8, 9, 10, 11, 12 |
| Remove `account_wizard.py`, `about_dialog.py` | 12, 13 |
| Deferred: real provider icons (fallback in place) | 5 |
| Deferred: OAuth flows | n/a (out of scope) |
| Deferred: search scopes | 9 (disabled with tooltip) |
