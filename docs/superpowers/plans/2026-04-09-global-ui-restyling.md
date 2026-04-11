# Global UI Restyling Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle the entire MailStore Linux UI with a compact/professional look, dual theme support (light/dark), real provider logos, and styled action buttons.

**Architecture:** Two centralized QSS files (light.qss, dark.qss) applied via a ThemeManager singleton. Theme preference persisted in a SQLite `settings` table via a new migration. Inline stylesheets removed from all widgets and replaced by QSS selectors. Provider logos added as PNG assets.

**Tech Stack:** PyQt6, QSS, SQLite, Python 3.12

---

## File Structure

### New Files
| File | Responsibility |
|------|---------------|
| `mailstore/ui/themes/light.qss` | Light theme QSS stylesheet |
| `mailstore/ui/themes/dark.qss` | Dark theme QSS stylesheet |
| `mailstore/ui/themes/__init__.py` | Empty package init |
| `mailstore/ui/theme_manager.py` | Load/apply/toggle/persist theme |
| `mailstore/storage/migrations/002_settings.sql` | Add `settings` table for theme pref |
| `mailstore/ui/assets/providers/tiscali.png` | Tiscali logo 64x64 |
| `mailstore/ui/assets/providers/libero.png` | Libero logo 64x64 |
| `mailstore/ui/assets/providers/virgilio.png` | Virgilio logo 64x64 |
| `mailstore/ui/assets/providers/alice.png` | Alice/TIM logo 64x64 |
| `mailstore/ui/assets/providers/outlook.png` | Outlook logo 64x64 |
| `mailstore/ui/assets/providers/yahoo.png` | Yahoo logo 64x64 |
| `mailstore/ui/assets/providers/gmail.png` | Gmail logo 64x64 |
| `mailstore/ui/assets/providers/generic_imap.png` | Generic IMAP icon 64x64 |
| `tests/unit/test_theme_manager.py` | Tests for ThemeManager |

### Modified Files
| File | Changes |
|------|---------|
| `mailstore/storage/database.py` | Add `get_setting()`/`set_setting()` methods |
| `mailstore/app.py` | Init ThemeManager before showing window |
| `mailstore/ui/main_window.py` | Add theme toggle menu item, pass db to ThemeManager |
| `mailstore/imap/providers.py` | Populate `brand_color` for all providers |
| `mailstore/ui/widgets/provider_card.py` | Use brand_color for accent, adjust sizing |
| `mailstore/ui/pages/archive_email_page.py` | Add icons to action buttons, format last_sync_at dates |
| `mailstore/ui/pages/search_page.py` | Remove inline `color: red` stylesheet |
| `mailstore/ui/widgets/message_preview.py` | Remove inline stylesheet, use objectName |
| `mailstore/ui/dialogs/branded_account_wizard.py` | Remove inline stylesheets for title/status |
| `mailstore/ui/dialogs/unlock_dialog.py` | Remove inline stylesheet |

---

### Task 1: Settings table migration + Database helpers

**Files:**
- Create: `mailstore/storage/migrations/002_settings.sql`
- Modify: `mailstore/storage/database.py:50+`
- Test: `tests/unit/test_database_settings.py`

- [ ] **Step 1: Write failing test for get_setting/set_setting**

```python
# tests/unit/test_database_settings.py
"""Tests for Database.get_setting / set_setting."""

import sqlite3
import pytest
from mailstore.storage.database import Database


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "test.db"
    return Database.open(path)


def test_get_setting_returns_none_for_missing_key(db):
    assert db.get_setting("nonexistent") is None


def test_get_setting_returns_default_for_missing_key(db):
    assert db.get_setting("nonexistent", "fallback") == "fallback"


def test_set_and_get_setting(db):
    db.set_setting("theme", "dark")
    assert db.get_setting("theme") == "dark"


def test_set_setting_overwrites(db):
    db.set_setting("theme", "dark")
    db.set_setting("theme", "light")
    assert db.get_setting("theme") == "light"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/test_database_settings.py -v`
Expected: FAIL — `AttributeError: 'Database' object has no attribute 'get_setting'`

- [ ] **Step 3: Create the settings migration**

```sql
-- mailstore/storage/migrations/002_settings.sql
-- Schema version 2: application settings (key-value store).

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

INSERT OR IGNORE INTO schema_version(version, applied_at)
VALUES (2, strftime('%s', 'now'));
```

- [ ] **Step 4: Add get_setting/set_setting to Database**

Add to `mailstore/storage/database.py` after the `close()` method (around line 53):

```python
def get_setting(self, key: str, default: str | None = None) -> str | None:
    """Return a setting value, or *default* if the key doesn't exist."""
    row = self.conn.execute(
        "SELECT value FROM settings WHERE key = ?", (key,)
    ).fetchone()
    return row["value"] if row is not None else default

def set_setting(self, key: str, value: str) -> None:
    """Insert or update a setting."""
    self.conn.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_database_settings.py -v`
Expected: All 4 PASS

- [ ] **Step 6: Commit**

```bash
git add mailstore/storage/migrations/002_settings.sql mailstore/storage/database.py tests/unit/test_database_settings.py
git commit -m "feat(storage): add settings table and get/set helpers"
```

