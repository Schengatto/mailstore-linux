"""ArchiveEmailPage: provider tiles grid, sync button, and profiles table."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mailstore.imap.providers import PROVIDERS
from mailstore.ui.widgets.provider_card import ProviderCard

if TYPE_CHECKING:
    from mailstore.imap.providers import Provider
    from mailstore.services.archive_service import Archive
    from mailstore.services.credential_service import CredentialService

_COLS_PER_ROW = 4
_TABLE_HEADERS = ["Nome", "Email", "Server", "Ultima sincro", "Stato", ""]


class ArchiveEmailPage(QWidget):
    """Page showing provider cards, a sync-all button, and a profiles table."""

    accounts_changed = pyqtSignal()
    sync_all_requested = pyqtSignal()
    sync_one_requested = pyqtSignal(int)
    account_removed = pyqtSignal(int)

    def __init__(
        self,
        archive: Archive,
        credential_service: CredentialService | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._archive = archive
        self._credential_service = credential_service

        root = QVBoxLayout(self)

        # --- Provider cards grid ---
        providers_group = QGroupBox("Aggiungi nuovo archivio email")
        grid = QGridLayout(providers_group)
        self.provider_cards: list[ProviderCard] = []
        for idx, provider in enumerate(PROVIDERS):
            card = ProviderCard(provider, self)
            card.provider_clicked.connect(self._on_provider_clicked)
            row, col = divmod(idx, _COLS_PER_ROW)
            grid.addWidget(card, row, col)
            self.provider_cards.append(card)
        for col in range(_COLS_PER_ROW):
            grid.setColumnStretch(col, 1)
        root.addWidget(providers_group)

        # --- Action row ---
        action_row = QHBoxLayout()
        action_row.addStretch()
        self.sync_all_button = QPushButton("Sincronizza tutti gli account")
        self.sync_all_button.setProperty("cssClass", "primary")
        style = self.style()
        if style is not None:
            self.sync_all_button.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
        self.sync_all_button.clicked.connect(self.sync_all_requested.emit)
        action_row.addWidget(self.sync_all_button)
        root.addLayout(action_row)

        # --- Profiles table ---
        profiles_group = QGroupBox("Profili configurati")
        profiles_layout = QVBoxLayout(profiles_group)
        self.profiles_table = QTableWidget()
        self.profiles_table.setColumnCount(len(_TABLE_HEADERS))
        self.profiles_table.setHorizontalHeaderLabels(_TABLE_HEADERS)
        header = self.profiles_table.horizontalHeader()
        if header is not None:
            header.setStretchLastSection(False)
            # Only the Email column stretches; others size to their content so
            # the action-buttons column keeps enough room for its widgets.
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.profiles_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.profiles_table.cellDoubleClicked.connect(self._on_row_double_clicked)
        profiles_layout.addWidget(self.profiles_table)
        root.addWidget(profiles_group)

        self.refresh_profiles_table()

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def refresh_profiles_table(self) -> None:
        """Rebuild the profiles table from the database."""
        accounts = self._archive.db.list_accounts()
        self.profiles_table.setRowCount(len(accounts))
        for row_idx, acct in enumerate(accounts):
            self.profiles_table.setItem(row_idx, 0, QTableWidgetItem(acct["display_name"]))
            self.profiles_table.setItem(row_idx, 1, QTableWidgetItem(acct["username"]))
            self.profiles_table.setItem(row_idx, 2, QTableWidgetItem(acct["host"]))
            last_sync = acct["last_sync_at"]
            if last_sync:
                from datetime import datetime
                sync_str = datetime.fromtimestamp(int(last_sync)).strftime("%d/%m/%Y %H:%M")
            else:
                sync_str = ""
            self.profiles_table.setItem(row_idx, 3, QTableWidgetItem(sync_str))
            self.profiles_table.setItem(row_idx, 4, QTableWidgetItem(""))

            # Action buttons cell
            account_id = acct["id"]
            cell_widget = QWidget()
            cell_layout = QHBoxLayout(cell_widget)
            cell_layout.setContentsMargins(2, 2, 2, 2)

            sync_btn = QPushButton("Sincronizza")
            style = self.style()
            if style is not None:
                sync_btn.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
            sync_btn.clicked.connect(lambda _checked, aid=account_id: self.sync_one_requested.emit(aid))
            cell_layout.addWidget(sync_btn)

            edit_btn = QPushButton("Modifica")
            if style is not None:
                edit_btn.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))
            edit_btn.clicked.connect(lambda _checked, aid=account_id: self._on_edit(aid))
            cell_layout.addWidget(edit_btn)

            remove_btn = QPushButton("Rimuovi")
            remove_btn.setProperty("cssClass", "danger")
            if style is not None:
                remove_btn.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
            remove_btn.clicked.connect(lambda _checked, aid=account_id: self._on_remove(aid))
            cell_layout.addWidget(remove_btn)

            self.profiles_table.setCellWidget(row_idx, 5, cell_widget)

        self.profiles_table.resizeRowsToContents()
        # Make rows 50% taller so action buttons are fully legible.
        for row_idx in range(self.profiles_table.rowCount()):
            current_height = self.profiles_table.rowHeight(row_idx)
            self.profiles_table.setRowHeight(row_idx, int(current_height * 1.5))
        self.profiles_table.resizeColumnToContents(5)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_provider_clicked(self, provider: Provider) -> None:
        from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

        if self._credential_service is None:
            return
        wizard = BrandedAccountWizard(
            provider=provider,
            archive=self._archive,
            credential_service=self._credential_service,
            parent=self,
        )
        if wizard.exec() == BrandedAccountWizard.DialogCode.Accepted:
            self.refresh_profiles_table()
            self.accounts_changed.emit()

    def _on_row_double_clicked(self, row: int, _column: int) -> None:
        accounts = self._archive.db.list_accounts()
        if row < len(accounts):
            self._on_edit(accounts[row]["id"])

    def _on_edit(self, account_id: int) -> None:
        from mailstore.imap.providers import get_provider
        from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

        if self._credential_service is None:
            return
        account = self._archive.db.get_account(account_id)
        if account is None:
            return
        try:
            password = self._credential_service.get_password(account_id)
        except Exception:
            password = None
        try:
            provider = get_provider(account["provider_id"])
        except KeyError:
            return
        wizard = BrandedAccountWizard(
            provider=provider,
            archive=self._archive,
            credential_service=self._credential_service,
            parent=self,
            account=dict(account),
            password=password or "",
        )
        if wizard.exec() == BrandedAccountWizard.DialogCode.Accepted:
            self.refresh_profiles_table()
            self.accounts_changed.emit()

    def _on_remove(self, account_id: int) -> None:
        reply = QMessageBox.question(
            self,
            "Conferma rimozione",
            "Rimuovere questo account?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self._archive.db.delete_account(account_id)
            if self._credential_service is not None:
                self._credential_service.remove_password(account_id)
        except Exception:
            pass
        self.refresh_profiles_table()
        self.account_removed.emit(account_id)
        self.accounts_changed.emit()
