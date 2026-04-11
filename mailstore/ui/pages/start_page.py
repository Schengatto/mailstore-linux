"""StartPage: quick-access tiles and a dashboard column."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from mailstore import __version__ as app_version


def _make_tile(label: str, icon: QIcon) -> QToolButton:
    btn = QToolButton()
    btn.setText(label)
    btn.setIcon(icon)
    btn.setIconSize(QSize(48, 48))
    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    btn.setMinimumSize(96, 96)
    return btn


class StartPage(QWidget):
    """Two-column: Quick access + Dashboard."""

    navigate_to = pyqtSignal(str)

    def __init__(self, data_dir: Path | None, archive: Any | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data_dir = data_dir
        self._archive = archive

        layout = QHBoxLayout(self)
        layout.addWidget(self._build_quick_access(), stretch=1)
        layout.addWidget(self._build_dashboard(), stretch=1)

    def _build_quick_access(self) -> QWidget:
        box = QGroupBox(self.tr("Accesso rapido"), self)
        grid = QGridLayout(box)
        style = self.style()

        def icon(pix: QStyle.StandardPixmap) -> QIcon:
            return style.standardIcon(pix) if style else QIcon()

        self.archive_button = _make_tile(
            self.tr("Archivia email"), icon(QStyle.StandardPixmap.SP_FileDialogNewFolder)
        )
        self.search_button = _make_tile(
            self.tr("Cerca email"), icon(QStyle.StandardPixmap.SP_FileDialogContentsView)
        )
        self.admin_button = _make_tile(
            self.tr("Strumenti"), icon(QStyle.StandardPixmap.SP_ComputerIcon)
        )
        self.guida_button = _make_tile(
            self.tr("Guida"), icon(QStyle.StandardPixmap.SP_DialogHelpButton)
        )
        self.about_button = _make_tile(
            self.tr("Informazioni"), icon(QStyle.StandardPixmap.SP_MessageBoxInformation)
        )

        self.archive_button.clicked.connect(lambda: self.navigate_to.emit("archive_email"))
        self.search_button.clicked.connect(lambda: self.navigate_to.emit("search"))
        self.admin_button.clicked.connect(lambda: self.navigate_to.emit("admin"))
        self.guida_button.clicked.connect(lambda: self.navigate_to.emit("guida"))
        self.about_button.clicked.connect(lambda: self.navigate_to.emit("about"))

        grid.addWidget(self.archive_button, 0, 0)
        grid.addWidget(self.search_button, 0, 1)
        grid.addWidget(self.admin_button, 1, 0)
        grid.addWidget(self.guida_button, 1, 1)
        grid.addWidget(self.about_button, 2, 0)
        return box

    def _build_dashboard(self) -> QWidget:
        box = QGroupBox(self.tr("Dashboard"), self)
        layout = QVBoxLayout(box)
        form = QFormLayout()

        form.addRow(self.tr("Versione"), QLabel(app_version))
        form.addRow(
            self.tr("Archivio"),
            QLabel(self._archive.name if self._archive is not None else "—"),
        )
        form.addRow(
            self.tr("Path"),
            QLabel(str(self._data_dir) if self._data_dir is not None else "—"),
        )

        n_accounts = 0
        n_messages = 0
        if self._archive is not None:
            try:
                n_accounts = len(list(self._archive.db.list_accounts()))
                row = self._archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()
                n_messages = int(row[0]) if row is not None else 0
            except Exception:
                pass
        form.addRow(self.tr("Account"), QLabel(str(n_accounts)))
        form.addRow(self.tr("Messaggi"), QLabel(str(n_messages)))

        layout.addLayout(form)
        layout.addStretch(1)
        return box
