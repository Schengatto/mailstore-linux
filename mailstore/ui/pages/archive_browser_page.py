"""ArchiveBrowserPage: legacy 3-pane (folder tree | message list | preview)."""

from __future__ import annotations

from PyQt6.QtWidgets import QHBoxLayout, QMessageBox, QSplitter, QWidget

from mailstore.services.archive_service import Archive
from mailstore.ui.widgets.folder_tree import FolderTreeView
from mailstore.ui.widgets.message_list import MessageListView
from mailstore.ui.widgets.message_preview import MessagePreview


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
        self.list.delete_requested.connect(self._on_delete_messages)
        self.preview.delete_requested.connect(self._on_delete_single_message)
        self.tree.delete_folder_requested.connect(self._on_delete_folder)

        self._current_folder_id: int | None = None
        self.tree.load_archive(archive)

    def refresh(self, archive: Archive | None = None) -> None:
        if archive is not None:
            self._archive = archive
        self.tree.load_archive(self._archive)

    def show_folder(self, account_id: int, folder_id: int) -> None:
        self._on_folder_selected(account_id, folder_id)

    def _on_folder_selected(self, _account_id: int, folder_id: int) -> None:
        self._current_folder_id = folder_id
        rows = self._archive.db.list_placements_for_folder(folder_id)
        self.list.show_placements(rows)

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
        if self._current_folder_id is not None:
            rows = self._archive.db.list_placements_for_folder(self._current_folder_id)
            self.list.show_placements(rows)

    def _on_delete_single_message(self, message_id: int) -> None:
        self._on_delete_messages([message_id])

    def _on_delete_folder(self, account_id: int, folder_id: int) -> None:
        count = self._archive.db.count_messages_in_folder(folder_id, recursive=True)
        folder_row = self._archive.db.get_folder(folder_id)
        folder_path = folder_row["path"] if folder_row is not None else str(folder_id)
        reply = QMessageBox.question(
            self,
            self.tr("Svuota cartella"),
            self.tr(
                "Svuotare la cartella '{path}' e tutte le sue sottocartelle?\n"
                "Saranno eliminati {n} messaggi.\n"
                "L'operazione non è reversibile."
            ).format(path=folder_path, n=count),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self._archive.delete_folder_contents(folder_id)
        except Exception as exc:
            QMessageBox.critical(
                self,
                self.tr("Errore cancellazione"),
                self.tr("Impossibile svuotare la cartella:\n{err}").format(err=exc),
            )
            return
        self.refresh()
        self.list.clear()
        self.preview.clear_message()
