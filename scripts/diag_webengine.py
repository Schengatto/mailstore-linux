#!/usr/bin/env python3
"""Diagnostic: test what QWebEngineView can actually render.

Run with:  uv run python scripts/diag_webengine.py

Shows 3 tabs:
  1. setHtml  with https base URL
  2. setHtml  with http  base URL
  3. file://   temp file  (LocalContentCanAccessRemoteUrls=True)

Each tab loads the same HTML with a remote image.
Check which tab shows the image, then we know which approach works.
"""

import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication, QMainWindow, QTabWidget

from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView

HTML = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body { font-family: sans-serif; padding: 20px; background: #fff; color: #000; }
img { max-width: 100%%; height: auto; border: 2px solid red; }
.box { background: #eee; padding: 16px; margin: 12px 0; border-radius: 8px; }
</style>
</head>
<body>
<h2>Test: %s</h2>
<p>If remote images work you should see the Python logo below (with a red border):</p>
<div class="box">
  <img src="https://www.python.org/static/community_logos/python-logo-master-v3-TM.png"
       alt="Python logo">
</div>
<p>If you see a broken icon or nothing, remote image loading is blocked.</p>
<h3>CSS test</h3>
<div style="display:flex; gap:10px;">
  <div style="background:#3a6bc5; color:white; padding:16px; border-radius:8px; flex:1;">
    Flexbox column 1
  </div>
  <div style="background:#e74c3c; color:white; padding:16px; border-radius:8px; flex:1;">
    Flexbox column 2
  </div>
  <div style="background:#28c840; color:white; padding:16px; border-radius:8px; flex:1;">
    Flexbox column 3
  </div>
</div>
</body>
</html>
"""


def make_view(label: str, parent=None) -> QWebEngineView:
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


def main() -> None:
    app = QApplication(sys.argv)
    win = QMainWindow()
    win.setWindowTitle("QWebEngine diagnostic")
    win.resize(900, 700)

    tabs = QTabWidget()
    win.setCentralWidget(tabs)

    # --- Tab 1: setHtml + https base URL ---
    v1 = make_view("setHtml+https", win)
    v1.setHtml(HTML % "setHtml + https://mail.local/", QUrl("https://mail.local/"))
    tabs.addTab(v1, "setHtml + https base")

    # --- Tab 2: setHtml + http base URL ---
    v2 = make_view("setHtml+http", win)
    v2.setHtml(HTML % "setHtml + http://mail.local/", QUrl("http://mail.local/"))
    tabs.addTab(v2, "setHtml + http base")

    # --- Tab 3: file:// temp file ---
    v3 = make_view("file://", win)
    tmp = Path(tempfile.mktemp(suffix=".html", prefix="diag_"))
    tmp.write_text(HTML % "file:// temp file", encoding="utf-8")
    v3.setUrl(QUrl.fromLocalFile(str(tmp)))
    tabs.addTab(v3, "file:// temp")

    # --- Tab 4: setHtml NO base URL (control – should fail) ---
    v4 = make_view("setHtml-no-base", win)
    v4.setHtml(HTML % "setHtml – NO base URL (control)")
    tabs.addTab(v4, "setHtml NO base (control)")

    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
