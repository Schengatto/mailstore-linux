"""Dialog to remove master password (migrate encrypted → plaintext)."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mailstore.services.credential_service import (
    CredentialService,
    InvalidMasterPassword,
)


class RemoveMasterDialog(QDialog):
    def __init__(self, creds: CredentialService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.creds = creds
        self.setWindowTitle(self.tr("Rimuovi master password"))

        root = QVBoxLayout(self)

        info = QLabel(
            self.tr(
                "Le credenziali verranno salvate in chiaro.\n"
                "Chiunque abbia accesso al filesystem potrà leggerle."
            )
        )
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(self.tr("Password attuale:"), self.pw)
        root.addLayout(form)

        ok_btn = QPushButton(self.tr("Rimuovi"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)
        root.addWidget(ok_btn)

    def _on_submit(self) -> None:
        try:
            self.creds.remove_master_password(self.pw.text())
        except InvalidMasterPassword:
            QMessageBox.critical(
                self,
                self.tr("Password errata"),
                self.tr("La password inserita non e' corretta."),
            )
            return
        QMessageBox.information(
            self,
            self.tr("Fatto"),
            self.tr("Master password rimossa. Le credenziali sono ora in chiaro."),
        )
        self.accept()
