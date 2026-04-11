"""Main window: navigator + stacked pages shell."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtGui import QAction, QCloseEvent, QKeySequence
from PyQt6.QtWidgets import (
    QMainWindow,
    QSplitter,
    QStackedWidget,
    QWidget,
)

from mailstore.search.fts_index import FtsIndex
from mailstore.services.archive_service import Archive, ArchiveService
from mailstore.services.credential_service import CredentialService
from mailstore.services.search_service import SearchService
from mailstore.ui.dialogs.sync_progress_dialog import SyncProgressDialog
from mailstore.ui.navigator.navigator_widget import NavigatorWidget
from mailstore.ui.pages.about_page import AboutPage
from mailstore.ui.pages.guida_page import GuidaPage
from mailstore.ui.pages.admin_tools_page import AdminToolsPage
from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage
from mailstore.ui.pages.archive_email_page import ArchiveEmailPage
from mailstore.ui.pages.search_page import SearchPage
from mailstore.ui.pages.start_page import StartPage
from mailstore.ui.theme_manager import ThemeManager
from mailstore.ui.widgets.message_preview import MessagePreview

_DEFAULT_ARCHIVE_NAME = "default"


class MainWindow(QMainWindow):
    def __init__(
        self,
        data_dir: Path,
        archive_service: ArchiveService,
        credential_service: CredentialService,
    ) -> None:
        super().__init__()
        self.setWindowTitle(self.tr("MailStore Linux"))
        self.resize(1200, 780)

        self.data_dir = data_dir
        self.archive_service = archive_service
        self.credential_service = credential_service
        self.current_archive: Archive | None = None

        self._open_or_create_default_archive()

        self._build_menu()
        self._build_central()
        self.statusBar().showMessage(self.tr("Pronto"))

        self.navigate("start", {})

    def _open_or_create_default_archive(self) -> None:
        try:
            self.current_archive = self.archive_service.open(_DEFAULT_ARCHIVE_NAME)
        except Exception:
            self.current_archive = self.archive_service.create(_DEFAULT_ARCHIVE_NAME)

    def _build_menu(self) -> None:
        bar = self.menuBar()
        file_menu = bar.addMenu(self.tr("&File"))

        self._print_action = QAction(self.tr("&Stampa"), self)
        self._print_action.setShortcut(QKeySequence("Ctrl+P"))
        self._print_action.setEnabled(False)
        self._print_action.triggered.connect(self._on_print)
        file_menu.addAction(self._print_action)

        file_menu.addSeparator()

        quit_act = QAction(self.tr("&Esci"), self)
        quit_act.setShortcut(QKeySequence("Ctrl+Q"))
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

        help_menu = bar.addMenu(self.tr("&Aiuto"))
        guida_act = QAction(self.tr("&Guida utente"), self)
        guida_act.setShortcut(QKeySequence("F1"))
        guida_act.triggered.connect(lambda: self.navigate("guida", {}))
        help_menu.addAction(guida_act)
        help_menu.addSeparator()
        about_act = QAction(self.tr("&Informazioni"), self)
        about_act.triggered.connect(lambda: self.navigate("about", {}))
        help_menu.addAction(about_act)

    def _build_central(self) -> None:
        archive = self.current_archive
        assert archive is not None

        fts = FtsIndex(archive.db.conn)
        search_service = SearchService(archive.db, fts)

        self.navigator = NavigatorWidget(self)
        self.navigator.populate(archive)
        self.navigator.navigation_requested.connect(self._on_navigation_requested)

        self.stack = QStackedWidget(self)
        self._pages: dict[str, QWidget] = {}

        start = StartPage(self.data_dir, archive)
        start.navigate_to.connect(lambda pid: self.navigate(pid, {}))
        self._pages["start"] = start

        browser = ArchiveBrowserPage(archive)
        self._pages["browser"] = browser

        search = SearchPage(archive, search_service)
        self._pages["search"] = search

        browser.preview.print_available_changed.connect(
            lambda available: self._update_print_action()
        )
        search.preview.print_available_changed.connect(
            lambda available: self._update_print_action()
        )

        archive_email = ArchiveEmailPage(archive, self.credential_service)
        archive_email.accounts_changed.connect(self._on_accounts_changed)
        archive_email.sync_all_requested.connect(self._on_sync_all)
        archive_email.sync_one_requested.connect(self._on_sync_one)
        self._pages["archive_email"] = archive_email

        admin = AdminToolsPage(archive, self.credential_service)
        self._pages["admin"] = admin

        guida = GuidaPage()
        self._pages["guida"] = guida

        about = AboutPage(self.data_dir)
        self._pages["about"] = about

        for page in self._pages.values():
            self.stack.addWidget(page)

        self.stack.currentChanged.connect(lambda _: self._update_print_action())

        splitter = QSplitter(self)
        splitter.addWidget(self.navigator)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([240, 960])
        self.setCentralWidget(splitter)

    def navigate(self, page_id: str, context: dict) -> None:
        page = self._pages.get(page_id)
        if page is None:
            return
        if self.stack.currentWidget() is not page:
            self.stack.setCurrentWidget(page)
        if page_id == "browser" and "account_id" in context and "folder_id" in context:
            browser = self._pages["browser"]
            assert isinstance(browser, ArchiveBrowserPage)
            browser.show_folder(int(context["account_id"]), int(context["folder_id"]))
        elif page_id == "search" and "query" in context:
            search = self._pages["search"]
            assert isinstance(search, SearchPage)
            search.run_query(str(context["query"]))

    def _on_navigation_requested(self, page_id: str, context: dict) -> None:
        self.navigate(page_id, context)

    def _on_accounts_changed(self) -> None:
        self.navigator.refresh_archive_subtree(self.current_archive)
        browser = self._pages.get("browser")
        if isinstance(browser, ArchiveBrowserPage):
            browser.refresh(self.current_archive)

    def _on_sync_all(self) -> None:
        if self.current_archive is None:
            return
        dlg = SyncProgressDialog(
            archive=self.current_archive,
            credential_service=self.credential_service,
            account_ids=None,
            parent=self,
        )
        dlg.exec()
        self._on_accounts_changed()

    def set_theme_manager(self, theme_mgr: ThemeManager) -> None:
        """Store the theme manager and wire up the toggle action."""
        self._theme_mgr = theme_mgr
        bar = self.menuBar()
        help_menu = bar.actions()[-1].menu()
        if help_menu is not None:
            toggle_act = QAction(self.tr("Cambia &tema"), self)
            toggle_act.setShortcut(QKeySequence("Ctrl+T"))
            toggle_act.triggered.connect(theme_mgr.toggle)
            help_menu.addAction(toggle_act)

    def _get_active_preview(self) -> MessagePreview | None:
        """Return the MessagePreview of the current page, if any."""
        page = self.stack.currentWidget()
        preview = getattr(page, "preview", None)
        if isinstance(preview, MessagePreview):
            return preview
        return None

    def _update_print_action(self) -> None:
        preview = self._get_active_preview()
        self._print_action.setEnabled(
            preview is not None and preview._has_message
        )

    def _on_print(self) -> None:
        preview = self._get_active_preview()
        if preview is not None:
            preview.print_message()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.current_archive is not None:
            self.current_archive.close()
        super().closeEvent(event)

    def _on_sync_one(self, account_id: int) -> None:
        if self.current_archive is None:
            return
        dlg = SyncProgressDialog(
            archive=self.current_archive,
            credential_service=self.credential_service,
            account_ids=[account_id],
            parent=self,
        )
        dlg.exec()
        self._on_accounts_changed()