---

### Task 2: Dark theme QSS

**Files:**
- Create: `mailstore/ui/themes/__init__.py`
- Create: `mailstore/ui/themes/dark.qss`

- [ ] **Step 1: Create themes package**

```python
# mailstore/ui/themes/__init__.py
```

(Empty file — just makes it a package.)

- [ ] **Step 2: Write dark.qss**

```css
/* mailstore/ui/themes/dark.qss — Compact Professional Dark Theme */

/* === Base === */
QMainWindow, QDialog, QWidget {
    background-color: #22223a;
    color: #e0e0e0;
    font-size: 13px;
}

/* === Menu Bar === */
QMenuBar {
    background-color: #1e1e32;
    border-bottom: 1px solid #333;
    padding: 2px;
}
QMenuBar::item {
    padding: 4px 10px;
    color: #ccc;
    background: transparent;
}
QMenuBar::item:selected {
    background: #2a2a3e;
    color: #e0e0e0;
}
QMenu {
    background-color: #1e1e32;
    border: 1px solid #444;
    padding: 4px 0;
}
QMenu::item {
    padding: 5px 24px;
    color: #ccc;
}
QMenu::item:selected {
    background: #3a6bc5;
    color: #fff;
}
QMenu::separator {
    height: 1px;
    background: #444;
    margin: 4px 8px;
}

/* === Status Bar === */
QStatusBar {
    background-color: #1a1a2e;
    border-top: 1px solid #333;
    color: #888;
    font-size: 11px;
    padding: 2px 8px;
}

/* === Splitter === */
QSplitter::handle {
    background: #333;
    width: 1px;
}

/* === Navigator (sidebar) === */
NavigatorWidget {
    background-color: #1e1e32;
}
NavigatorWidget QLineEdit {
    background-color: #2a2a3e;
    border: 1px solid #444;
    border-radius: 3px;
    padding: 5px 8px;
    color: #ccc;
    font-size: 12px;
}
NavigatorWidget QLineEdit:focus {
    border-color: #3a6bc5;
}
NavigatorWidget QTreeView {
    background-color: #1e1e32;
    border: none;
    outline: none;
    font-size: 13px;
}
NavigatorWidget QTreeView::item {
    padding: 4px 2px;
    color: #bbb;
}
NavigatorWidget QTreeView::item:hover {
    background: #2a2a3e;
}
NavigatorWidget QTreeView::item:selected {
    background: #3a6bc5;
    color: #fff;
}

/* === Group Boxes === */
QGroupBox {
    font-size: 12px;
    font-weight: 600;
    color: #a0c4ff;
    border: 1px solid #333;
    border-radius: 4px;
    margin-top: 14px;
    padding: 12px 8px 8px 8px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
    color: #a0c4ff;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* === Tables (QTableWidget, QTableView) === */
QTableWidget, QTableView {
    background-color: #22223a;
    alternate-background-color: #262640;
    gridline-color: #2a2a3e;
    border: none;
    font-size: 12px;
    selection-background-color: #3a6bc5;
    selection-color: #fff;
}
QHeaderView::section {
    background-color: #1e1e32;
    color: #888;
    font-size: 11px;
    font-weight: 600;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #333;
    text-transform: uppercase;
    letter-spacing: 0.3px;
}
QTableWidget::item, QTableView::item {
    padding: 6px 8px;
    border-bottom: 1px solid #2a2a3e;
}
QTableWidget::item:hover, QTableView::item:hover {
    background-color: #2a2a3e;
}

/* === Buttons === */
QPushButton {
    background-color: #2a2a3e;
    color: #ccc;
    border: 1px solid #444;
    border-radius: 3px;
    padding: 5px 14px;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #333355;
    border-color: #555;
}
QPushButton:pressed {
    background-color: #1e1e32;
}
QPushButton:disabled {
    color: #555;
    background-color: #22223a;
    border-color: #333;
}
QPushButton[cssClass="primary"] {
    background-color: #3a6bc5;
    color: #fff;
    border: 1px solid #3a6bc5;
}
QPushButton[cssClass="primary"]:hover {
    background-color: #4a7bd5;
    border-color: #4a7bd5;
}
QPushButton[cssClass="danger"] {
    background-color: transparent;
    color: #e74c3c;
    border: 1px solid #e74c3c;
}
QPushButton[cssClass="danger"]:hover {
    background-color: #e74c3c;
    color: #fff;
}

/* === Tool Buttons (provider cards, start page tiles) === */
QToolButton {
    background-color: #2a2a3e;
    border: 1px solid #3a3a50;
    border-radius: 4px;
    padding: 10px 8px;
    color: #ccc;
    font-size: 11px;
}
QToolButton:hover {
    border-color: #3a6bc5;
    background-color: #2e2e48;
}
QToolButton:pressed {
    background-color: #1e1e32;
}

/* === Line Edits === */
QLineEdit {
    background-color: #2a2a3e;
    border: 1px solid #444;
    border-radius: 3px;
    padding: 5px 8px;
    color: #ccc;
    font-size: 13px;
}
QLineEdit:focus {
    border-color: #3a6bc5;
}
QLineEdit:disabled {
    background-color: #1e1e32;
    color: #555;
}

/* === Spin Boxes === */
QSpinBox {
    background-color: #2a2a3e;
    border: 1px solid #444;
    border-radius: 3px;
    padding: 4px 8px;
    color: #ccc;
}

/* === Combo Boxes === */
QComboBox {
    background-color: #2a2a3e;
    border: 1px solid #444;
    border-radius: 3px;
    padding: 4px 8px;
    color: #ccc;
}
QComboBox QAbstractItemView {
    background-color: #1e1e32;
    border: 1px solid #444;
    color: #ccc;
    selection-background-color: #3a6bc5;
}

/* === Check Boxes === */
QCheckBox {
    color: #ccc;
    spacing: 6px;
}
QCheckBox:disabled {
    color: #555;
}

/* === Labels === */
QLabel {
    color: #e0e0e0;
}
QLabel[cssClass="error"] {
    color: #e74c3c;
    padding: 4px;
}
QLabel[cssClass="sectionTitle"] {
    color: #a0c4ff;
    font-size: 13px;
    font-weight: 600;
}

/* === Text Edit (log views) === */
QTextEdit {
    background-color: #1a1a2e;
    border: 1px solid #333;
    border-radius: 3px;
    color: #ccc;
    font-family: monospace;
    font-size: 12px;
    padding: 4px;
}

/* === Progress Bar === */
QProgressBar {
    background-color: #2a2a3e;
    border: 1px solid #333;
    border-radius: 3px;
    text-align: center;
    color: #ccc;
    height: 18px;
    font-size: 11px;
}
QProgressBar::chunk {
    background-color: #3a6bc5;
    border-radius: 2px;
}

/* === Scroll Bars === */
QScrollBar:vertical {
    background: #1e1e32;
    width: 10px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #444;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #555;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: #1e1e32;
    height: 10px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background: #444;
    border-radius: 4px;
    min-width: 20px;
}
QScrollBar::handle:horizontal:hover {
    background: #555;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

/* === Tab Widget === */
QTabWidget::pane {
    border: 1px solid #333;
    background: #22223a;
}
QTabBar::tab {
    background: #1e1e32;
    color: #888;
    padding: 6px 16px;
    border: 1px solid #333;
    border-bottom: none;
}
QTabBar::tab:selected {
    background: #22223a;
    color: #e0e0e0;
}

/* === Date Edit === */
QDateEdit {
    background-color: #2a2a3e;
    border: 1px solid #444;
    border-radius: 3px;
    padding: 4px 8px;
    color: #ccc;
}

/* === Form layout labels === */
QFormLayout QLabel {
    color: #bbb;
}

/* === Message Preview header === */
QLabel#messageHeaders {
    font-family: monospace;
    padding: 8px;
    background-color: #1e1e32;
    border: 1px solid #333;
    border-radius: 3px;
}

/* === List Widget (attachments) === */
QListWidget {
    background-color: #2a2a3e;
    border: 1px solid #333;
    color: #ccc;
    font-size: 12px;
}
QListWidget::item:hover {
    background-color: #333355;
}
QListWidget::item:selected {
    background-color: #3a6bc5;
    color: #fff;
}

/* === Text Browser === */
QTextBrowser {
    background-color: #22223a;
    border: 1px solid #333;
    color: #e0e0e0;
}
```

