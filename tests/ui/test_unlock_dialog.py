"""UI smoke tests for UnlockDialog."""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import QMessageBox

from mailstore.services.credential_service import CredentialService
from mailstore.ui.dialogs import unlock_dialog as _ud
from mailstore.ui.dialogs.unlock_dialog import UnlockDialog


@pytest.fixture(autouse=True)
def _silence_messageboxes(monkeypatch):
    monkeypatch.setattr(
        _ud.QMessageBox,
        "warning",
        lambda *a, **k: QMessageBox.StandardButton.Ok,
    )
    monkeypatch.setattr(
        _ud.QMessageBox,
        "critical",
        lambda *a, **k: QMessageBox.StandardButton.Ok,
    )


@pytest.mark.ui
def test_unlock_dialog_wrong_password_no_accept(qtbot, tmp_path):
    svc = CredentialService(tmp_path)
    svc.set_master_password("realpassword")
    svc.lock()
    fresh = CredentialService(tmp_path)
    dlg = UnlockDialog(fresh)
    qtbot.addWidget(dlg)
    dlg.pw1.setText("wrongpassword")
    dlg._on_submit()
    assert not fresh.is_unlocked()
