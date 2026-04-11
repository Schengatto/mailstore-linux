#!/usr/bin/env python3
"""Diagnostic: dump the actual HTML generated for archived emails.

Usage:
  uv run python scripts/diag_email_content.py /path/to/archive/

Finds the first 5 HTML emails in the archive, parses them the same way
MessagePreview does, and writes:
  /tmp/mailstore_diag_1_raw.html    – the raw HTML body from the email
  /tmp/mailstore_diag_1_final.html  – after CID resolution + _ensure_html_defaults

Open both in a real browser to see exactly what content reaches QWebEngineView.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mailstore.imap.parse import parse_message
from mailstore.storage.blob_store import BlobStore
from mailstore.storage.database import Database


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: uv run python scripts/diag_email_content.py /path/to/archive/")
        print("\nList available archives:")
        # Try default location
        default = Path.home() / ".local" / "share" / "mailstore"
        if default.exists():
            for d in sorted(default.iterdir()):
                if (d / "catalog.db").exists():
                    print(f"  {d}")
        sys.exit(1)

    archive_path = Path(sys.argv[1])
    db_path = archive_path / "catalog.db"
    if not db_path.exists():
        print(f"ERROR: {db_path} not found")
        sys.exit(1)

    db = Database.open(db_path)
    blobs = BlobStore(archive_path)

    # Get messages with HTML body
    rows = db.conn.execute(
        "SELECT id, subject, blob_path FROM messages ORDER BY id DESC LIMIT 50"
    ).fetchall()

    count = 0
    for row in rows:
        blob_path = row["blob_path"]
        subject = row["subject"] or "(no subject)"
        msg_id = row["id"]

        try:
            raw = blobs.read(blob_path)
        except FileNotFoundError:
            continue

        parsed = parse_message(raw)
        if not parsed.body_html:
            continue

        count += 1
        prefix = f"/tmp/mailstore_diag_{count}"

        # Save raw HTML as-is from the email
        raw_path = f"{prefix}_raw.html"
        Path(raw_path).write_text(parsed.body_html, encoding="utf-8")

        # Save after CID resolution (same as MessagePreview does)
        from mailstore.ui.widgets.message_preview import MessagePreview
        html = MessagePreview._resolve_cid_references(parsed.body_html, parsed.cid_map)
        html = MessagePreview._ensure_html_defaults(html)
        final_path = f"{prefix}_final.html"
        Path(final_path).write_text(html, encoding="utf-8")

        print(f"\n--- Email #{count} (id={msg_id}) ---")
        print(f"  Subject: {subject}")
        print(f"  HTML length: {len(parsed.body_html)} chars")
        print(f"  CID map entries: {len(parsed.cid_map)}")
        print(f"  Attachments: {len(parsed.attachments)}")

        # Check for remote images
        import re
        remote_imgs = re.findall(r'<img[^>]+src=["\']?(https?://[^"\'>\s]+)', parsed.body_html, re.I)
        cid_imgs = re.findall(r'<img[^>]+src=["\']?cid:([^"\'>\s]+)', parsed.body_html, re.I)
        data_imgs = re.findall(r'<img[^>]+src=["\']?data:', parsed.body_html, re.I)

        print(f"  Remote image URLs: {len(remote_imgs)}")
        for u in remote_imgs[:3]:
            print(f"    {u[:100]}")
        print(f"  CID image refs: {len(cid_imgs)}")
        for c in cid_imgs:
            resolved = c in parsed.cid_map
            print(f"    cid:{c} -> {'RESOLVED' if resolved else 'MISSING from cid_map!'}")
        print(f"  Data URI images: {len(data_imgs)}")

        # Check for CSS links
        css_links = re.findall(r'<link[^>]+href=["\']?(https?://[^"\'>\s]+)', parsed.body_html, re.I)
        print(f"  Remote CSS links: {len(css_links)}")
        for c in css_links[:3]:
            print(f"    {c[:100]}")

        # Check for background images in style attributes
        bg_imgs = re.findall(r'background(?:-image)?:\s*url\(["\']?(https?://[^"\')\s]+)', parsed.body_html, re.I)
        print(f"  Background images: {len(bg_imgs)}")

        print(f"  -> Raw:   {raw_path}")
        print(f"  -> Final: {final_path}")
        print(f"     Open in browser: xdg-open {final_path}")

        if count >= 5:
            break

    if count == 0:
        print("No HTML emails found in archive!")

    db.close()
    print(f"\nDone. Dumped {count} emails.")


if __name__ == "__main__":
    main()