- [ ] **Step 3: Commit**

```bash
git add mailstore/ui/themes/__init__.py mailstore/ui/themes/dark.qss
git commit -m "feat(ui): add dark theme QSS stylesheet"
```

---

### Task 3: Light theme QSS

**Files:**
- Create: `mailstore/ui/themes/light.qss`

- [ ] **Step 1: Write light.qss**

```css
/* mailstore/ui/themes/light.qss — Compact Professional Light Theme */

/* === Base === */
QMainWindow, QDialog, QWidget {
    background-color: #f5f5f5;
    color: #333;
    font-size: 13px;
}

/* === Menu Bar === */
QMenuBar {
    background-color: #e8e8e8;
    border-bottom: 1px solid #ccc;
    padding: 2px;
}
QMenuBar::item {
    padding: 4px 10px;
    color: #555;
    background: transparent;
}
QMenuBar::item:selected {
    background: #ddd;
    color: #333;
}
QMenu {
    background-color: #fff;
    border: 1px solid #ccc;
    padding: 4px 0;
}
QMenu::item {
    padding: 5px 24px;
    color: #333;
}
QMenu::item:selected {
    background: #3a6bc5;
    color: #fff;
}
QMenu::separator {
    height: 1px;
    background: #ddd;
    margin: 4px 8px;
}

/* === Status Bar === */
QStatusBar {
    background-color: #e8e8e8;
    border-top: 1px solid #ccc;
    color: #888;
    font-size: 11px;
    padding: 2px 8px;
}

/* === Splitter === */
QSplitter::handle {
    background: #ccc;
    width: 1px;
}

/* === Navigator (sidebar) === */
NavigatorWidget {
    background-color: #eaeaea;
}
NavigatorWidget QLineEdit {
    background-color: #fff;
    border: 1px solid #bbb;
    border-radius: 3px;
    padding: 5px 8px;
    color: #333;
    font-size: 12px;
}
NavigatorWidget QLineEdit:focus {
    border-color: #3a6bc5;
}
NavigatorWidget QTreeView {
    background-color: #eaeaea;
    border: none;
    outline: none;
    font-size: 13px;
}
NavigatorWidget QTreeView::item {
    padding: 4px 2px;
    color: #444;
}
NavigatorWidget QTreeView::item:hover {
    background: #ddd;
}
NavigatorWidget QTreeView::item:selected {
    background: #3a6bc5;
    color: #fff;
}

/* === Group Boxes === */
QGroupBox {
    font-size: 12px;
    font-weight: 600;
    color: #3a6bc5;
    border: 1px solid #ccc;
    border-radius: 4px;
    margin-top: 14px;
    padding: 12px 8px 8px 8px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
    color: #3a6bc5;
}

/* === Tables === */
QTableWidget, QTableView {
    background-color: #fff;
    alternate-background-color: #f9f9f9;
    gridline-color: #eee;
    border: none;
    font-size: 12px;
    selection-background-color: #3a6bc5;
    selection-color: #fff;
}
QHeaderView::section {
    background-color: #e8e8e8;
    color: #666;
    font-size: 11px;
    font-weight: 600;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #ccc;
}
QTableWidget::item, QTableView::item {
    padding: 6px 8px;
    border-bottom: 1px solid #eee;
}
QTableWidget::item:hover, QTableView::item:hover {
    background-color: #f0f4ff;
}

/* === Buttons === */
QPushButton {
    background-color: #fff;
    color: #333;
    border: 1px solid #bbb;
    border-radius: 3px;
    padding: 5px 14px;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #f0f4ff;
    border-color: #999;
}
QPushButton:pressed {
    background-color: #e0e0e0;
}
QPushButton:disabled {
    color: #aaa;
    background-color: #f0f0f0;
    border-color: #ddd;
}
QPushButton[cssClass="primary"] {
    background-color: #3a6bc5;
    color: #fff;
    border: 1px solid #3a6bc5;
}
QPushButton[cssClass="primary"]:hover {
    background-color: #4a7bd5;
    border-color: #4a7bd5;
}
QPushButton[cssClass="danger"] {
    background-color: transparent;
    color: #c0392b;
    border: 1px solid #c0392b;
}
QPushButton[cssClass="danger"]:hover {
    background-color: #c0392b;
    color: #fff;
}

/* === Tool Buttons === */
QToolButton {
    background-color: #fff;
    border: 1px solid #ddd;
    border-radius: 4px;
    padding: 10px 8px;
    color: #444;
    font-size: 11px;
}
QToolButton:hover {
    border-color: #3a6bc5;
    background-color: #f0f4ff;
}
QToolButton:pressed {
    background-color: #e0e0e0;
}

/* === Line Edits === */
QLineEdit {
    background-color: #fff;
    border: 1px solid #bbb;
    border-radius: 3px;
    padding: 5px 8px;
    color: #333;
    font-size: 13px;
}
QLineEdit:focus {
    border-color: #3a6bc5;
}
QLineEdit:disabled {
    background-color: #f0f0f0;
    color: #aaa;
}

/* === Spin Boxes === */
QSpinBox {
    background-color: #fff;
    border: 1px solid #bbb;
    border-radius: 3px;
    padding: 4px 8px;
    color: #333;
}

/* === Combo Boxes === */
QComboBox {
    background-color: #fff;
    border: 1px solid #bbb;
    border-radius: 3px;
    padding: 4px 8px;
    color: #333;
}
QComboBox QAbstractItemView {
    background-color: #fff;
    border: 1px solid #ccc;
    color: #333;
    selection-background-color: #3a6bc5;
}

/* === Check Boxes === */
QCheckBox {
    color: #333;
    spacing: 6px;
}
QCheckBox:disabled {
    color: #aaa;
}

/* === Labels === */
QLabel {
    color: #333;
}
QLabel[cssClass="error"] {
    color: #c0392b;
    padding: 4px;
}
QLabel[cssClass="sectionTitle"] {
    color: #3a6bc5;
    font-size: 13px;
    font-weight: 600;
}

/* === Text Edit === */
QTextEdit {
    background-color: #fff;
    border: 1px solid #ccc;
    border-radius: 3px;
    color: #333;
    font-family: monospace;
    font-size: 12px;
    padding: 4px;
}

/* === Progress Bar === */
QProgressBar {
    background-color: #e8e8e8;
    border: 1px solid #ccc;
    border-radius: 3px;
    text-align: center;
    color: #333;
    height: 18px;
    font-size: 11px;
}
QProgressBar::chunk {
    background-color: #3a6bc5;
    border-radius: 2px;
}

/* === Scroll Bars === */
QScrollBar:vertical {
    background: #f0f0f0;
    width: 10px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #ccc;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #aaa;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: #f0f0f0;
    height: 10px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background: #ccc;
    border-radius: 4px;
    min-width: 20px;
}
QScrollBar::handle:horizontal:hover {
    background: #aaa;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

/* === Tab Widget === */
QTabWidget::pane {
    border: 1px solid #ccc;
    background: #fff;
}
QTabBar::tab {
    background: #e8e8e8;
    color: #666;
    padding: 6px 16px;
    border: 1px solid #ccc;
    border-bottom: none;
}
QTabBar::tab:selected {
    background: #fff;
    color: #333;
}

/* === Date Edit === */
QDateEdit {
    background-color: #fff;
    border: 1px solid #bbb;
    border-radius: 3px;
    padding: 4px 8px;
    color: #333;
}

/* === Message Preview header === */
QLabel#messageHeaders {
    font-family: monospace;
    padding: 8px;
    background-color: #f4f4f4;
    border: 1px solid #ddd;
    border-radius: 3px;
}

/* === List Widget === */
QListWidget {
    background-color: #fff;
    border: 1px solid #ccc;
    color: #333;
    font-size: 12px;
}
QListWidget::item:hover {
    background-color: #f0f4ff;
}
QListWidget::item:selected {
    background-color: #3a6bc5;
    color: #fff;
}

/* === Text Browser === */
QTextBrowser {
    background-color: #fff;
    border: 1px solid #ccc;
    color: #333;
}
```

