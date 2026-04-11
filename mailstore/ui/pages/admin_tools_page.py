"""AdminToolsPage: archive stats, maintenance actions, and security."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:
    from mailstore.services.archive_service import Archive
    from mailstore.services.credential_service import CredentialService


class AdminToolsPage(QWidget):
    """Archive statistics, maintenance tools, and security settings."""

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

        # --- Archivio stats ---
        archive_group = QGroupBox("Archivio")
        archive_form = QFormLayout(archive_group)
        self._path_label = QLabel()
        self._size_label = QLabel()
        self._messages_label = QLabel()
        self._blobs_label = QLabel()
        archive_form.addRow("Percorso:", self._path_label)
        archive_form.addRow("Dimensione:", self._size_label)
        archive_form.addRow("Messaggi:", self._messages_label)
        archive_form.addRow("Blob:", self._blobs_label)
        root.addWidget(archive_group)

        # --- Indice ricerca ---
        index_group = QGroupBox("Indice ricerca")
        index_layout = QHBoxLayout(index_group)
        self._fts_status_label = QLabel("—")
        index_layout.addWidget(self._fts_status_label)
        index_layout.addStretch()
        rebuild_btn = QPushButton("Ricostruisci indice")
        rebuild_btn.clicked.connect(self._on_rebuild_index)
        index_layout.addWidget(rebuild_btn)
        root.addWidget(index_group)

        # --- Manutenzione ---
        maint_group = QGroupBox("Manutenzione")
        maint_layout = QHBoxLayout(maint_group)
        integrity_btn = QPushButton("Verifica integrità DB")
        integrity_btn.clicked.connect(self.run_integrity_check)
        maint_layout.addWidget(integrity_btn)
        vacuum_btn = QPushButton("Compatta archivio")
        vacuum_btn.clicked.connect(self._on_vacuum)
        maint_layout.addWidget(vacuum_btn)
        maint_layout.addStretch()
        root.addWidget(maint_group)

        # --- Sicurezza ---
        sec_group = QGroupBox("Sicurezza")
        self._sec_layout = QHBoxLayout(sec_group)
        self._sec_layout.addStretch()
        root.addWidget(sec_group)
        self._rebuild_security_buttons()

        # --- Log output ---
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        root.addWidget(self.log)

        self._populate_archive_stats()

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def run_integrity_check(self) -> None:
        """Run PRAGMA integrity_check and append the result to the log."""
        try:
            row = self._archive.db.conn.execute("PRAGMA integrity_check").fetchone()
            result = row[0] if row else "unknown"
            self.log.append(f"Integrity check: {result}")
        except Exception as exc:
            self.log.append(f"Integrity check error: {exc}")

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_vacuum(self) -> None:
        try:
            self._archive.db.conn.execute("VACUUM")
            self.log.append("Compattazione completata.")
        except Exception as exc:
            self.log.append(f"Errore durante la compattazione: {exc}")

    def _on_change_master(self) -> None:
        if self._credential_service is None:
            return
        from mailstore.ui.dialogs.change_master_dialog import ChangeMasterDialog

        ChangeMasterDialog(self._credential_service, self).exec()

    def _on_enable_master(self) -> None:
        if self._credential_service is None:
            return
        from mailstore.ui.dialogs.set_master_dialog import SetMasterDialog

        if SetMasterDialog(self._credential_service, self).exec():
            self._rebuild_security_buttons()

    def _on_remove_master(self) -> None:
        if self._credential_service is None:
            return
        from mailstore.ui.dialogs.remove_master_dialog import RemoveMasterDialog

        if RemoveMasterDialog(self._credential_service, self).exec():
            self._rebuild_security_buttons()

    def _on_rebuild_index(self) -> None:
        self.log.append("Ricostruzione indice: funzionalità non ancora supportata.")

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _rebuild_security_buttons(self) -> None:
        """Rebuild security buttons based on current encryption state."""
        # Clear existing buttons (keep the trailing stretch)
        while self._sec_layout.count() > 1:
            item = self._sec_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if self._credential_service is None:
            return

        if self._credential_service.is_encrypted:
            change_btn = QPushButton("Cambia master password")
            change_btn.clicked.connect(self._on_change_master)
            self._sec_layout.insertWidget(0, change_btn)

            remove_btn = QPushButton("Rimuovi master password")
            remove_btn.clicked.connect(self._on_remove_master)
            self._sec_layout.insertWidget(1, remove_btn)
        else:
            enable_btn = QPushButton("Attiva master password")
            enable_btn.clicked.connect(self._on_enable_master)
            self._sec_layout.insertWidget(0, enable_btn)

    def _populate_archive_stats(self) -> None:
        self._path_label.setText(str(self._archive.root))

        # DB file size
        db_path = self._archive.root / "catalog.db"
        if db_path.is_file():
            size_bytes = db_path.stat().st_size
            if size_bytes < 1024:
                size_str = f"{size_bytes} B"
            elif size_bytes < 1024 * 1024:
                size_str = f"{size_bytes / 1024:.1f} KB"
            else:
                size_str = f"{size_bytes / (1024 * 1024):.1f} MB"
            self._size_label.setText(size_str)
        else:
            self._size_label.setText("—")

        # Message count
        try:
            row = self._archive.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()
            self._messages_label.setText(str(row[0]) if row else "0")
        except Exception:
            self._messages_label.setText("—")

        # Blob count
        blobs_dir = self._archive.root / "blobs"
        if blobs_dir.is_dir():
            count = sum(1 for _ in blobs_dir.rglob("*") if _.is_file())
            self._blobs_label.setText(str(count))
        else:
            self._blobs_label.setText("0")
