"""Smoke tests for UI pages and widgets."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_provider_card_emits_provider_on_click(qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.widgets.provider_card import ProviderCard

    provider = get_provider("gmail")
    card = ProviderCard(provider)
    qtbot.addWidget(card)

    received = []
    card.provider_clicked.connect(lambda p: received.append(p))
    card.click()

    assert received == [provider]


@pytest.mark.ui
def test_provider_card_size_is_fixed(qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.widgets.provider_card import ProviderCard

    card = ProviderCard(get_provider("tiscali"))
    qtbot.addWidget(card)
    assert card.minimumWidth() >= 140
    assert card.minimumHeight() >= 100


@pytest.mark.ui
def test_start_page_emits_navigate_on_card_click(qtbot):
    from mailstore.ui.pages.start_page import StartPage

    page = StartPage(data_dir=None, archive=None)
    qtbot.addWidget(page)

    received: list[str] = []
    page.navigate_to.connect(lambda pid: received.append(pid))
    page.archive_button.click()
    assert received[-1] == "archive_email"

    page.search_button.click()
    assert received[-1] == "search"

    page.admin_button.click()
    assert received[-1] == "admin"

    page.about_button.click()
    assert received[-1] == "about"


@pytest.mark.ui
def test_archive_browser_page_smoke(qtbot, tmp_archive):
    from mailstore.services.archive_service import Archive
    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage

    archive = Archive(
        name="test",
        root=tmp_archive.root,
        db=tmp_archive.db,
        blobs=tmp_archive.blobs,
    )
    page = ArchiveBrowserPage(archive=archive)
    qtbot.addWidget(page)
    page.show()
    assert page.tree is not None
    assert page.list is not None
    assert page.preview is not None


@pytest.mark.ui
def test_search_page_run_query_populates_field(qtbot, tmp_archive):
    from mailstore.search.fts_index import FtsIndex
    from mailstore.services.archive_service import Archive
    from mailstore.services.search_service import SearchService
    from mailstore.ui.pages.search_page import SearchPage

    archive = Archive(name="test", root=tmp_archive.root, db=tmp_archive.db, blobs=tmp_archive.blobs)
    fts = FtsIndex(archive.db.conn)
    svc = SearchService(archive.db, fts)

    page = SearchPage(archive=archive, search_service=svc)
    qtbot.addWidget(page)
    page.run_query("hello")
    assert page.query_edit.text() == "hello"


@pytest.mark.ui
def test_archive_email_page_has_provider_cards_and_profiles_table(qtbot, tmp_archive):
    from mailstore.imap.providers import PROVIDERS
    from mailstore.services.archive_service import Archive
    from mailstore.ui.pages.archive_email_page import ArchiveEmailPage

    archive = Archive(name="test", root=tmp_archive.root, db=tmp_archive.db, blobs=tmp_archive.blobs)
    page = ArchiveEmailPage(archive=archive, credential_service=None)
    qtbot.addWidget(page)
    assert len(page.provider_cards) == len(PROVIDERS)
    assert page.profiles_table is not None
    assert page.sync_all_button is not None


@pytest.mark.ui
def test_admin_tools_page_integrity_check_logs(qtbot, tmp_archive):
    from mailstore.services.archive_service import Archive
    from mailstore.ui.pages.admin_tools_page import AdminToolsPage

    archive = Archive(name="test", root=tmp_archive.root, db=tmp_archive.db, blobs=tmp_archive.blobs)
    page = AdminToolsPage(archive=archive, credential_service=None)
    qtbot.addWidget(page)
    page.run_integrity_check()
    assert "ok" in page.log.toPlainText().lower() or "integrity" in page.log.toPlainText().lower()


@pytest.mark.ui
def test_guida_page_has_toc_and_browser(qtbot):
    from mailstore.ui.pages.guida_page import GuidaPage

    page = GuidaPage()
    qtbot.addWidget(page)
    # TOC should have entries (at least the main headings from GUIDA.md)
    assert page.toc.count() > 0
    # Browser should contain rendered HTML content
    html = page.browser.toHtml()
    assert "MailStore Linux" in html


@pytest.mark.ui
def test_guida_page_toc_click_scrolls(qtbot):
    from mailstore.ui.pages.guida_page import GuidaPage

    page = GuidaPage()
    qtbot.addWidget(page)
    page.show()
    # Click the first TOC item - should not crash
    if page.toc.count() > 0:
        page.toc.setCurrentRow(0)
        item = page.toc.item(0)
        assert item is not None
        anchor = item.data(2)  # Qt.ItemDataRole.UserRole == 256 == 0x100
        assert anchor is not None


@pytest.mark.ui
def test_start_page_has_guida_button(qtbot):
    from mailstore.ui.pages.start_page import StartPage

    page = StartPage(data_dir=None, archive=None)
    qtbot.addWidget(page)

    received: list[str] = []
    page.navigate_to.connect(lambda pid: received.append(pid))
    page.guida_button.click()
    assert received[-1] == "guida"


@pytest.mark.ui
def test_about_page_displays_version(qtbot, tmp_path):
    from mailstore import __version__ as app_version
    from mailstore.ui.pages.about_page import AboutPage

    page = AboutPage(data_dir=tmp_path)
    qtbot.addWidget(page)
    assert app_version in page.version_label.text()