- [ ] **Step 2: Commit**

```bash
git add mailstore/ui/themes/light.qss
git commit -m "feat(ui): add light theme QSS stylesheet"
```

---

### Task 4: ThemeManager

**Files:**
- Create: `mailstore/ui/theme_manager.py`
- Test: `tests/unit/test_theme_manager.py`

- [ ] **Step 1: Write failing test for ThemeManager**

```python
# tests/unit/test_theme_manager.py
"""Tests for ThemeManager."""

from unittest.mock import MagicMock, patch
import pytest
from mailstore.ui.theme_manager import ThemeManager


@pytest.fixture()
def mock_db():
    db = MagicMock()
    db.get_setting.return_value = None
    return db


def test_default_theme_is_dark(mock_db):
    tm = ThemeManager(mock_db)
    assert tm.current_theme == "dark"


def test_loads_saved_theme(mock_db):
    mock_db.get_setting.return_value = "light"
    tm = ThemeManager(mock_db)
    assert tm.current_theme == "light"


def test_toggle_switches_dark_to_light(mock_db):
    tm = ThemeManager(mock_db)
    tm.toggle()
    assert tm.current_theme == "light"
    mock_db.set_setting.assert_called_with("ui.theme", "light")


def test_toggle_switches_light_to_dark(mock_db):
    mock_db.get_setting.return_value = "light"
    tm = ThemeManager(mock_db)
    tm.toggle()
    assert tm.current_theme == "dark"
    mock_db.set_setting.assert_called_with("ui.theme", "dark")


def test_load_qss_returns_nonempty_string(mock_db):
    tm = ThemeManager(mock_db)
    qss = tm._load_qss("dark")
    assert isinstance(qss, str)
    assert len(qss) > 100
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/unit/test_theme_manager.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'mailstore.ui.theme_manager'`

