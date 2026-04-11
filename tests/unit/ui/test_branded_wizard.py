"""Unit tests for BrandedAccountWizard."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_branded_wizard_header_uses_brand_color(qtbot):
    from mailstore.imap.providers import Provider
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    p = Provider(
        id="test",
        display_name="Test",
        imap_host="imap.test",
        imap_port=993,
        use_ssl=True,
        auth_type="password",
        setup_notes_path="docs/providers/generic_imap.md",
        brand_color="#123456",
    )
    archive = MagicMock()
    creds = MagicMock()
    w = BrandedAccountWizard(p, archive, creds)
    qtbot.addWidget(w)

    assert w.header_color() == "#123456"


@pytest.mark.ui
def test_branded_wizard_header_default_color_when_none(qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    p = get_provider("tiscali")  # has brand_color="#004aad"
    archive = MagicMock()
    creds = MagicMock()
    w = BrandedAccountWizard(p, archive, creds)
    qtbot.addWidget(w)

    assert w.header_color() == "#004aad"


@pytest.mark.ui
def test_branded_wizard_save_writes_db_and_credentials(monkeypatch, qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs import branded_account_wizard as mod
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    class _FakeImap:
        def __init__(self):
            self.closed = False

        @classmethod
        def connect(cls, *_a, **_kw):
            return cls()

        def login(self, _user, _pw):
            return None

        def list_folders(self):
            return [MagicMock(path="INBOX")]

        def logout(self):
            self.closed = True

    monkeypatch.setattr(mod, "ImapClient", _FakeImap)

    archive = MagicMock()
    archive.db.insert_account.return_value = 99
    creds = MagicMock()

    w = BrandedAccountWizard(get_provider("tiscali"), archive, creds)
    qtbot.addWidget(w)

    w.display_name_edit.setText("Posta")
    w.username_edit.setText("me@tiscali.it")
    w.password_edit.setText("secret")

    w._on_save()  # direct invocation bypasses event loop

    assert archive.db.insert_account.call_count == 1
    assert creds.set_password.call_count == 1
    creds.set_password.assert_called_with(99, "me@tiscali.it", "secret")


@pytest.mark.ui
def test_branded_wizard_edit_mode_preloads_fields(qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    archive = MagicMock()
    creds = MagicMock()
    account = {
        "id": 42,
        "display_name": "Posta vecchia",
        "host": "imap.tiscali.it",
        "port": 993,
        "use_ssl": 1,
        "username": "me@tiscali.it",
        "provider_id": "tiscali",
    }
    w = BrandedAccountWizard(
        get_provider("tiscali"), archive, creds,
        account=account, password="secret123",
    )
    qtbot.addWidget(w)

    assert w.display_name_edit.text() == "Posta vecchia"
    assert w.username_edit.text() == "me@tiscali.it"
    assert w.password_edit.text() == "secret123"
    assert w.windowTitle().startswith("Modifica account")


@pytest.mark.ui
def test_branded_wizard_edit_mode_calls_update(monkeypatch, qtbot):
    from mailstore.imap.providers import get_provider
    from mailstore.ui.dialogs import branded_account_wizard as mod
    from mailstore.ui.dialogs.branded_account_wizard import BrandedAccountWizard

    class _FakeImap:
        @classmethod
        def connect(cls, *_a, **_kw):
            return cls()
        def login(self, _u, _p):
            return None
        def list_folders(self):
            return [MagicMock(path="INBOX")]
        def logout(self):
            pass

    monkeypatch.setattr(mod, "ImapClient", _FakeImap)

    archive = MagicMock()
    creds = MagicMock()
    account = {
        "id": 42,
        "display_name": "Old",
        "host": "imap.tiscali.it",
        "port": 993,
        "use_ssl": 1,
        "username": "me@tiscali.it",
        "provider_id": "tiscali",
    }
    w = BrandedAccountWizard(
        get_provider("tiscali"), archive, creds,
        account=account, password="secret",
    )
    qtbot.addWidget(w)

    w.display_name_edit.setText("New Name")
    w.password_edit.setText("newsecret")
    w._on_save()

    archive.db.update_account.assert_called_once_with(
        account_id=42,
        display_name="New Name",
        host="imap.tiscali.it",
        port=993,
        use_ssl=True,
        username="me@tiscali.it",
    )
    creds.set_password.assert_called_once_with(42, "me@tiscali.it", "newsecret")
    archive.db.insert_account.assert_not_called()
