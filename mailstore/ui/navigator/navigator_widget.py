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
    ROLE_ACCOUNT_ID,
    ROLE_FOLDER_ID,
    ROLE_KIND,
    ROLE_PAGE,
    NavigatorModel,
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
