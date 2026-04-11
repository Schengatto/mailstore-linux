"""GuidaPage: in-app user guide rendered from GUIDA.md."""

from __future__ import annotations

import re
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)


def _md_to_html(md_text: str) -> tuple[str, list[tuple[str, str, int]]]:
    """Convert a subset of Markdown to HTML.

    Returns (html_body, sections) where sections is a list of
    (anchor_id, heading_text, level).
    """
    sections: list[tuple[str, str, int]] = []
    lines = md_text.split("\n")
    html_lines: list[str] = []
    # list_tag tracks the open list type: "" = none, "ul" or "ol"
    list_tag = ""
    in_code = False
    code_indent = 0
    in_table = False
    table_header_done = False

    def _close_list() -> None:
        nonlocal list_tag
        if list_tag:
            html_lines.append(f"</{list_tag}>")
            list_tag = ""

    for line in lines:
        # Fenced code blocks (may be indented under list items)
        if line.strip().startswith("```"):
            if in_code:
                html_lines.append("</pre>")
                in_code = False
                code_indent = 0
            else:
                code_indent = len(line) - len(line.lstrip())
                html_lines.append("<pre style='background:#f4f4f4;padding:8px;"
                                  "border-radius:4px;overflow-x:auto;'>")
                in_code = True
            continue

        if in_code:
            # Strip markdown-level indentation from code block content
            dedented = line[code_indent:] if len(line) > code_indent and line[:code_indent].strip() == "" else line.lstrip()
            escaped = dedented.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            html_lines.append(escaped)
            continue

        # Table rows
        if "|" in line and line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            # Skip separator rows like |---|---|
            if all(re.match(r"^-+$", c) for c in cells):
                table_header_done = True
                continue
            if not in_table:
                _close_list()
                html_lines.append("<table border='1' cellpadding='6' cellspacing='0'"
                                  " style='border-collapse:collapse;margin:8px 0;'>")
                in_table = True
            tag = "th" if not table_header_done else "td"
            row_html = "<tr>" + "".join(f"<{tag}>{_inline(c)}</{tag}>" for c in cells) + "</tr>"
            html_lines.append(row_html)
            continue

        if in_table:
            html_lines.append("</table>")
            in_table = False
            table_header_done = False

        stripped = line.strip()

        # Headings
        heading_match = re.match(r"^(#{1,4})\s+(.*)", stripped)
        if heading_match:
            _close_list()
            level = len(heading_match.group(1))
            text = heading_match.group(2)
            anchor = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
            sections.append((anchor, text, level))
            html_lines.append(
                f"<h{level} id='{anchor}'>{_inline(text)}</h{level}>"
            )
            continue

        # Unordered list items (top-level or indented sub-items)
        if re.match(r"^[-*]\s+", stripped):
            if not list_tag:
                html_lines.append("<ul>")
                list_tag = "ul"
            item_text = re.sub(r"^[-*]\s+", "", stripped)
            html_lines.append(f"<li>{_inline(item_text)}</li>")
            continue

        # Ordered list items
        if re.match(r"^\d+\.\s+", stripped):
            if not list_tag:
                html_lines.append("<ol>")
                list_tag = "ol"
            item_text = re.sub(r"^\d+\.\s+", "", stripped)
            html_lines.append(f"<li>{_inline(item_text)}</li>")
            continue

        if list_tag:
            if stripped == "":
                _close_list()
            else:
                # Continuation line inside list
                html_lines.append(f" {_inline(stripped)}")
            continue

        # Blank line
        if stripped == "":
            html_lines.append("")
            continue

        # Paragraph
        html_lines.append(f"<p>{_inline(stripped)}</p>")

    _close_list()
    if in_table:
        html_lines.append("</table>")
    if in_code:
        html_lines.append("</pre>")

    return "\n".join(html_lines), sections


def _inline(text: str) -> str:
    """Apply inline Markdown formatting."""
    # Bold
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    # Inline code
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    # Links
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def _load_guide() -> str:
    """Load GUIDA.md bundled as package data under ``mailstore/resources/``."""
    # parents[0]=pages, [1]=ui, [2]=mailstore -> mailstore/resources/GUIDA.md.
    # This path resolves correctly both in a dev checkout and inside the
    # installed wheel (e.g. bundled in the AppImage), because the file is
    # shipped as package-data alongside the source.
    bundled = Path(__file__).resolve().parents[2] / "resources" / "GUIDA.md"
    if bundled.is_file():
        return bundled.read_text(encoding="utf-8")
    # Fallback: repo root, useful only for unusual layouts.
    repo_root = Path(__file__).resolve().parents[3] / "GUIDA.md"
    if repo_root.is_file():
        return repo_root.read_text(encoding="utf-8")
    return "# Guida non trovata\n\nIl file GUIDA.md non e' stato trovato."


class GuidaPage(QWidget):
    """In-app user guide with table of contents and HTML content."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        md_text = _load_guide()
        html_body, sections = _md_to_html(md_text)

        self._sections = sections

        # Table of contents
        self.toc = QListWidget(self)
        self.toc.setMaximumWidth(260)
        for anchor, text, level in sections:
            if level <= 2:
                item = QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, anchor)
                self.toc.addItem(item)
        self.toc.currentItemChanged.connect(self._on_toc_clicked)

        # Content browser
        self.browser = QTextBrowser(self)
        self.browser.setOpenExternalLinks(True)
        self.browser.setHtml(
            f"<div style='font-family:sans-serif;padding:12px;'>{html_body}</div>"
        )

        splitter = QSplitter(self)
        splitter.addWidget(self.toc)
        splitter.addWidget(self.browser)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([240, 760])

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)

    def _on_toc_clicked(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if current is None:
            return
        anchor = current.data(Qt.ItemDataRole.UserRole)
        if anchor:
            self.browser.scrollToAnchor(anchor)
