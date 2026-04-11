"""Tests for MessagePreview print functionality."""

from __future__ import annotations

from unittest.mock import patch

import pytest

pytest.importorskip("PyQt6")


@pytest.mark.ui
def test_print_available_signal_emitted_on_show(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    with qtbot.waitSignal(preview.print_available_changed, timeout=1000) as blocker:
        preview.show_message(raw_email)

    assert blocker.args == [True]


@pytest.mark.ui
def test_print_available_signal_emitted_on_clear(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    preview.show_message(raw_email)

    with qtbot.waitSignal(preview.print_available_changed, timeout=1000) as blocker:
        preview.clear_message()

    assert blocker.args == [False]


@pytest.mark.ui
def test_print_message_opens_dialog(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)
    preview.show_message(raw_email)

    with patch("mailstore.ui.widgets.message_preview.QPrintDialog") as MockDialog:
        MockDialog.return_value.exec.return_value = 0  # User cancelled
        preview.print_message()
        MockDialog.assert_called_once()


@pytest.mark.ui
def test_print_message_noop_when_no_message(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    with patch("mailstore.ui.widgets.message_preview.QPrintDialog") as MockDialog:
        preview.print_message()
        MockDialog.assert_not_called()


@pytest.mark.ui
def test_print_button_exists_and_disabled_by_default(qtbot):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    assert preview.print_button is not None
    assert not preview.print_button.isEnabled()


@pytest.mark.ui
def test_print_button_enabled_after_show_message(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    preview.show_message(raw_email)
    assert preview.print_button.isEnabled()


@pytest.mark.ui
def test_print_button_disabled_after_clear(qtbot, raw_email):
    from mailstore.ui.widgets.message_preview import MessagePreview

    preview = MessagePreview()
    qtbot.addWidget(preview)

    preview.show_message(raw_email)
    preview.clear_message()
    assert not preview.print_button.isEnabled()


@pytest.fixture
def raw_email() -> bytes:
    return (
        b"From: sender@example.com\r\n"
        b"To: receiver@example.com\r\n"
        b"Subject: Test\r\n"
        b"Date: Thu, 01 Jan 2025 12:00:00 +0000\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n"
        b"\r\n"
        b"Hello world\r\n"
    )