- [ ] **Step 3: Implement ThemeManager**

```python
# mailstore/ui/theme_manager.py
"""Theme manager: load, apply, toggle, and persist UI theme."""

from __future__ import annotations

from importlib import resources
from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QApplication

if TYPE_CHECKING:
    from mailstore.storage.database import Database

_SETTING_KEY = "ui.theme"
_DEFAULT_THEME = "dark"
_VALID_THEMES = ("dark", "light")


class ThemeManager(QObject):
    """Loads and applies QSS themes, persists user preference."""

    theme_changed = pyqtSignal(str)

    def __init__(self, db: Database, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._db = db
        saved = db.get_setting(_SETTING_KEY)
        self._current = saved if saved in _VALID_THEMES else _DEFAULT_THEME

    @property
    def current_theme(self) -> str:
        return self._current

    def apply(self) -> None:
        """Apply the current theme QSS to QApplication."""
        app = QApplication.instance()
        if app is None:
            return
        qss = self._load_qss(self._current)
        app.setStyleSheet(qss)

    def toggle(self) -> None:
        """Switch between dark and light, persist, and re-apply."""
        self._current = "light" if self._current == "dark" else "dark"
        self._db.set_setting(_SETTING_KEY, self._current)
        self.apply()
        self.theme_changed.emit(self._current)

    def _load_qss(self, theme: str) -> str:
        """Read QSS file from the themes package."""
        themes = resources.files("mailstore.ui.themes")
        return (themes / f"{theme}.qss").read_text(encoding="utf-8")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_theme_manager.py -v`
Expected: All 6 PASS

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/theme_manager.py tests/unit/test_theme_manager.py
git commit -m "feat(ui): add ThemeManager for loading and toggling themes"
```

---

### Task 5: Wire ThemeManager into app + MainWindow

**Files:**
- Modify: `mailstore/app.py:15-50`
- Modify: `mailstore/ui/main_window.py:31-72`

- [ ] **Step 1: Update app.py to initialize ThemeManager**

In `mailstore/app.py`, after creating the `MainWindow`, add theme initialization. The ThemeManager needs a database, which lives inside the archive. Add these changes:

After line 44 (`window = MainWindow(...)`), add:

```python
    from mailstore.ui.theme_manager import ThemeManager

    theme_mgr = ThemeManager(window.current_archive.db)
    theme_mgr.apply()
    window.set_theme_manager(theme_mgr)
