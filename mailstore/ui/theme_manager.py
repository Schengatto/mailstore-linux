"""Theme manager: load, apply, toggle, and persist UI theme."""

from __future__ import annotations

from importlib import resources
from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QApplication

if TYPE_CHECKING:
    from mailstore.storage.database import Database

_SETTING_KEY = "ui.theme"
_DEFAULT_THEME = "dark"
_VALID_THEMES = ("dark", "light")


class ThemeManager(QObject):
    """Loads and applies QSS themes, persists user preference."""

    theme_changed = pyqtSignal(str)

    def __init__(self, db: Database, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._db = db
        saved = db.get_setting(_SETTING_KEY)
        self._current = saved if saved in _VALID_THEMES else _DEFAULT_THEME

    @property
    def current_theme(self) -> str:
        return self._current

    def apply(self) -> None:
        """Apply the current theme QSS to QApplication."""
        app = QApplication.instance()
        if app is None:
            return
        qss = self._load_qss(self._current)
        app.setStyleSheet(qss)

    def toggle(self) -> None:
        """Switch between dark and light, persist, and re-apply."""
        self._current = "light" if self._current == "dark" else "dark"
        self._db.set_setting(_SETTING_KEY, self._current)
        self.apply()
        self.theme_changed.emit(self._current)

    def _load_qss(self, theme: str) -> str:
        """Read QSS file from the themes package."""
        themes = resources.files("mailstore.ui.themes")
        return (themes / f"{theme}.qss").read_text(encoding="utf-8")
