"""Right-pane message viewer.

Headers + body. HTML body rendered in QWebEngineView (JavaScript disabled).
Remote images and CSS are loaded so the email looks like it would in a
normal email client; navigation to external pages is intercepted and
opened in the system browser instead.
"""

from __future__ import annotations

import base64
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QUrl, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
from PyQt6.QtWidgets import (
    QFileDialog,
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
    from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
    from PyQt6.QtWebEngineWidgets import QWebEngineView

    HAS_WEBENGINE = True
except ImportError:
    HAS_WEBENGINE = False

from mailstore.imap.parse import parse_message


if HAS_WEBENGINE:

    class _EmailWebPage(QWebEnginePage):
        """Page that blocks link navigation and opens URLs in the system browser."""

        def acceptNavigationRequest(
            self, url: QUrl, nav_type: QWebEnginePage.NavigationType, is_main: bool
        ) -> bool:
            # Allow the initial setHtml() load.
            if nav_type != QWebEnginePage.NavigationType.NavigationTypeLinkClicked:
                return True
            # Open clicked links externally.
            QDesktopServices.openUrl(url)
            return False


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
        self.text_view.setObjectName("emailBodyText")
        self.text_view.setOpenExternalLinks(True)
        self.body_stack.addWidget(self.text_view)
        if HAS_WEBENGINE:
            profile = QWebEngineProfile(self)
            profile.setHttpCacheType(
                QWebEngineProfile.HttpCacheType.NoCache,
            )
            profile.setHttpUserAgent(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
            )
            page = _EmailWebPage(profile, self)
            page.setBackgroundColor(QColor("white"))

            self.html_view = QWebEngineView()
            self.html_view.setPage(page)
            self.html_view.setObjectName("emailBodyHtml")

            settings = self.html_view.settings()
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.AutoLoadImages, True
            )
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.JavascriptEnabled, False
            )
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,
                True,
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

        if msg.body_html:
            html = self._resolve_cid_references(msg.body_html, msg.cid_map)
            html = self._ensure_html_defaults(html)
            if HAS_WEBENGINE:
                self.html_view.setHtml(html, QUrl("https://mail.local/"))
                self.body_stack.setCurrentWidget(self.html_view)
            else:
                self._set_text_view_html_mode(True)
                self.text_view.setHtml(html)
                self.body_stack.setCurrentWidget(self.text_view)
        else:
            self._set_text_view_html_mode(False)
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
            self.html_view.setHtml("", QUrl("about:blank"))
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
            doc = self.text_view.document().clone()
            page_rect = printer.pageRect(QPrinter.Unit.Point)
            doc.setPageSize(page_rect.size())
            doc.print(printer)

    def _set_text_view_html_mode(self, enabled: bool) -> None:
        """Toggle the dynamic property so QSS can switch colours."""
        self.text_view.setProperty("htmlMode", enabled)
        self.text_view.style().unpolish(self.text_view)
        self.text_view.style().polish(self.text_view)

    _DEFAULT_HEAD = (
        '<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<style>"
        "body { background:#fff; color:#000; font-family:sans-serif; "
        "margin:0; padding:8px; word-wrap:break-word; }"
        "a { color:#1a73e8; }"
        "img { max-width:100%; height:auto; }"
        "table { max-width:100%; }"
        "</style>"
    )

    @classmethod
    def _ensure_html_defaults(cls, html: str) -> str:
        """Ensure email HTML has a proper document structure and defaults.

        Injects a viewport meta, charset, and low-specificity fallback styles
        *before* the email's own styles so they always take precedence.
        """
        defaults = cls._DEFAULT_HEAD
        lower = html.lower()

        # Inject right after <head> opening tag.
        head_open = lower.find("<head")
        if head_open != -1:
            insert = lower.find(">", head_open) + 1
            return html[:insert] + defaults + html[insert:]

        # Has <body> but no <head>: add one.
        body_idx = lower.find("<body")
        if body_idx != -1:
            return (
                "<html><head>" + defaults + "</head>"
                + html[body_idx:]
                + "</html>"
            )

        # Bare HTML fragment.
        return (
            "<html><head>" + defaults + "</head><body>"
            + html
            + "</body></html>"
        )

    @staticmethod
    def _resolve_cid_references(
        html: str, cid_map: dict[str, tuple[str, bytes]]
    ) -> str:
        """Replace cid: references in HTML with inline data URIs."""
        if not cid_map:
            return html

        def _replace(match: re.Match[str]) -> str:
            cid = match.group(1)
            entry = cid_map.get(cid)
            if entry is None:
                return match.group(0)
            content_type, payload = entry
            b64 = base64.b64encode(payload).decode("ascii")
            return f"data:{content_type};base64,{b64}"

        return re.sub(r"cid:([^\"'\s)]+)", _replace, html)

    def _open_attachment(self, item: QListWidgetItem) -> None:
        idx = self.attach_list.row(item)
        att = self._current_attachments[idx]
        dest, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Salva allegato"),
            str(Path.home() / att.filename),
        )
        if not dest:
            return
        Path(dest).write_bytes(att.payload)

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