```

The full `main()` function becomes:

```python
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
    elif translator.load(f":/translations/{locale[:2]}.qm"):
        app.installTranslator(translator)

    data_dir = resolve_data_dir()
    archive_service = ArchiveService(data_dir)
    credential_service = CredentialService(data_dir)

    from mailstore.ui.main_window import MainWindow

    if credential_service.is_encrypted:
        from mailstore.ui.dialogs.unlock_dialog import UnlockDialog

        unlock = UnlockDialog(credential_service)
        if not unlock.exec():
            return 0
    else:
        credential_service.load()

    window = MainWindow(
        data_dir=data_dir,
        archive_service=archive_service,
        credential_service=credential_service,
    )

    from mailstore.ui.theme_manager import ThemeManager

    theme_mgr = ThemeManager(window.current_archive.db)
    theme_mgr.apply()
    window.set_theme_manager(theme_mgr)

    window.show()
    return app.exec()
```

- [ ] **Step 2: Add theme toggle to MainWindow**

In `mailstore/ui/main_window.py`, add a `set_theme_manager` method and a menu entry.

Add this method to the `MainWindow` class (after `_build_menu`):

```python
def set_theme_manager(self, theme_mgr: ThemeManager) -> None:
    """Store the theme manager and wire up the toggle action."""
    self._theme_mgr = theme_mgr
    # Add toggle action to Help menu
    help_menu = self.menuBar().findChildren(QAction)
    # Simpler: add directly in _build_menu, but we don't have theme_mgr there yet.
    # So we add it dynamically here.
    bar = self.menuBar()
    # Find the Aiuto menu (second menu)
    help_menu = bar.actions()[-1].menu()
    if help_menu is not None:
        toggle_act = QAction(self.tr("Cambia &tema"), self)
        toggle_act.setShortcut(QKeySequence("Ctrl+T"))
        toggle_act.triggered.connect(theme_mgr.toggle)
        help_menu.addAction(toggle_act)
```

Add import at the top of `main_window.py`:

```python
from mailstore.ui.theme_manager import ThemeManager
```

- [ ] **Step 3: Run app manually to verify themes load**

Run: `python -m mailstore`
Expected: App starts with dark theme. Help > "Cambia tema" switches to light. Preference survives restart.

- [ ] **Step 4: Commit**

```bash
git add mailstore/app.py mailstore/ui/main_window.py
git commit -m "feat(ui): wire ThemeManager into app startup and menu"
```

---

### Task 6: Populate provider brand_color values

**Files:**
- Modify: `mailstore/imap/providers.py:28-103`

- [ ] **Step 1: Add brand_color to each Provider in PROVIDERS**

Update each provider entry in `mailstore/imap/providers.py` to include a `brand_color`:

```python
PROVIDERS: list[Provider] = [
    Provider(
        id="tiscali",
        display_name="Tiscali",
        imap_host="imap.tiscali.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/tiscali.md",
        brand_color="#004aad",
    ),
    Provider(
        id="libero",
        display_name="Libero Mail",
        imap_host="imapmail.libero.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/libero.md",
        brand_color="#ff6600",
    ),
    Provider(
        id="virgilio",
        display_name="Virgilio Mail",
        imap_host="in.virgilio.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/virgilio.md",
        brand_color="#e4002b",
    ),
    Provider(
        id="alice",
        display_name="Alice / TIM",
        imap_host="imap.alice.it",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/alice.md",
        brand_color="#00457c",
    ),
    Provider(
        id="outlook",
        display_name="Outlook.com / Hotmail / Live",
        imap_host="outlook.office365.com",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/outlook.md",
        brand_color="#0078d4",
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
        brand_color="#6001d2",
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
        brand_color="#ea4335",
    ),
    Provider(
        id="generic_imap",
        display_name="Altro (IMAP generico)",
        imap_host=None,
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/generic_imap.md",
        brand_color="#666666",
    ),
]
```

- [ ] **Step 2: Commit**

```bash
git add mailstore/imap/providers.py
git commit -m "feat(providers): populate brand_color for all providers"
```

---

### Task 7: Download provider logo PNGs

**Files:**
- Create: `mailstore/ui/assets/providers/tiscali.png`
- Create: `mailstore/ui/assets/providers/libero.png`
- Create: `mailstore/ui/assets/providers/virgilio.png`
- Create: `mailstore/ui/assets/providers/alice.png`
- Create: `mailstore/ui/assets/providers/outlook.png`
- Create: `mailstore/ui/assets/providers/yahoo.png`
- Create: `mailstore/ui/assets/providers/gmail.png`
- Create: `mailstore/ui/assets/providers/generic_imap.png`

- [ ] **Step 1: Generate placeholder logos using Python**

Since we need real logos but can't download them directly, generate high-quality placeholder icons using the brand colors and initials. These can be replaced with real logos later. Use Python + Pillow to generate 64x64 PNGs:

```python
# scripts/generate_provider_icons.py
"""Generate placeholder provider icons with brand colors and initials."""

