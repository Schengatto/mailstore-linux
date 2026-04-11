"""UI smoke tests for the delete feature."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from mailstore.ui.widgets.message_list import MessageListView


def _sample_rows():
    return [
        {
            "message_id": 1,
            "from_addr": "a@x",
            "subject": "one",
            "date_sent": 1700000000,
            "size_bytes": 100,
            "has_attachments": 0,
        },
        {
            "message_id": 2,
            "from_addr": "b@x",
            "subject": "two",
            "date_sent": 1700000100,
            "size_bytes": 200,
            "has_attachments": 0,
        },
    ]


def test_message_list_has_delete_requested_signal(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    assert hasattr(view, "delete_requested")


def test_message_list_is_extended_selection(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    from PyQt6.QtWidgets import QAbstractItemView
    assert view.selectionMode() == QAbstractItemView.SelectionMode.ExtendedSelection


def test_message_list_delete_key_emits_selected_ids(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    view.show_placements(_sample_rows())
    view.selectRow(0)
    with qtbot.waitSignal(view.delete_requested, timeout=500) as blocker:
        QTest.keyClick(view, Qt.Key.Key_Delete)
    assert blocker.args == [[1]]


def test_message_list_delete_key_noop_on_empty_selection(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    view.show_placements(_sample_rows())
    view.clearSelection()
    # No signal expected
    signals_fired: list = []
    view.delete_requested.connect(lambda ids: signals_fired.append(ids))
    QTest.keyClick(view, Qt.Key.Key_Delete)
    assert signals_fired == []


def test_message_list_clear_empties_model(qtbot):
    view = MessageListView()
    qtbot.addWidget(view)
    view.show_placements(_sample_rows())
    assert view.model().rowCount() == 2
    view.clear()
    assert view.model().rowCount() == 0


def test_preview_delete_button_disabled_initially(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview

    pv = MessagePreview()
    qtbot.addWidget(pv)
    assert hasattr(pv, "delete_button")
    assert pv.delete_button.isEnabled() is False


def test_preview_delete_button_enabled_after_show_message(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview
    from tests.conftest import make_eml

    pv = MessagePreview()
    qtbot.addWidget(pv)
    pv.show_message(make_eml("s", "a@x", "body", 1))
    assert pv.delete_button.isEnabled() is True


def test_preview_delete_button_emits_delete_requested(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview
    from tests.conftest import make_eml

    pv = MessagePreview()
    qtbot.addWidget(pv)
    pv.set_current_message_id(77)
    pv.show_message(make_eml("s", "a@x", "body", 1))
    with qtbot.waitSignal(pv.delete_requested, timeout=500) as blocker:
        pv.delete_button.click()
    assert blocker.args == [77]


def test_preview_clear_message_disables_delete_button(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview
    from tests.conftest import make_eml

    pv = MessagePreview()
    qtbot.addWidget(pv)
    pv.show_message(make_eml("s", "a@x", "body", 1))
    pv.clear_message()
    assert pv.delete_button.isEnabled() is False


def test_folder_tree_has_delete_folder_requested_signal(qtbot, tmp_path):
    from mailstore.services.archive_service import Archive
    from mailstore.storage.blob_store import BlobStore
    from mailstore.storage.database import Database
    from mailstore.ui.widgets.folder_tree import FolderTreeView

    root = tmp_path / "arch"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    bs = BlobStore(root)
    arch = Archive(name="t", root=root, db=db, blobs=bs)

    tree = FolderTreeView()
    qtbot.addWidget(tree)
    tree.load_archive(arch)

    assert hasattr(tree, "delete_folder_requested")
    arch.close()


def test_folder_tree_request_delete_folder_emits_signal(qtbot, tmp_path):
    from mailstore.services.archive_service import Archive
    from mailstore.storage.blob_store import BlobStore
    from mailstore.storage.database import Database
    from mailstore.ui.widgets.folder_tree import FolderTreeView

    root = tmp_path / "arch"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    bs = BlobStore(root)
    arch = Archive(name="t", root=root, db=db, blobs=bs)
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")

    tree = FolderTreeView()
    qtbot.addWidget(tree)
    tree.load_archive(arch)

    with qtbot.waitSignal(tree.delete_folder_requested, timeout=500) as blocker:
        tree.request_delete_folder(aid, fid)
    assert blocker.args == [aid, fid]
    arch.close()


def _make_archive_with_message(tmp_path):
    """Build an Archive containing one account, one folder, and one message."""
    from mailstore.services.archive_service import Archive
    from mailstore.storage.blob_store import BlobStore
    from mailstore.storage.database import Database
    from tests.conftest import make_eml

    root = tmp_path / "arch"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    bs = BlobStore(root)
    arch = Archive(name="t", root=root, db=db, blobs=bs)
    aid = db.insert_account("p", "n", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")
    raw = make_eml("s", "a@x", "body", 1)
    chash = "a" * 64
    blob_path = bs.store(chash, raw)
    mid = db.insert_message_if_new(
        content_hash=chash,
        message_id=None,
        subject="s",
        from_addr="a@x",
        to_addrs=[],
        cc_addrs=[],
        date_sent=1_700_000_000,
        size_bytes=len(raw),
        has_attachments=False,
        blob_path=blob_path,
    )
    db.conn.execute(
        "INSERT INTO messages_fts(rowid, subject, from_addr, body_text, attachments_text) "
        "VALUES (?, ?, ?, ?, ?)",
        (mid, "s", "a@x", "", ""),
    )
    db.insert_placement(mid, fid, imap_uid=1, uidvalidity=1, flags=[])
    return arch, aid, fid, mid, chash


def test_archive_browser_delete_messages_yes(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage

    arch, _aid, fid, mid, chash = _make_archive_with_message(tmp_path)
    page = ArchiveBrowserPage(arch)
    qtbot.addWidget(page)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        classmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )

    page.show_folder(0, fid)
    page._on_delete_messages([mid])

    assert arch.db.get_message(mid) is None
    assert arch.db.is_message_deleted(chash)
    arch.close()


def test_archive_browser_delete_messages_no_cancels(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage

    arch, _aid, _fid, mid, _chash = _make_archive_with_message(tmp_path)
    page = ArchiveBrowserPage(arch)
    qtbot.addWidget(page)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        classmethod(lambda *a, **k: QMessageBox.StandardButton.No),
    )

    page._on_delete_messages([mid])
    assert arch.db.get_message(mid) is not None  # untouched
    arch.close()


def test_archive_browser_delete_folder_yes(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from mailstore.ui.pages.archive_browser_page import ArchiveBrowserPage

    arch, aid, fid, _mid, chash = _make_archive_with_message(tmp_path)
    page = ArchiveBrowserPage(arch)
    qtbot.addWidget(page)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        classmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )

    page._on_delete_folder(aid, fid)
    assert arch.db.is_message_deleted(chash)
    # folder row preserved
    assert arch.db.get_folder(fid) is not None
    arch.close()


def test_search_page_delete_message_yes(qtbot, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from mailstore.search.fts_index import FtsIndex
    from mailstore.services.search_service import SearchService
    from mailstore.ui.pages.search_page import SearchPage

    arch, _aid, _fid, mid, chash = _make_archive_with_message(tmp_path)
    fts = FtsIndex(arch.db.conn)
    svc = SearchService(arch.db, fts)
    page = SearchPage(arch, svc)
    qtbot.addWidget(page)

    monkeypatch.setattr(
        QMessageBox,
        "question",
        classmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
    )

    page._on_delete_messages([mid])
    assert arch.db.is_message_deleted(chash)
    arch.close()
