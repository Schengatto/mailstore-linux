"""Smoke test for the rewritten MainWindow shell."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_main_window_opens(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow
    from mailstore.ui.pages.start_page import StartPage

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir)
    archive_svc = ArchiveService(data_dir)

    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)
    win.show()

    assert win.current_archive is not None
    assert isinstance(win.stack.currentWidget(), StartPage)
    assert win.navigator is not None


@pytest.mark.ui
def test_print_action_exists_in_file_menu(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir)
    archive_svc = ArchiveService(data_dir)

    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)

    file_menu = win.menuBar().actions()[0].menu()
    action_texts = [a.text() for a in file_menu.actions()]
    assert any("Stampa" in t for t in action_texts)


@pytest.mark.ui
def test_print_action_disabled_by_default(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir)
    archive_svc = ArchiveService(data_dir)

    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)

    assert not win._print_action.isEnabled()
