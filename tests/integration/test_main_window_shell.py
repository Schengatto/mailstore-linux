"""Integration tests for MainWindow shell (navigator + stack)."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_main_window_shell_boots_and_shows_start_page(qtbot, tmp_path):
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

    assert isinstance(win.stack.currentWidget(), StartPage)


@pytest.mark.ui
def test_main_window_navigator_switches_pages(qtbot, tmp_path):
    from mailstore.services.archive_service import ArchiveService
    from mailstore.services.credential_service import CredentialService
    from mailstore.ui.main_window import MainWindow
    from mailstore.ui.pages.about_page import AboutPage
    from mailstore.ui.pages.admin_tools_page import AdminToolsPage
    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage
    from mailstore.ui.pages.archive_email_page import ArchiveEmailPage
    from mailstore.ui.pages.search_page import SearchPage
    from mailstore.ui.pages.start_page import StartPage

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    creds = CredentialService(data_dir)
    archive_svc = ArchiveService(data_dir)
    win = MainWindow(data_dir, archive_svc, creds)
    qtbot.addWidget(win)
    win.show()

    expectations = {
        "start": StartPage,
        "browser": ArchiveBrowserPage,
        "search": SearchPage,
        "archive_email": ArchiveEmailPage,
        "admin": AdminToolsPage,
        "about": AboutPage,
    }
    for page_id, cls in expectations.items():
        win.navigate(page_id, {})
        assert isinstance(win.stack.currentWidget(), cls), f"page_id={page_id}"
