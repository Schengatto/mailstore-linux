"""Center-pane message list with lazy loading."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPoint,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import QAction, QKeyEvent
from PyQt6.QtWidgets import QMenu, QTableView

COLUMNS = ["Da", "Oggetto", "Data", "Dim.", "Allegati"]


def _human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


class _MessageListModel(QAbstractTableModel):
    PAGE = 200

    def __init__(self) -> None:
        super().__init__()
        self._rows: list[dict[str, Any]] = []
        self._loaded = 0

    def set_rows(self, rows: list[dict[str, Any]]) -> None:
        self.beginResetModel()
        self._rows = rows
        self._loaded = min(self.PAGE, len(rows))
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return self._loaded

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(COLUMNS)

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if (
            role == Qt.ItemDataRole.DisplayRole
            and orientation == Qt.Orientation.Horizontal
        ):
            return COLUMNS[section]
        return None

    def canFetchMore(self, parent: QModelIndex = QModelIndex()) -> bool:
        return self._loaded < len(self._rows)

    def fetchMore(self, parent: QModelIndex = QModelIndex()) -> None:
        remaining = len(self._rows) - self._loaded
        n = min(self.PAGE, remaining)
        if n <= 0:
            return
        self.beginInsertRows(QModelIndex(), self._loaded, self._loaded + n - 1)
        self._loaded += n
        self.endInsertRows()

    def data(
        self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            from_addr = row.get("from_addr") or ""
            subject = row.get("subject") or ""
            date_sent = row.get("date_sent") or 0
            size = row.get("size_bytes") or 0
            has_att = row.get("has_attachments") or 0
            if col == 0:
                return from_addr[:80]
            if col == 1:
                return subject[:120]
            if col == 2:
                return (
                    datetime.fromtimestamp(date_sent).strftime("%Y-%m-%d %H:%M")
                    if date_sent
                    else ""
                )
            if col == 3:
                return _human_size(float(size))
            if col == 4:
                return "*" if has_att else ""
        if role == Qt.ItemDataRole.UserRole and col == 0:
            return row.get("message_id")
        return None


class MessageListView(QTableView):
    message_selected = pyqtSignal(int)
    delete_requested = pyqtSignal(list)  # list[int] of message_ids

    def __init__(self) -> None:
        super().__init__()
        self._model = _MessageListModel()
        self.setModel(self._model)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableView.SelectionMode.ExtendedSelection)
        self.setSortingEnabled(False)
        header = self.verticalHeader()
        if header is not None:
            header.setVisible(False)
        sel = self.selectionModel()
        if sel is not None:
            sel.currentRowChanged.connect(self._on_current)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)

    def show_placements(self, rows: Any) -> None:
        mapped = [
            {
                "message_id": r["message_id"],
                "from_addr": r["from_addr"],
                "subject": r["subject"],
                "date_sent": r["date_sent"],
                "size_bytes": r["size_bytes"],
                "has_attachments": r["has_attachments"],
            }
            for r in rows
        ]
        self._model.set_rows(mapped)

    def show_search_hits(self, hits: Any) -> None:
        mapped = [
            {
                "message_id": h.message_id,
                "from_addr": h.from_addr,
                "subject": h.subject,
                "date_sent": h.date_sent,
                "size_bytes": h.size_bytes,
                "has_attachments": int(h.has_attachments),
            }
            for h in hits
        ]
        self._model.set_rows(mapped)

    def _on_current(self, current, _previous) -> None:
        if not current.isValid():
            return
        row = current.row()
        idx = self._model.index(row, 0)
        mid = self._model.data(idx, Qt.ItemDataRole.UserRole)
        if mid is not None:
            self.message_selected.emit(int(mid))

    def clear(self) -> None:
        """Reset the view to an empty model."""
        self._model.set_rows([])

    def selected_message_ids(self) -> list[int]:
        sel = self.selectionModel()
        if sel is None:
            return []
        ids: list[int] = []
        for idx in sel.selectedRows():
            mid = self._model.data(
                self._model.index(idx.row(), 0), Qt.ItemDataRole.UserRole
            )
            if mid is not None:
                ids.append(int(mid))
        return ids

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Delete:
            ids = self.selected_message_ids()
            if ids:
                self.delete_requested.emit(ids)
                return
        super().keyPressEvent(event)

    def _on_context_menu(self, pos: QPoint) -> None:
        ids = self.selected_message_ids()
        if not ids:
            return
        menu = QMenu(self)
        act_delete = QAction(self.tr("Elimina"), self)
        act_delete.triggered.connect(lambda: self.delete_requested.emit(ids))
        menu.addAction(act_delete)
        viewport = self.viewport()
        global_pos = viewport.mapToGlobal(pos) if viewport is not None else self.mapToGlobal(pos)
        menu.exec(global_pos)
