"""Modeless sync progress dialog with cancel.

Runs SyncService.run_blocking() on a QThread to keep the UI responsive,
forwarding progress to a QProgressBar via signals.
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from mailstore.imap.client import ImapClient
from mailstore.search.fts_index import FtsIndex
from mailstore.services.archive_service import Archive
from mailstore.services.credential_service import CredentialService
from mailstore.services.sync_service import SyncService


class _SyncWorker(QObject):
    progress = pyqtSignal(str, int, int)
    folder_done = pyqtSignal(str)
    finished = pyqtSignal(int, int, list)
    error = pyqtSignal(str)

    def __init__(
        self,
        archive: Archive,
        credential_service: CredentialService,
        account_ids: list[int],
    ) -> None:
        super().__init__()
        self.archive = archive
        self.credential_service = credential_service
        self.account_ids = account_ids
        self._cancel = False
        self._current_svc: SyncService | None = None

    def cancel(self) -> None:
        self._cancel = True
        if self._current_svc is not None:
            self._current_svc.cancel()

    def run(self) -> None:
        msgs = 0
        plac = 0
        errors: list[str] = []
        try:
            for aid in self.account_ids:
                if self._cancel:
                    break
                row = self.archive.db.get_account(aid)
                if row is None:
                    continue
                username = row["username"]
                password = self.credential_service.get_password(aid)
                client = ImapClient.connect(
                    host=row["host"],
                    port=int(row["port"]),
                    use_ssl=bool(row["use_ssl"]),
                )
                fts = FtsIndex(self.archive.db.conn)
                svc = SyncService(
                    db=self.archive.db,
                    blobs=self.archive.blobs,
                    fts=fts,
                    imap=client,
                    account_id=aid,
                    username=username,
                    password=password,
                    on_progress=lambda f, c, t: self.progress.emit(f, c, t),
                )
                self._current_svc = svc
                stats = svc.run_blocking()
                msgs += stats.messages_added
                plac += stats.placements_added
                errors.extend(stats.errors)
                self.folder_done.emit(row["display_name"])
        except Exception as e:
            self.error.emit(str(e))
        self.finished.emit(msgs, plac, errors)


class SyncProgressDialog(QDialog):
    def __init__(
        self,
        archive: Archive,
        credential_service: CredentialService,
        account_ids: list[int] | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Sincronizzazione in corso"))
        self.resize(520, 240)

        if account_ids is None:
            account_ids = [int(a["id"]) for a in archive.db.list_accounts()]

        self.label = QLabel(self.tr("Avvio..."))
        self.label.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.button_box.rejected.connect(self._on_cancel)

        layout = QVBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.bar)
        layout.addWidget(self.button_box)

        self._fatal_error: str | None = None

        self.thread = QThread(self)
        self.worker = _SyncWorker(archive, credential_service, account_ids)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_progress)
        self.worker.folder_done.connect(self._on_folder_done)
        self.worker.error.connect(self._on_error)
        self.worker.finished.connect(self._on_finished)
        self.thread.start()

    def _on_progress(self, folder: str, current: int, total: int) -> None:
        self.label.setText(
            self.tr("Cartella: {f} ({c}/{t})").format(f=folder, c=current, t=total)
        )
        self.bar.setRange(0, max(total, 1))
        self.bar.setValue(current)

    def _on_folder_done(self, name: str) -> None:
        self.label.setText(self.tr("Account completato: {n}").format(n=name))

    def _on_error(self, msg: str) -> None:
        # Record a fatal (unexpected) error so _on_finished can surface it.
        # We cannot just setText() here because the worker still emits
        # finished() right after, which would otherwise overwrite our label.
        self._fatal_error = msg
        self.label.setText(self.tr("Errore: {m}").format(m=msg))

    def _on_finished(self, added: int, placements: int, errors: list[str]) -> None:
        self.thread.quit()
        self.thread.wait()
        if self._fatal_error is not None:
            msg = self.tr(
                "Sincronizzazione interrotta da un errore:\n{e}"
            ).format(e=self._fatal_error)
        else:
            msg = self.tr(
                "Sincronizzazione completata.\nNuovi messaggi: {a}\nPlacements: {p}"
            ).format(a=added, p=placements)
        if errors:
            msg += "\n\n" + self.tr("Errori per cartella:") + "\n" + "\n".join(
                errors[:10]
            )
            if len(errors) > 10:
                msg += "\n" + self.tr("...e altri {n}").format(n=len(errors) - 10)
        self.label.setText(msg)
        self.button_box.clear()
        self.button_box.addButton(QDialogButtonBox.StandardButton.Close)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.accept)

    def _on_cancel(self) -> None:
        self.worker.cancel()
        self.label.setText(self.tr("Annullamento in corso..."))
