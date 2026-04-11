"""Dialog to enable master password (migrate plaintext → encrypted)."""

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

from mailstore.services.credential_service import CredentialService


class SetMasterDialog(QDialog):
    MIN_LEN = 8

    def __init__(self, creds: CredentialService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.creds = creds
        self.setWindowTitle(self.tr("Attiva master password"))

        root = QVBoxLayout(self)

        info = QLabel(
            self.tr(
                "Imposta una master password per cifrare le credenziali "
                "dei tuoi account email.\n"
                "Non viene salvata su disco. Se la dimentichi, dovrai "
                "re-inserire le password degli account."
            )
        )
        info.setWordWrap(True)
        root.addWidget(info)

        form = QFormLayout()
        self.pw1 = QLineEdit()
        self.pw1.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw2 = QLineEdit()
        self.pw2.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(self.tr("Nuova password:"), self.pw1)
        form.addRow(self.tr("Conferma password:"), self.pw2)
        root.addLayout(form)

        ok_btn = QPushButton(self.tr("Attiva"))
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_submit)
        root.addWidget(ok_btn)

    def _on_submit(self) -> None:
        pw = self.pw1.text()
        if len(pw) < self.MIN_LEN:
            QMessageBox.warning(
                self,
                self.tr("Password troppo corta"),
                self.tr(
                    "La master password deve avere almeno %1 caratteri."
                ).replace("%1", str(self.MIN_LEN)),
            )
            return
        if pw != self.pw2.text():
            QMessageBox.warning(
                self,
                self.tr("Password non corrispondenti"),
                self.tr("Le due password inserite non coincidono."),
            )
            return
        self.creds.set_master_password(pw)
        QMessageBox.information(
            self,
            self.tr("Fatto"),
            self.tr(
                "Master password attivata. Al prossimo avvio dovrai inserirla."
            ),
        )
        self.accept()
