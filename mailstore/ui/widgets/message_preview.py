"""Right-pane message viewer.

Headers + body. HTML body rendered in QWebEngineView with remote loading and
JavaScript both DISABLED for privacy ("don't phone home" while viewing
archives).
"""

from __future__ import annotations

import contextlib
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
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
    print_available_changed = pyqtSignal(bool)
    delete_available_changed = pyqtSignal(bool)
    delete_requested = pyqtSignal(int)  # emits current message_id

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)

        toolbar = QHBoxLayout()
        self.print_button = QPushButton(self.tr("Stampa"))
        self.print_button.setObjectName("printButton")
        self.print_button.setEnabled(False)
        self.print_button.clicked.connect(self.print_message)
        self.delete_button = QPushButton(self.tr("Elimina"))
        self.delete_button.setObjectName("deleteButton")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._on_delete_clicked)
        toolbar.addStretch()
        toolbar.addWidget(self.print_button)
        toolbar.addWidget(self.delete_button)
        layout.addLayout(toolbar)

        self.headers = QLabel()
        self.headers.setWordWrap(True)
        self.headers.setObjectName("messageHeaders")
        layout.addWidget(self.headers)

        self.body_stack = QStackedWidget()
        layout.addWidget(self.body_stack, stretch=3)

        self.text_view = QTextBrowser()
        self.body_stack.addWidget(self.text_view)
        if HAS_WEBENGINE:
            self.html_view = QWebEngineView()
            settings = self.html_view.settings()
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.AutoLoadImages, False
            )
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.JavascriptEnabled, False
            )
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,
                False,
            )
            self.body_stack.addWidget(self.html_view)
        self.attach_label = QLabel(self.tr("Allegati:"))
        layout.addWidget(self.attach_label)
        self.attach_list = QListWidget()
        self.attach_list.itemDoubleClicked.connect(self._open_attachment)
        layout.addWidget(self.attach_list, stretch=1)

        self._current_attachments: list[Any] = []
        self._has_message = False

        self.print_available_changed.connect(self.print_button.setEnabled)
        self.delete_available_changed.connect(self.delete_button.setEnabled)
        self._current_message_id: int | None = None

    def show_message(self, raw: bytes) -> None:
        msg = parse_message(raw)
        header_lines = [
            f"<b>Da:</b> {(msg.from_addr or '').replace('<', '&lt;')}",
            f"<b>A:</b> {', '.join(msg.to_addrs)}",
        ]
        if msg.cc_addrs:
            header_lines.append(f"<b>Cc:</b> {', '.join(msg.cc_addrs)}")
        header_lines.append(
            f"<b>Oggetto:</b> {(msg.subject or '').replace('<', '&lt;')}"
        )
        if msg.date_sent:
            header_lines.append(
                "<b>Data:</b> "
                + datetime.fromtimestamp(msg.date_sent).strftime("%Y-%m-%d %H:%M")
            )
        self.headers.setText("<br/>".join(header_lines))
        self.headers.setTextFormat(Qt.TextFormat.RichText)

        if msg.body_html and HAS_WEBENGINE:
            self.html_view.setHtml(msg.body_html)
            self.body_stack.setCurrentWidget(self.html_view)
        else:
            self.text_view.setPlainText(msg.body_text or "")
            self.body_stack.setCurrentWidget(self.text_view)

        self.attach_list.clear()
        self._current_attachments = list(msg.attachments)
        for att in msg.attachments:
            item = QListWidgetItem(
                f"{att.filename}  ({len(att.payload)} byte, {att.content_type})"
            )
            self.attach_list.addItem(item)

        self._has_message = True
        self.print_available_changed.emit(True)
        self.delete_available_changed.emit(True)

    def clear_message(self) -> None:
        self.headers.clear()
        self.text_view.clear()
        if HAS_WEBENGINE:
            self.html_view.setHtml("")
        self.attach_list.clear()
        self._current_attachments = []
        self._has_message = False
        self._current_message_id = None
        self.print_available_changed.emit(False)
        self.delete_available_changed.emit(False)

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

    def _open_attachment(self, item: QListWidgetItem) -> None:
        idx = self.attach_list.row(item)
        att = self._current_attachments[idx]
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=Path(att.filename).suffix or ".bin"
        ) as fp:
            fp.write(att.payload)
            tmp_path = fp.name
        with contextlib.suppress(FileNotFoundError, OSError):
            subprocess.Popen(["xdg-open", tmp_path])

    def set_current_message_id(self, message_id: int | None) -> None:
        """Record which DB message the currently shown raw blob corresponds to.

        Called by the owning page before/after show_message so that the
        Elimina button knows which id to emit.
        """
        self._current_message_id = message_id

    def _on_delete_clicked(self) -> None:
        if self._current_message_id is None:
            return
        self.delete_requested.emit(self._current_message_id)