from PIL import Image, ImageDraw, ImageFont
import os

PROVIDERS = {
    "tiscali": ("#004aad", "T"),
    "libero": ("#ff6600", "L"),
    "virgilio": ("#e4002b", "V"),
    "alice": ("#00457c", "A"),
    "outlook": ("#0078d4", "O"),
    "yahoo": ("#6001d2", "Y"),
    "gmail": ("#ea4335", "G"),
    "generic_imap": ("#666666", "+"),
}

SIZE = 64
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "mailstore", "ui", "assets", "providers")
os.makedirs(OUT_DIR, exist_ok=True)

for provider_id, (color, letter) in PROVIDERS.items():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded rectangle background
    draw.rounded_rectangle([(0, 0), (SIZE - 1, SIZE - 1)], radius=12, fill=color)

    # Letter centered
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except OSError:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), letter, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (SIZE - text_w) / 2 - bbox[0]
    y = (SIZE - text_h) / 2 - bbox[1]
    draw.text((x, y), letter, fill="white", font=font)

    out_path = os.path.join(OUT_DIR, f"{provider_id}.png")
    img.save(out_path)
    print(f"Generated: {out_path}")
```

Run: `pip install Pillow && python scripts/generate_provider_icons.py`

Note: Replace these with real logos later. The ProviderCard widget in `provider_card.py:36-39` already loads from `_ASSETS_ROOT / f"{self._provider.id}.png"`, so they'll be picked up automatically.

- [ ] **Step 2: Remove .gitkeep now that we have real files**

```bash
rm mailstore/ui/assets/providers/.gitkeep
```

- [ ] **Step 3: Commit**

```bash
git add mailstore/ui/assets/providers/ scripts/generate_provider_icons.py
git add -u mailstore/ui/assets/providers/.gitkeep
git commit -m "feat(assets): add provider logo icons with brand colors"
```

---

### Task 8: Update ProviderCard to use brand_color accent

**Files:**
- Modify: `mailstore/ui/widgets/provider_card.py`

- [ ] **Step 1: Update ProviderCard for brand accent and sizing**

Replace the full content of `mailstore/ui/widgets/provider_card.py`:

```python
"""ProviderCard: a clickable tile representing an IMAP provider."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, pyqtSignal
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
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIcon(self._load_icon())
        self.setIconSize(QSize(40, 40))
        self.setMinimumSize(140, 100)
        self.setAutoRaise(False)
        self.clicked.connect(self._on_clicked)
        # Apply brand color as left border accent
        if provider.brand_color:
            self.setStyleSheet(
                f"QToolButton {{ border-left: 3px solid {provider.brand_color}; }}"
            )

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

Changes from original:
- `setIconSize` reduced from 48 to 40 (more compact)
- `setMinimumSize` reduced from 160x120 to 140x100 (tighter grid)
- Added brand color left border accent via inline style (this is intentional — it varies per-card, so can't be in the global QSS)

- [ ] **Step 2: Commit**

```bash
git add mailstore/ui/widgets/provider_card.py
git commit -m "refactor(ui): update ProviderCard with brand color accent and compact sizing"
```

---

### Task 9: Style action buttons in ArchiveEmailPage

**Files:**
- Modify: `mailstore/ui/pages/archive_email_page.py:66-118`

- [ ] **Step 1: Add cssClass properties and icons to buttons**

In `mailstore/ui/pages/archive_email_page.py`, make these changes:

Add import for `QStyle` and `QIcon` at the top:

```python
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
```

Update the sync_all_button (around line 68):

```python
        self.sync_all_button = QPushButton("Sincronizza tutti gli account")
        self.sync_all_button.setProperty("cssClass", "primary")
        style = self.style()
        if style is not None:
            self.sync_all_button.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
        self.sync_all_button.clicked.connect(self.sync_all_requested.emit)
```

Update the action buttons in `refresh_profiles_table` (around line 110-116):

```python
            sync_btn = QPushButton("Sincronizza")
            style = self.style()
            if style is not None:
                sync_btn.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
            sync_btn.clicked.connect(lambda _checked, aid=account_id: self.sync_one_requested.emit(aid))
            cell_layout.addWidget(sync_btn)

            remove_btn = QPushButton("Rimuovi")
            remove_btn.setProperty("cssClass", "danger")
            if style is not None:
                remove_btn.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
            remove_btn.clicked.connect(lambda _checked, aid=account_id: self._on_remove(aid))
            cell_layout.addWidget(remove_btn)
```

Also format `last_sync_at` as readable date (around line 101):

```python
            last_sync = acct["last_sync_at"]
            if last_sync:
                from datetime import datetime
                sync_str = datetime.fromtimestamp(int(last_sync)).strftime("%d/%m/%Y %H:%M")
            else:
                sync_str = ""
            self.profiles_table.setItem(row_idx, 3, QTableWidgetItem(sync_str))
```

- [ ] **Step 2: Run existing tests**

Run: `python -m pytest tests/ -v -k "archive_email" --tb=short`
Expected: Existing tests still pass.

- [ ] **Step 3: Commit**

```bash
git add mailstore/ui/pages/archive_email_page.py
git commit -m "feat(ui): add styled buttons with icons to ArchiveEmailPage"
```

---

### Task 10: Remove inline stylesheets from widgets and dialogs

**Files:**
- Modify: `mailstore/ui/pages/search_page.py:64-65`
- Modify: `mailstore/ui/widgets/message_preview.py:45-47`
- Modify: `mailstore/ui/dialogs/branded_account_wizard.py:67-68,126`
- Modify: `mailstore/ui/dialogs/unlock_dialog.py:33`

- [ ] **Step 1: Fix search_page.py — replace inline stylesheet with cssClass**

In `mailstore/ui/pages/search_page.py`, change line 64-65:

```python
        # Before:
        self.error_label = QLabel()
        self.error_label.setStyleSheet("color: red;")

        # After:
        self.error_label = QLabel()
        self.error_label.setProperty("cssClass", "error")
```

- [ ] **Step 2: Fix message_preview.py — set objectName instead of inline style**

In `mailstore/ui/widgets/message_preview.py`, change lines 45-47:

```python
        # Before:
        self.headers = QLabel()
        self.headers.setWordWrap(True)
        self.headers.setStyleSheet(
            "font-family: monospace; padding: 8px; background: #f4f4f4;"
        )

        # After:
        self.headers = QLabel()
        self.headers.setWordWrap(True)
        self.headers.setObjectName("messageHeaders")
```

- [ ] **Step 3: Fix branded_account_wizard.py — remove inline stylesheets**

In `mailstore/ui/dialogs/branded_account_wizard.py`:

Line 67: remove inline style from title label. The QPalette-based header background can stay (it's dynamic per-provider), but replace the inline stylesheet:

```python
        # Before:
        title = QLabel(provider.display_name)
        title.setStyleSheet("color: white; font-size: 18px; font-weight: bold;")

        # After:
        title = QLabel(provider.display_name)
        title.setObjectName("wizardHeaderTitle")
```

Line 126: remove inline style from status label:

```python
        # Before:
        self._status = QLabel()
        self._status.setStyleSheet("color: red; padding: 4px 16px;")

        # After:
        self._status = QLabel()
        self._status.setProperty("cssClass", "error")
```

Now add corresponding QSS rules to both theme files. Append to **both** `dark.qss` and `light.qss`:

```css
/* === Wizard header title === */
QLabel#wizardHeaderTitle {
    color: white;
    font-size: 18px;
    font-weight: bold;
    background: transparent;
}
```

- [ ] **Step 4: Fix unlock_dialog.py — remove inline stylesheet**

In `mailstore/ui/dialogs/unlock_dialog.py`, line 33:

```python
        # Before:
        title = QLabel(self.tr("Inserisci la master password"))
        title.setStyleSheet("font-size: 14pt; font-weight: bold;")

        # After:
        title = QLabel(self.tr("Inserisci la master password"))
        title.setObjectName("dialogTitle")
```

Append to **both** `dark.qss` and `light.qss`:

```css
/* === Dialog title === */
QLabel#dialogTitle {
    font-size: 14pt;
    font-weight: bold;
}
```

- [ ] **Step 5: Run all tests**

Run: `python -m pytest tests/ -v --tb=short`
Expected: All tests pass.

- [ ] **Step 6: Commit**

```bash
git add mailstore/ui/pages/search_page.py mailstore/ui/widgets/message_preview.py mailstore/ui/dialogs/branded_account_wizard.py mailstore/ui/dialogs/unlock_dialog.py mailstore/ui/themes/dark.qss mailstore/ui/themes/light.qss
git commit -m "refactor(ui): remove inline stylesheets in favor of QSS classes"
```

---

### Task 11: Final integration test — visual verification

**Files:** None (manual testing)

- [ ] **Step 1: Run the application in dark mode**

Run: `python -m mailstore`

Verify:
- Dark theme applies to all widgets
- Sidebar has dark background with styled tree items
- Provider cards show logos with brand color accent
- Table headers are styled (uppercase, muted color)
- Action buttons show icons ("Sincronizza" with reload icon, "Rimuovi" with trash icon in red)
- "Sincronizza tutti" button is blue (primary)
- Status bar is styled
- Scrollbars are thin and dark

- [ ] **Step 2: Toggle to light theme**

Click Help > "Cambia tema" (or Ctrl+T).

Verify:
- All widgets switch to light theme
- Sidebar background changes to light gray
- Table backgrounds are white
- Text colors are dark
- Accent color (blue) remains consistent

- [ ] **Step 3: Restart app and verify persistence**

Close and reopen: `python -m mailstore`
Expected: App opens in the last selected theme (light).

- [ ] **Step 4: Check all pages**

Navigate to each page and verify styling:
- Start Page: tiles and dashboard styled
- Search Page: form inputs, checkboxes, error label styled
- Archive Browser: folder tree, message list, preview all styled
- Admin Tools: group boxes, buttons, log text area styled
- About: labels styled

- [ ] **Step 5: Commit any final tweaks**

If any visual issues are found during testing, fix them and commit:

```bash
git add -u
git commit -m "fix(ui): polish theme styling after visual testing"
```
