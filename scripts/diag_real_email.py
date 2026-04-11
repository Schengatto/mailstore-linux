#!/usr/bin/env python3
"""Load the actual email HTML dump in QWebEngineView to isolate the issue.

Usage:  uv run python scripts/diag_real_email.py /path/to/mailstore_last_preview.html
"""
import sys
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication, QMainWindow, QTabWidget

from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView


def make_view(parent=None):
    profile = QWebEngineProfile(parent)
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
    page = QWebEnginePage(profile, parent)
    page.setBackgroundColor(QColor("white"))
    view = QWebEngineView()
    view.setPage(page)
    s = view.settings()
    s.setAttribute(QWebEngineSettings.WebAttribute.AutoLoadImages, True)
    s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, False)
    s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
    return view


def main():
    if len(sys.argv) < 2:
        print("Usage: uv run python scripts/diag_real_email.py <html_file>")
        sys.exit(1)

    html = Path(sys.argv[1]).read_text(encoding="utf-8")
    print(f"Loaded {len(html)} chars from {sys.argv[1]}")

    app = QApplication(sys.argv)
    win = QMainWindow()
    win.setWindowTitle("Real email test")
    win.resize(900, 700)

    tabs = QTabWidget()
    win.setCentralWidget(tabs)

    # Tab 1: setHtml + https base (current app approach)
    v1 = make_view(win)
    v1.setHtml(html, QUrl("https://mail.local/"))
    tabs.addTab(v1, "setHtml + https base")

    # Tab 2: setHtml + no base
    v2 = make_view(win)
    v2.setHtml(html)
    tabs.addTab(v2, "setHtml NO base")

    # Tab 3: JavaScript enabled
    v3 = make_view(win)
    v3.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
    v3.setHtml(html, QUrl("https://mail.local/"))
    tabs.addTab(v3, "setHtml + https + JS on")

    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
