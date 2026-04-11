"""Entry point: bootstrap data dir, services, run Qt event loop."""

from __future__ import annotations

import sys

from PyQt6.QtCore import QLocale, QTranslator
from PyQt6.QtWidgets import QApplication

from mailstore.paths import resolve_data_dir
from mailstore.services.archive_service import ArchiveService
from mailstore.services.credential_service import CredentialService


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("MailStore Linux")
    app.setOrganizationName("MailStore Linux")

    # i18n: load Italian by default, fallback to English.
    translator = QTranslator()
    locale = QLocale.system().name()
    if locale.startswith("it") or locale == "C":
        if translator.load(":/translations/it.qm"):
            app.installTranslator(translator)
    elif translator.load(f":/translations/{locale[:2]}.qm"):
        app.installTranslator(translator)

    data_dir = resolve_data_dir()
    archive_service = ArchiveService(data_dir)
    credential_service = CredentialService(data_dir)

    from mailstore.ui.main_window import MainWindow

    if credential_service.is_encrypted:
        from mailstore.ui.dialogs.unlock_dialog import UnlockDialog

        unlock = UnlockDialog(credential_service)
        if not unlock.exec():
            return 0
    else:
        credential_service.load()

    window = MainWindow(
        data_dir=data_dir,
        archive_service=archive_service,
        credential_service=credential_service,
    )

    from mailstore.ui.theme_manager import ThemeManager

    theme_mgr = ThemeManager(window.current_archive.db)
    theme_mgr.apply()
    window.set_theme_manager(theme_mgr)

    window.show()
    code = app.exec()
    # Ensure all resources are released and the process exits cleanly.
    if window.current_archive is not None:
        window.current_archive.close()
    sys.exit(code)
