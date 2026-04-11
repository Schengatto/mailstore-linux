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
