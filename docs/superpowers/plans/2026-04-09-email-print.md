# Email Print Feature Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow users to print the currently displayed email from the preview pane, using the OS native print dialog.

**Architecture:** Print logic lives in `MessagePreview` widget. It exposes `print_message()` and a `print_available_changed` signal. A print button is added to the preview toolbar. `MainWindow` adds a "Stampa" action in the File menu with `Ctrl+P`, enabled/disabled based on preview state.

**Tech Stack:** PyQt6, PyQt6-WebEngine, PyQt6.QtPrintSupport (QPrinter, QPrintDialog)

---

### Task 1: Add print method and signal to MessagePreview

**Files:**
- Modify: `mailstore/ui/widgets/message_preview.py`
- Create: `tests/ui/test_message_preview_print.py`

- [ ] **Step 1: Write the failing test**

Create `tests/ui/test_message_preview_print.py`:

```python
"""Tests for MessagePreview print functionality."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_print_available_signal_emitted_on_show(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    with qtbot.waitSignal(preview.print_available_changed, timeout=1000) as blocker:
        preview.show_message(raw_email)

    assert blocker.args == [True]


@pytest.mark.ui
def test_print_available_signal_emitted_on_clear(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    preview.show_message(raw_email)

    with qtbot.waitSignal(preview.print_available_changed, timeout=1000) as blocker:
        preview.clear_message()

    assert blocker.args == [False]


@pytest.mark.ui
def test_print_message_opens_dialog(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)
    preview.show_message(raw_email)

    with patch("mailstore.ui.widgets.message_preview.QPrintDialog") as MockDialog:
        MockDialog.return_value.exec.return_value = 0  # User cancelled
        preview.print_message()
        MockDialog.assert_called_once()


@pytest.mark.ui
def test_print_message_noop_when_no_message(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    with patch("mailstore.ui.widgets.message_preview.QPrintDialog") as MockDialog:
        preview.print_message()
        MockDialog.assert_not_called()


@pytest.fixture
def raw_email() -> bytes:
    return (
        b"From: sender@example.com\r\n"
        b"To: receiver@example.com\r\n"
        b"Subject: Test\r\n"
        b"Date: Thu, 01 Jan 2025 12:00:00 +0000\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n"
        b"\r\n"
        b"Hello world\r\n"
    )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/ui/test_message_preview_print.py -v`
Expected: FAIL — `print_available_changed` signal and `clear_message`/`print_message` methods don't exist.

- [ ] **Step 3: Implement print_message, clear_message, and print_available_changed signal**

In `mailstore/ui/widgets/message_preview.py`:

1. Add imports at the top:

```python
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
```

2. Add signal to the class:

```python
class MessagePreview(QWidget):
    print_available_changed = pyqtSignal(bool)
```

3. Add `_has_message = False` in `__init__`.

4. At the end of `show_message()`, add:

```python
self._has_message = True
self.print_available_changed.emit(True)
```

5. Add `clear_message()` method:

```python
def clear_message(self) -> None:
    self.headers.clear()
    self.text_view.clear()
    if HAS_WEBENGINE:
        self.html_view.setHtml("")
    self.attach_list.clear()
    self._current_attachments = []
    self._has_message = False
    self.print_available_changed.emit(False)
```

6. Add `print_message()` method:

```python
def print_message(self) -> None:
    if not self._has_message:
        return
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    dialog = QPrintDialog(printer, self)
    if dialog.exec() != QPrintDialog.DialogCode.Accepted:
        return
    current = self.body_stack.currentWidget()
    if HAS_WEBENGINE and isinstance(current, QWebEngineView):
        current.page().print(printer, lambda ok: None)
    else:
        self.text_view.print_(printer)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/ui/test_message_preview_print.py -v`
