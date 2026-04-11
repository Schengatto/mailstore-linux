"""Unit tests for NavigatorModel."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")

from mailstore.ui.navigator.navigator_model import (
    KIND_ACCOUNT,
    KIND_ARCHIVE_ROOT,
    KIND_FOLDER,
    KIND_PAGE,
    ROLE_ACCOUNT_ID,
    ROLE_FOLDER_ID,
    ROLE_KIND,
    ROLE_PAGE,
    NavigatorModel,
)


class _FakeDb:
    def __init__(self, accounts, folders_by_account):
        self._accounts = accounts
        self._folders = folders_by_account

    def list_accounts(self):
        return self._accounts

    def list_folders(self, account_id):
        return self._folders.get(account_id, [])

    @property
    def conn(self):
        class _C:
            def execute(self, *_args, **_kw):
                class _R:
                    def fetchone(self):
                        return (0,)
                return _R()
        return _C()


class _FakeArchive:
    def __init__(self, name, db):
        self.name = name
        self.db = db


def _archive_with(accounts, folders):
    return _FakeArchive("default", _FakeDb(accounts, folders))


@pytest.mark.ui
def test_navigator_model_builds_action_entries(qtbot):
    m = NavigatorModel()
    m.populate(_archive_with([], {}))
    root = m.invisibleRootItem()
    labels = [root.child(i).text() for i in range(root.rowCount())]
    # Five action entries + one archive-root subtree
    assert "Start Page" in labels[0]
    assert any("archivio" in label.lower() for label in labels)
    assert any("cerca email" in label.lower() for label in labels)
    assert any("archivia email" in label.lower() for label in labels)
    assert any("strumenti" in label.lower() for label in labels)
    assert any("informazioni" in label.lower() for label in labels)


@pytest.mark.ui
def test_navigator_model_action_entries_have_page_role(qtbot):
    m = NavigatorModel()
    m.populate(_archive_with([], {}))
    root = m.invisibleRootItem()
    for i in range(root.rowCount()):
        item = root.child(i)
        kind = item.data(ROLE_KIND)
        if kind == KIND_PAGE:
            assert item.data(ROLE_PAGE) in {
                "start",
                "search",
                "archive_email",
                "admin",
                "about",
            }
        elif kind == KIND_ARCHIVE_ROOT:
            assert item.data(ROLE_PAGE) == "browser"


@pytest.mark.ui
def test_navigator_model_populates_account_folder_subtree(qtbot):
    accounts = [
        {"id": 1, "display_name": "A1", "provider_id": "gmail"},
        {"id": 2, "display_name": "A2", "provider_id": "tiscali"},
    ]
    folders = {
        1: [
            {"id": 10, "path": "INBOX"},
            {"id": 11, "path": "INBOX/Sub"},
            {"id": 12, "path": "Sent"},
        ],
        2: [
            {"id": 20, "path": "INBOX"},
            {"id": 21, "path": "Trash"},
            {"id": 22, "path": "Junk"},
        ],
    }
    m = NavigatorModel()
    m.populate(_archive_with(accounts, folders))

    # Find archive root
    root = m.invisibleRootItem()
    archive_root = None
    for i in range(root.rowCount()):
        if root.child(i).data(ROLE_KIND) == KIND_ARCHIVE_ROOT:
            archive_root = root.child(i)
            break
    assert archive_root is not None
    assert archive_root.rowCount() == 2  # 2 accounts

    acct1 = archive_root.child(0)
    assert acct1.data(ROLE_KIND) == KIND_ACCOUNT
    assert acct1.data(ROLE_ACCOUNT_ID) == 1
    assert acct1.rowCount() == 2  # INBOX + Sent (INBOX/Sub is nested)

    inbox = acct1.child(0)
    assert inbox.data(ROLE_KIND) == KIND_FOLDER
    assert inbox.data(ROLE_FOLDER_ID) == 10
    assert inbox.rowCount() == 1  # nested Sub


@pytest.mark.ui
def test_navigator_model_refresh_rebuilds_archive_subtree_only(qtbot):
    m = NavigatorModel()
    m.populate(_archive_with([], {}))
    action_count_before = m.invisibleRootItem().rowCount()

    m.refresh_archive_subtree(
        _archive_with(
            [{"id": 1, "display_name": "A1", "provider_id": "gmail"}],
            {1: [{"id": 10, "path": "INBOX"}]},
        )
    )
    assert m.invisibleRootItem().rowCount() == action_count_before
    # Find archive root and assert it has the new account
    root = m.invisibleRootItem()
    for i in range(root.rowCount()):
        if root.child(i).data(ROLE_KIND) == KIND_ARCHIVE_ROOT:
            assert root.child(i).rowCount() == 1
            return
    raise AssertionError("archive root not found")


@pytest.mark.ui
def test_navigator_widget_emits_page_signal_on_action_entry(qtbot):
    from mailstore.ui.navigator.navigator_widget import NavigatorWidget

    w = NavigatorWidget()
    qtbot.addWidget(w)
    w.populate(_archive_with([], {}))

    received: list[tuple[str, dict]] = []
    w.navigation_requested.connect(lambda pid, ctx: received.append((pid, ctx)))

    # Select the "Start Page" row (first child of root)
    model = w.tree.model()
    start_index = model.index(0, 0)
    w.tree.setCurrentIndex(start_index)

    assert received, "expected at least one navigation_requested emission"
    assert received[-1][0] == "start"
    assert received[-1][1] == {}


@pytest.mark.ui
def test_navigator_widget_emits_browser_context_on_folder_click(qtbot):
    from mailstore.ui.navigator.navigator_widget import NavigatorWidget

    accounts = [{"id": 7, "display_name": "A", "provider_id": "gmail"}]
    folders = {7: [{"id": 42, "path": "INBOX"}]}
    w = NavigatorWidget()
    qtbot.addWidget(w)
    w.populate(_archive_with(accounts, folders))

    received: list[tuple[str, dict]] = []
    w.navigation_requested.connect(lambda pid, ctx: received.append((pid, ctx)))

    model = w.tree.model()
    # archive root is row 1 in our populate() ordering
    archive_root_idx = model.index(1, 0)
    acct_idx = model.index(0, 0, archive_root_idx)
    folder_idx = model.index(0, 0, acct_idx)
    w.tree.setCurrentIndex(folder_idx)

    match = [r for r in received if r[0] == "browser"]
    assert match
    assert match[-1][1] == {"account_id": 7, "folder_id": 42}


@pytest.mark.ui
def test_navigator_widget_search_box_emits_query(qtbot):
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest

    from mailstore.ui.navigator.navigator_widget import NavigatorWidget

    w = NavigatorWidget()
    qtbot.addWidget(w)
    w.populate(_archive_with([], {}))

    received: list[tuple[str, dict]] = []
    w.navigation_requested.connect(lambda pid, ctx: received.append((pid, ctx)))

    w.search_box.setText("hello world")
    QTest.keyClick(w.search_box, Qt.Key.Key_Return)

    match = [r for r in received if r[0] == "search"]
    assert match
    assert match[-1][1] == {"query": "hello world"}
