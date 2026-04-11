"""SearchPage — structured search form, results table, and message preview."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:
    from mailstore.services.archive_service import Archive
    from mailstore.services.search_service import SearchService

from mailstore.ui.widgets.message_list import MessageListView
from mailstore.ui.widgets.message_preview import MessagePreview

log = logging.getLogger(__name__)


def _disabled(widget: QWidget, tooltip: str = "Non ancora supportato") -> QWidget:
    """Mark a widget as disabled with a tooltip."""
    widget.setEnabled(False)
    widget.setToolTip(widget.tr(tooltip))
    return widget


class SearchPage(QWidget):
    """Full-text search page with structured form, results, and preview."""

    def __init__(
        self,
        archive: Archive,
        search_service: SearchService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._archive = archive
        self._svc = search_service

        root_layout = QVBoxLayout(self)

        # --- Top: search form group boxes ---
        form_layout = QHBoxLayout()
        form_layout.addWidget(self._build_ricerca_group())
        form_layout.addWidget(self._build_generale_group())
        form_layout.addWidget(self._build_avanzate_group())
        root_layout.addLayout(form_layout)

        # --- Error label ---
        self.error_label = QLabel()
        self.error_label.setProperty("cssClass", "error")
        self.error_label.setVisible(False)
        root_layout.addWidget(self.error_label)

        # --- Bottom: results + preview ---
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.results = MessageListView()
        self.preview = MessagePreview()
        splitter.addWidget(self.results)
        splitter.addWidget(self.preview)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        root_layout.addWidget(splitter, stretch=1)

        # --- Signals ---
        self.results.message_selected.connect(self._on_message_selected)
        self.results.delete_requested.connect(self._on_delete_messages)
        self.preview.delete_requested.connect(self._on_delete_single_message)

    # ---- Group box builders ------------------------------------------------

    def _build_ricerca_group(self) -> QGroupBox:
        group = QGroupBox(self.tr("Ricerca"))
        layout = QVBoxLayout(group)

        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText(self.tr("Testo da cercare..."))
        self.query_edit.returnPressed.connect(self._on_search)
        layout.addWidget(self.query_edit)

        # Scope checkboxes
        scope_layout = QHBoxLayout()
        self.chk_subject = QCheckBox(self.tr("Oggetto"))
        self.chk_subject.setChecked(True)
        self.chk_body = QCheckBox(self.tr("Corpo"))
        self.chk_body.setChecked(True)
        self.chk_headers = QCheckBox(self.tr("Intestazioni"))
        _disabled(self.chk_headers)
        scope_layout.addWidget(self.chk_subject)
        scope_layout.addWidget(self.chk_body)
        scope_layout.addWidget(self.chk_headers)
        layout.addLayout(scope_layout)

        # Buttons
        btn_layout = QHBoxLayout()
        self.search_button = QPushButton(self.tr("Cerca"))
        self.search_button.clicked.connect(self._on_search)
        self.new_query_button = QPushButton(self.tr("Nuova ricerca"))
        self.new_query_button.clicked.connect(self._on_new_query)
        btn_layout.addWidget(self.search_button)
        btn_layout.addWidget(self.new_query_button)
        layout.addLayout(btn_layout)

        return group

    def _build_generale_group(self) -> QGroupBox:
        group = QGroupBox(self.tr("Generale"))
        layout = QVBoxLayout(group)

        self.folder_edit = _disabled(QLineEdit())
        layout.addWidget(QLabel(self.tr("Cartella:")))
        layout.addWidget(self.folder_edit)

        self.from_edit = _disabled(QLineEdit())
        layout.addWidget(QLabel(self.tr("Da:")))
        layout.addWidget(self.from_edit)

        self.to_edit = _disabled(QLineEdit())
        layout.addWidget(QLabel(self.tr("A:")))
        layout.addWidget(self.to_edit)

        date_row = QHBoxLayout()
        self.date_from = _disabled(QDateEdit())
        self.date_to = _disabled(QDateEdit())
        date_row.addWidget(QLabel(self.tr("Dal:")))
        date_row.addWidget(self.date_from)
        date_row.addWidget(QLabel(self.tr("Al:")))
        date_row.addWidget(self.date_to)
        layout.addLayout(date_row)

        return group

    def _build_avanzate_group(self) -> QGroupBox:
        group = QGroupBox(self.tr("Avanzate"))
        layout = QVBoxLayout(group)

        self.chk_attachments = _disabled(QCheckBox(self.tr("Con allegati")))
        layout.addWidget(self.chk_attachments)

        size_row = QHBoxLayout()
        self.size_op = _disabled(QComboBox())
        self.size_op.addItems([">", "<", "="])
        self.size_edit = _disabled(QLineEdit())
        self.size_edit.setPlaceholderText("KB")
        size_row.addWidget(QLabel(self.tr("Dimensione:")))
        size_row.addWidget(self.size_op)
        size_row.addWidget(self.size_edit)
        layout.addLayout(size_row)

        self.priority_combo = _disabled(QComboBox())
        self.priority_combo.addItems([self.tr("Qualsiasi"), self.tr("Alta"), self.tr("Normale"), self.tr("Bassa")])
        layout.addWidget(QLabel(self.tr("Priorità:")))
        layout.addWidget(self.priority_combo)

        return group

    # ---- Public API --------------------------------------------------------

    def run_query(self, query: str) -> None:
        """Set the search field text and trigger a search."""
        self.query_edit.setText(query)
        self._on_search()

    # ---- Slots -------------------------------------------------------------

    def _on_search(self) -> None:
        query = self.query_edit.text().strip()
        if not query:
            return
        self.error_label.setVisible(False)
        try:
            hits = self._svc.search(query)
            self.results.show_search_hits(hits)
        except Exception as exc:
            log.warning("Search failed: %s", exc)
            self.error_label.setText(str(exc))
            self.error_label.setVisible(True)

    def _on_new_query(self) -> None:
        self.query_edit.clear()
        self.error_label.setVisible(False)

    def _on_message_selected(self, message_id: int) -> None:
        msg = self._archive.db.get_message(message_id)
        if msg is None:
            return
        blob_path = msg["blob_path"]
        raw = self._archive.blobs.read(blob_path)
        self.preview.set_current_message_id(message_id)
        self.preview.show_message(raw)

    def _on_delete_messages(self, message_ids: list[int]) -> None:
        if not message_ids:
            return
        n = len(message_ids)
        reply = QMessageBox.question(
            self,
            self.tr("Elimina messaggi"),
            self.tr(
                "Eliminare {n} messaggio/i dall'archivio?\n"
                "L'operazione non è reversibile."
            ).format(n=n),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            for mid in message_ids:
                self._archive.delete_message_by_id(mid)
        except Exception as exc:
            QMessageBox.critical(
                self,
                self.tr("Errore cancellazione"),
                self.tr("Impossibile completare la cancellazione:\n{err}").format(err=exc),
            )
            return
        self.preview.clear_message()
        # Re-run the current search (if any) so deleted rows disappear
        if self.query_edit.text().strip():
            self._on_search()
        else:
            self.results.clear()

    def _on_delete_single_message(self, message_id: int) -> None:
        self._on_delete_messages([message_id])
