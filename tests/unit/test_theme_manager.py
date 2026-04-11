"""Tests for ThemeManager."""

from unittest.mock import MagicMock
import pytest
from mailstore.ui.theme_manager import ThemeManager


@pytest.fixture()
def mock_db():
    db = MagicMock()
    db.get_setting.return_value = None
    return db


def test_default_theme_is_dark(mock_db):
    tm = ThemeManager(mock_db)
    assert tm.current_theme == "dark"


def test_loads_saved_theme(mock_db):
    mock_db.get_setting.return_value = "light"
    tm = ThemeManager(mock_db)
    assert tm.current_theme == "light"


def test_toggle_switches_dark_to_light(mock_db):
    tm = ThemeManager(mock_db)
    tm.toggle()
    assert tm.current_theme == "light"
    mock_db.set_setting.assert_called_with("ui.theme", "light")


def test_toggle_switches_light_to_dark(mock_db):
    mock_db.get_setting.return_value = "light"
    tm = ThemeManager(mock_db)
    tm.toggle()
    assert tm.current_theme == "dark"
    mock_db.set_setting.assert_called_with("ui.theme", "dark")


def test_load_qss_returns_nonempty_string(mock_db):
    tm = ThemeManager(mock_db)
    qss = tm._load_qss("dark")
    assert isinstance(qss, str)
    assert len(qss) > 100