Expected: All 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/widgets/message_preview.py tests/ui/test_message_preview_print.py
git commit -m "feat(ui): add print support to MessagePreview widget"
```

---

### Task 2: Add print button to MessagePreview toolbar

**Files:**
- Modify: `mailstore/ui/widgets/message_preview.py`
- Modify: `tests/ui/test_message_preview_print.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/ui/test_message_preview_print.py`:

```python
@pytest.mark.ui
def test_print_button_exists_and_disabled_by_default(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    assert preview.print_button is not None
    assert not preview.print_button.isEnabled()


@pytest.mark.ui
def test_print_button_enabled_after_show_message(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    preview.show_message(raw_email)
    assert preview.print_button.isEnabled()


@pytest.mark.ui
def test_print_button_disabled_after_clear(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    preview.show_message(raw_email)
    preview.clear_message()
    assert not preview.print_button.isEnabled()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/ui/test_message_preview_print.py -v`
Expected: FAIL — `preview.print_button` does not exist.

- [ ] **Step 3: Add print button to MessagePreview**

In `mailstore/ui/widgets/message_preview.py`, in `__init__`, add a toolbar row before headers:

```python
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
from PyQt6.QtGui import QIcon
```

At the top of `__init__`, after `layout = QVBoxLayout(self)`:

```python
toolbar = QHBoxLayout()
self.print_button = QPushButton(self.tr("Stampa"))
self.print_button.setObjectName("printButton")
self.print_button.setEnabled(False)
self.print_button.clicked.connect(self.print_message)
toolbar.addStretch()
toolbar.addWidget(self.print_button)
layout.addLayout(toolbar)
```

Then connect `print_available_changed` to the button enable state:

```python
self.print_available_changed.connect(self.print_button.setEnabled)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/ui/test_message_preview_print.py -v`
Expected: All 7 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add mailstore/ui/widgets/message_preview.py tests/ui/test_message_preview_print.py
git commit -m "feat(ui): add print button to MessagePreview toolbar"
```

---

### Task 3: Add Stampa action to MainWindow File menu

**Files:**
- Modify: `mailstore/ui/main_window.py`
- Modify: `tests/ui/test_main_window.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/ui/test_main_window.py`:

```python
@pytest.mark.ui
def test_print_action_exists_in_file_menu(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir)
    archive_svc = ArchiveService(data_dir)

    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)

    file_menu = win.menuBar().actions()[0].menu()
    action_texts = [a.text() for a in file_menu.actions()]
    assert any("Stampa" in t for t in action_texts)


@pytest.mark.ui
def test_print_action_disabled_by_default(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir)
    archive_svc = ArchiveService(data_dir)

    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)

    assert not win._print_action.isEnabled()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/ui/test_main_window.py -v`
Expected: FAIL — no "Stampa" action, no `_print_action` attribute.

- [ ] **Step 3: Add print action to MainWindow**

In `mailstore/ui/main_window.py`, in `_build_menu()`, before the quit action:

```python
def _build_menu(self) -> None:
    bar = self.menuBar()
    file_menu = bar.addMenu(self.tr("&File"))

    self._print_action = QAction(self.tr("&Stampa"), self)
    self._print_action.setShortcut(QKeySequence("Ctrl+P"))
    self._print_action.setEnabled(False)
    self._print_action.triggered.connect(self._on_print)
    file_menu.addAction(self._print_action)

    file_menu.addSeparator()

    quit_act = QAction(self.tr("&Esci"), self)
    quit_act.setShortcut(QKeySequence("Ctrl+Q"))
    quit_act.triggered.connect(self.close)
    file_menu.addAction(quit_act)
```

In `_build_central()`, after creating browser and search pages, connect their preview signals:

```python
browser.preview.print_available_changed.connect(
    lambda available: self._update_print_action()
)
search.preview.print_available_changed.connect(
    lambda available: self._update_print_action()
)
```

Also connect page changes to update the print action. After the `self.stack` setup, before `self.setCentralWidget`:

```python
self.stack.currentChanged.connect(lambda _: self._update_print_action())
```

Add the helper methods:

```python
def _get_active_preview(self) -> MessagePreview | None:
    """Return the MessagePreview of the current page, if any."""
    page = self.stack.currentWidget()
    preview = getattr(page, "preview", None)
    if isinstance(preview, MessagePreview):
        return preview
    return None

def _update_print_action(self) -> None:
    preview = self._get_active_preview()
    self._print_action.setEnabled(
        preview is not None and preview._has_message
    )

def _on_print(self) -> None:
    preview = self._get_active_preview()
    if preview is not None:
        preview.print_message()
```

Add the missing import at the top of `main_window.py`:

```python
from mailstore.ui.widgets.message_preview import MessagePreview
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/ui/test_main_window.py -v`
Expected: All tests PASS.

- [ ] **Step 5: Run full test suite**

Run: `python -m pytest --tb=short`
Expected: All tests PASS.

- [ ] **Step 6: Commit**

```bash
git add mailstore/ui/main_window.py tests/ui/test_main_window.py
git commit -m "feat(ui): add Stampa action with Ctrl+P to File menu"
```
