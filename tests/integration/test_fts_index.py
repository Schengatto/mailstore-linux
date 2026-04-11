"""Integration tests for FtsIndex over messages_fts."""

from __future__ import annotations

from mailstore.search.fts_index import FtsIndex


def test_index_and_search_subject(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    mid = tmp_archive.db.insert_message_if_new(
        content_hash="a" * 64,
        message_id=None,
        subject="Riunione di lunedi",
        from_addr="mario@example.com",
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=10,
        has_attachments=False,
        blob_path="x",
    )
    fts.index(mid, "Riunione di lunedi", "mario@example.com", "ci vediamo", "")
    hits = fts.search("riunione")
    assert mid in hits


def test_search_is_accent_insensitive(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    mid = tmp_archive.db.insert_message_if_new(
        content_hash="b" * 64,
        message_id=None,
        subject=None,
        from_addr=None,
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=1,
        has_attachments=False,
        blob_path="x",
    )
    fts.index(mid, "perché", "", "perché si fa così", "")
    assert mid in fts.search("perche")
    assert mid in fts.search("PERCHE")


def test_search_no_match_returns_empty(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    assert fts.search("nothing here") == []


def test_search_attachments_text(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    mid = tmp_archive.db.insert_message_if_new(
        content_hash="c" * 64,
        message_id=None,
        subject=None,
        from_addr=None,
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=1,
        has_attachments=True,
        blob_path="x",
    )
    fts.index(mid, "", "", "", "Bilancio trimestrale Q1 2026")
    assert mid in fts.search("bilancio")


def test_search_empty_query_returns_empty(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    assert fts.search("") == []
    assert fts.search("   ") == []


def test_remove_drops_entry(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    mid = tmp_archive.db.insert_message_if_new(
        content_hash="d" * 64,
        message_id=None,
        subject="deletable",
        from_addr=None,
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=1,
        has_attachments=False,
        blob_path="x",
    )
    fts.index(mid, "deletable", "", "", "")
    assert mid in fts.search("deletable")
    fts.remove(mid)
    assert fts.search("deletable") == []


def test_reindex_replaces_previous_content(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    mid = tmp_archive.db.insert_message_if_new(
        content_hash="e" * 64,
        message_id=None,
        subject="first",
        from_addr=None,
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=1,
        has_attachments=False,
        blob_path="x",
    )
    fts.index(mid, "first", "", "", "")
    fts.index(mid, "second", "", "", "")
    assert fts.search("first") == []
    assert mid in fts.search("second")


def test_malformed_query_returns_empty(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    # Unbalanced quote → FTS5 raises OperationalError, wrapper swallows it.
    assert fts.search('"unterminated') == []
