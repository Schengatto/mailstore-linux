"""Tests for SearchService facade."""

from __future__ import annotations

from mailstore.search.fts_index import FtsIndex
from mailstore.services.search_service import SearchHit, SearchService


def test_search_returns_hits_with_metadata(tmp_archive):
    db = tmp_archive.db
    fts = FtsIndex(db.conn)
    aid = db.insert_account("tiscali", "x", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")
    mid = db.insert_message_if_new(
        content_hash="a" * 64,
        message_id=None,
        subject="Riunione lunedi",
        from_addr="mario@example.com",
        to_addrs=[],
        cc_addrs=[],
        date_sent=1700000000,
        size_bytes=10,
        has_attachments=False,
        blob_path="x",
    )
    db.insert_placement(
        message_id=mid, folder_id=fid, imap_uid=1, uidvalidity=1, flags=[]
    )
    fts.index(mid, "Riunione lunedi", "mario@example.com", "ciao", "")

    svc = SearchService(db=db, fts=fts)
    hits = svc.search("riunione")
    assert len(hits) == 1
    assert isinstance(hits[0], SearchHit)
    assert hits[0].subject == "Riunione lunedi"
    assert hits[0].from_addr == "mario@example.com"


def test_search_empty_returns_empty(tmp_archive):
    fts = FtsIndex(tmp_archive.db.conn)
    svc = SearchService(db=tmp_archive.db, fts=fts)
    assert svc.search("") == []
    assert svc.search("zzznomatch") == []
