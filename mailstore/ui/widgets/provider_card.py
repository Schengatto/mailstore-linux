"""ProviderCard: a clickable tile representing an IMAP provider."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QStyle, QToolButton

from mailstore.imap.providers import Provider

_ASSETS_ROOT = Path(__file__).resolve().parent.parent / "assets" / "providers"


class ProviderCard(QToolButton):
    """Large icon-over-label button for a single provider."""

    provider_clicked = pyqtSignal(object)  # emits Provider

    def __init__(self, provider: Provider, parent=None) -> None:
        super().__init__(parent)
        self._provider = provider
        self.setText(provider.display_name)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIcon(self._load_icon())
        self.setIconSize(QSize(40, 40))
        self.setMinimumSize(140, 100)
        self.setAutoRaise(False)
        self.clicked.connect(self._on_clicked)
        if provider.brand_color:
            self.setStyleSheet(
                f"QToolButton {{ border-left: 3px solid {provider.brand_color}; }}"
            )

    @property
    def provider(self) -> Provider:
        return self._provider

    def _load_icon(self) -> QIcon:
        asset = _ASSETS_ROOT / f"{self._provider.id}.png"
        if asset.exists():
            return QIcon(str(asset))
        style = self.style()
        if style is not None:
            return style.standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation)
        return QIcon()

    def _on_clicked(self) -> None:
        self.provider_clicked.emit(self._provider)
