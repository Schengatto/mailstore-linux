"""Branded single-dialog account wizard.

Replaces the old multi-step AccountWizard with a single QDialog that shows the
provider brand color in a header bar and collects credentials in a compact form.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from mailstore.imap.client import ImapClient

if TYPE_CHECKING:
    from mailstore.imap.providers import Provider
    from mailstore.services.archive_service import Archive
    from mailstore.services.credential_service import CredentialService

_DEFAULT_BRAND_COLOR = "#2C5282"


class BrandedAccountWizard(QDialog):
    """Single-dialog account creation/edit with branded header."""

    def __init__(
        self,
        provider: Provider,
        archive: Archive,
        credential_service: CredentialService,
        parent: QWidget | None = None,
        *,
        account: dict | None = None,
        password: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._provider = provider
        self._archive = archive
        self._credential_service = credential_service
        self._account = account

        if account is not None:
            self.setWindowTitle(f"Modifica account - {provider.display_name}")
        else:
            self.setWindowTitle(f"Aggiungi account - {provider.display_name}")
        self.setMinimumWidth(480)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        # --- header ---
        self._header = QWidget()
        self._header.setAutoFillBackground(True)
        pal = self._header.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(self.header_color()))
        self._header.setPalette(pal)

        header_layout = QVBoxLayout(self._header)
        header_layout.setContentsMargins(16, 12, 16, 12)
        title = QLabel(provider.display_name)
        title.setObjectName("wizardHeaderTitle")
        header_layout.addWidget(title)
        root.addWidget(self._header)

        # --- body (stacked: basic / advanced) ---
        self._body = QStackedWidget()

        # page_basic
        page_basic = QWidget()
        form = QFormLayout(page_basic)

        self.display_name_edit = QLineEdit()
        self.display_name_edit.setPlaceholderText("Posta personale")
        form.addRow("Nome (visualizzato):", self.display_name_edit)

        self.host_edit = QLineEdit()
        if provider.imap_host is not None:
            self.host_edit.setText(provider.imap_host)
            self.host_edit.setReadOnly(True)
        form.addRow("Server IMAP:", self.host_edit)

        self.port_edit = QLineEdit(str(provider.imap_port))
        form.addRow("Porta:", self.port_edit)

        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("tu@example.com")
        form.addRow("Email completa:", self.username_edit)

        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Password:", self.password_edit)

        self._body.addWidget(page_basic)

        # page_advanced
        page_advanced = QWidget()
        adv_layout = QVBoxLayout(page_advanced)

        filter_group = QGroupBox("Filtro")
        filter_layout = QVBoxLayout(filter_group)
        filter_layout.addWidget(QLabel("Nessun filtro configurato."))
        adv_layout.addWidget(filter_group)

        conn_group = QGroupBox("Connessione")
        conn_layout = QFormLayout(conn_group)
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(5, 120)
        self.timeout_spin.setValue(30)
        self.timeout_spin.setSuffix(" s")
        conn_layout.addRow("Timeout:", self.timeout_spin)
        adv_layout.addWidget(conn_group)

        adv_layout.addStretch()
        self._body.addWidget(page_advanced)

        root.addWidget(self._body, 1)

        # --- status label ---
        self._status = QLabel()
        self._status.setProperty("cssClass", "error")
        self._status.setWordWrap(True)
        self._status.hide()
        root.addWidget(self._status)

        # --- buttons ---
        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(16, 8, 16, 12)

        self._adv_btn = QPushButton("< Impostazioni avanzate")
        self._adv_btn.clicked.connect(self._toggle_advanced)
        btn_layout.addWidget(self._adv_btn)

        btn_layout.addStretch()

        cancel_btn = QPushButton("Annulla")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Salva")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        btn_layout.addWidget(save_btn)

        root.addLayout(btn_layout)

        self._body.setCurrentIndex(0)

        # Pre-fill fields in edit mode
        if account is not None:
            self.display_name_edit.setText(account["display_name"])
            self.host_edit.setText(account["host"])
            self.host_edit.setReadOnly(False)
            self.port_edit.setText(str(account["port"]))
            self.username_edit.setText(account["username"])
        if password is not None:
            self.password_edit.setText(password)

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def header_color(self) -> str:
        """Return the brand color used for the header, or a default."""
        return self._provider.brand_color or _DEFAULT_BRAND_COLOR

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _toggle_advanced(self) -> None:
        cur = self._body.currentIndex()
        if cur == 0:
            self._body.setCurrentIndex(1)
            self._adv_btn.setText("> Impostazioni base")
        else:
            self._body.setCurrentIndex(0)
            self._adv_btn.setText("< Impostazioni avanzate")

    def _on_save(self) -> None:
        """Validate, test connection, persist account."""
        display_name = self.display_name_edit.text().strip()
        host = self.host_edit.text().strip()
        port_text = self.port_edit.text().strip()
        username = self.username_edit.text().strip()
        password = self.password_edit.text()

        # --- validation ---
        if not all([display_name, host, port_text, username, password]):
            self._show_error("Compila tutti i campi obbligatori.")
            return

        try:
            port = int(port_text)
        except ValueError:
            self._show_error("La porta deve essere un numero.")
            return

        # --- IMAP test ---
        try:
            client = ImapClient.connect(host=host, port=port, use_ssl=self._provider.use_ssl)
            client.login(username, password)
            client.list_folders()
            client.logout()
        except Exception as exc:
            self._show_error(f"Connessione fallita: {exc}")
            return

        # --- persist ---
        try:
            if self._account is not None:
                self._archive.db.update_account(
                    account_id=self._account["id"],
                    display_name=display_name,
                    host=host,
                    port=port,
                    use_ssl=self._provider.use_ssl,
                    username=username,
                )
                account_id = self._account["id"]
            else:
                account_id = self._archive.db.insert_account(
                    provider_id=self._provider.id,
                    display_name=display_name,
                    kind="imap",
                    host=host,
                    port=port,
                    use_ssl=self._provider.use_ssl,
                    username=username,
                )
            self._credential_service.set_password(account_id, username, password)
        except Exception as exc:
            self._show_error(f"Errore nel salvataggio: {exc}")
            return

        self.accept()

    def _show_error(self, msg: str) -> None:
        self._status.setText(msg)
        self._status.show()
