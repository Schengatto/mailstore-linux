"""Master password unlock dialog."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from mailstore.services.credential_service import CredentialService


class UnlockDialog(QDialog):
    MAX_ATTEMPTS = 3

    def __init__(self, creds: CredentialService) -> None:
        super().__init__()
        self.creds = creds
        self._attempts = 0
        self.setWindowTitle(self.tr("MailStore Linux - Sblocca"))
        self.setModal(True)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        title = QLabel(self.tr("Inserisci la master password"))
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        info = QLabel(
            self.tr("Inserisci la master password per accedere all'archivio.")
        )
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        self.pw1 = QLineEdit()
        self.pw1.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(self.tr("Master password:"), self.pw1)
        root.addLayout(form)

        ok_btn = QPushButton(self.tr("Sblocca"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)
        root.addWidget(ok_btn)

    def _on_submit(self) -> None:
        pw = self.pw1.text()
        if self.creds.unlock(pw):
            self.accept()
            return
        self._attempts += 1
        if self._attempts >= self.MAX_ATTEMPTS:
            QMessageBox.critical(
                self,
                self.tr("Troppi tentativi"),
                self.tr("Master password sbagliata 3 volte. L'app verra' chiusa."),
            )
            self.reject()
            return
        QMessageBox.warning(
            self,
            self.tr("Password sbagliata"),
            self.tr("Master password non corretta. Tentativi rimasti: %1").replace(
                "%1", str(self.MAX_ATTEMPTS - self._attempts)
            ),
        )
        self.pw1.clear()
        self.pw1.setFocus()
