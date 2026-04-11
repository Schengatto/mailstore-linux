"""Inner folder tree for the ArchiveBrowserPage: archive -> account -> folders."""

from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QKeyEvent, QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import QMenu, QTreeView

from mailstore.services.archive_service import Archive

ROLE_KIND = Qt.ItemDataRole.UserRole + 1
ROLE_ID = Qt.ItemDataRole.UserRole + 2

KIND_ARCHIVE = "archive"
KIND_ACCOUNT = "account"
KIND_FOLDER = "folder"


class FolderTreeView(QTreeView):
    folder_selected = pyqtSignal(int, int)  # (account_id, folder_id)
    account_selected = pyqtSignal(int)
    delete_folder_requested = pyqtSignal(int, int)  # (account_id, folder_id)

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderHidden(True)
        self._model = QStandardItemModel()
        self.setModel(self._model)
        sel = self.selectionModel()
        if sel is not None:
            sel.currentChanged.connect(self._on_current_changed)
        self._archive: Archive | None = None
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)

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

    def request_delete_folder(self, account_id: int, folder_id: int) -> None:
        """Programmatic entry point: emit delete_folder_requested(account_id, folder_id)."""
        self.delete_folder_requested.emit(account_id, folder_id)

    def _selected_folder_ids(self) -> tuple[int, int] | None:
        """Return (account_id, folder_id) for the currently selected folder node, or None."""
        idx = self.currentIndex()
        if not idx.isValid():
            return None
        item = self._model.itemFromIndex(idx)
        if item is None or item.data(ROLE_KIND) != KIND_FOLDER:
            return None
        folder_id = int(item.data(ROLE_ID) or 0)
        account_item = item.parent()
        while account_item is not None and account_item.data(ROLE_KIND) != KIND_ACCOUNT:
            account_item = account_item.parent()
        if account_item is None:
            return None
        account_id = int(account_item.data(ROLE_ID))
        return account_id, folder_id

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Delete:
            sel = self._selected_folder_ids()
            if sel is not None:
                self.request_delete_folder(*sel)
                return
        super().keyPressEvent(event)

    def _on_context_menu(self, pos: QPoint) -> None:
        sel = self._selected_folder_ids()
        if sel is None:
            return
        account_id, folder_id = sel
        menu = QMenu(self)
        act = QAction(self.tr("Svuota cartella…"), self)
        act.triggered.connect(
            lambda: self.request_delete_folder(account_id, folder_id)
        )
        menu.addAction(act)
        viewport = self.viewport()
        global_pos = viewport.mapToGlobal(pos) if viewport is not None else self.mapToGlobal(pos)
        menu.exec(global_pos)
