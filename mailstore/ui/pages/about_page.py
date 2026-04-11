"""AboutPage: version, paths, credits, links."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFormLayout, QLabel, QVBoxLayout, QWidget

from mailstore import __version__ as app_version


class AboutPage(QWidget):
    def __init__(self, data_dir: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        title = QLabel("<h1>MailStore Linux</h1>", self)
        title.setTextFormat(Qt.TextFormat.RichText)

        self.version_label = QLabel(self.tr("Versione: ") + app_version, self)

        form = QFormLayout()
        form.addRow(self.tr("Dati"), QLabel(str(data_dir)))
        form.addRow(
            self.tr("Documenti"),
            QLabel("GUIDA.md · README.md · docs/"),
        )

        credits = QLabel(
            self.tr("Sviluppato come alternativa libera a MailStore Home."),
            self,
        )
        credits.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(self.version_label)
        layout.addLayout(form)
        layout.addWidget(credits)
        layout.addStretch(1)
