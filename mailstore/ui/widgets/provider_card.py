"""ProviderCard: a clickable tile representing an IMAP provider."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QToolButton

from mailstore.imap.providers import Provider

_ICON_PX = 64
_DEFAULT_BRAND_COLOR = "#888888"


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
        """Generate a brand-colored circular badge with the provider's initial."""
        return QIcon(_make_provider_badge(self._provider, _ICON_PX))

    def _on_clicked(self) -> None:
        self.provider_clicked.emit(self._provider)


def _make_provider_badge(provider: Provider, size: int) -> QPixmap:
    """Return a circular pixmap filled with the provider's brand color,
    overlaid with its initial in a contrasting color."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    brand = QColor(provider.brand_color or _DEFAULT_BRAND_COLOR)
    if not brand.isValid():
        brand = QColor(_DEFAULT_BRAND_COLOR)
    fg = _contrast_color(brand)

    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        # Filled circle in brand color, no border.
        painter.setBrush(QBrush(brand))
        painter.setPen(Qt.PenStyle.NoPen)
        # Shrink by 1px to avoid clipping at the pixmap edge.
        painter.drawEllipse(QRectF(1, 1, size - 2, size - 2))

        # Initial: "?" for the generic placeholder, otherwise first letter.
        if provider.id == "generic_imap":
            letter = "?"
        else:
            letter = (provider.display_name or "?").strip()[:1].upper() or "?"

        font = QFont()
        font.setBold(True)
        font.setPixelSize(int(size * 0.55))
        painter.setFont(font)
        painter.setPen(QPen(fg))
        painter.drawText(
            QRectF(0, 0, size, size),
            int(Qt.AlignmentFlag.AlignCenter),
            letter,
        )
    finally:
        painter.end()

    return pixmap


def _contrast_color(color: QColor) -> QColor:
    """Pick black or white depending on the perceived luminance of *color*.

    Uses the standard sRGB relative-luminance formula (W3C) so badges stay
    readable across the full provider palette (e.g. white on #ea4335, black
    on #ff6600)."""
    r = color.redF()
    g = color.greenF()
    b = color.blueF()
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return QColor(Qt.GlobalColor.black) if luminance > 0.6 else QColor(Qt.GlobalColor.white)
