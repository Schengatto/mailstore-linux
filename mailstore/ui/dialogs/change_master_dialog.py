"""Change master password dialog."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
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


class ChangeMasterDialog(QDialog):
    MIN_LEN = 8

    def __init__(self, creds: CredentialService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.creds = creds
        self.setWindowTitle(self.tr("Cambia master password"))

        self.old = QLineEdit()
        self.old.setEchoMode(QLineEdit.EchoMode.Password)
        self.new1 = QLineEdit()
        self.new1.setEchoMode(QLineEdit.EchoMode.Password)
        self.new2 = QLineEdit()
        self.new2.setEchoMode(QLineEdit.EchoMode.Password)

        form = QFormLayout()
        form.addRow(self.tr("Password attuale:"), self.old)
        form.addRow(self.tr("Nuova password:"), self.new1)
        form.addRow(self.tr("Conferma nuova:"), self.new2)

        ok_btn = QPushButton(self.tr("Cambia"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)

        root = QVBoxLayout(self)
        root.addLayout(form)
        root.addWidget(ok_btn)

    def _on_submit(self) -> None:
        new = self.new1.text()
        if len(new) < self.MIN_LEN:
            QMessageBox.warning(
                self,
                self.tr("Password troppo corta"),
                self.tr("La password deve avere almeno %1 caratteri.").replace(
                    "%1", str(self.MIN_LEN)
                ),
            )
            return
        if new != self.new2.text():
            QMessageBox.warning(
                self,
                self.tr("Password non corrispondenti"),
                self.tr("Le due nuove password non coincidono."),
            )
            return
        try:
            self.creds.change_master_password(self.old.text(), new)
        except InvalidMasterPassword:
            QMessageBox.critical(
                self,
                self.tr("Password attuale errata"),
                self.tr("La password attuale e' sbagliata."),
            )
            return
        QMessageBox.information(
            self,
            self.tr("Fatto"),
            self.tr("Master password aggiornata."),
        )
        self.accept()
