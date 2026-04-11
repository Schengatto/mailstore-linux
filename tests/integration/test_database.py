

from mailstore.storage.database import Database


def test_open_creates_schema(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    cur = db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = {row[0] for row in cur.fetchall()}
    assert {
        "messages",
        "accounts",
        "folders",
        "message_placements",
        "schema_version",
        "settings",
    } <= tables
    db.close()


def test_open_records_schema_version(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    version = db.conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 3
    db.close()


def test_open_idempotent(tmp_path):
    db1 = Database.open(tmp_path / "catalog.db")
    db1.close()
    db2 = Database.open(tmp_path / "catalog.db")
    version = db2.conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 3
    db2.close()


def test_pragmas_are_set(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    journal = db.conn.execute("PRAGMA journal_mode").fetchone()[0]
    fk = db.conn.execute("PRAGMA foreign_keys").fetchone()[0]
    assert journal.lower() == "wal"
    assert fk == 1
    db.close()


def test_insert_and_get_account(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account(
        provider_id="tiscali",
        display_name="Posta personale",
        kind="imap",
        host="imap.tiscali.it",
        port=993,
        use_ssl=True,
        username="me@tiscali.it",
    )
    assert aid > 0
    rows = db.list_accounts()
    assert len(rows) == 1
    assert rows[0]["display_name"] == "Posta personale"
    db.close()


def test_upsert_folder(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account(
        provider_id="tiscali",
        display_name="x",
        kind="imap",
        host="h",
        port=993,
        use_ssl=True,
        username="u",
    )
    fid1 = db.upsert_folder(account_id=aid, path="INBOX", delimiter="/")
    fid2 = db.upsert_folder(account_id=aid, path="INBOX", delimiter="/")
    assert fid1 == fid2  # idempotent
    db.close()


def test_update_folder_uid_state(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account("tiscali", "x", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")
    db.update_folder_uid_state(fid, uidvalidity=42, uidnext=100)
    row = db.get_folder(fid)
    assert row["uidvalidity"] == 42
    assert row["uidnext"] == 100
    db.close()


def test_insert_message_if_new_returns_existing_on_dup(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    h = "a" * 64
    mid1 = db.insert_message_if_new(
        content_hash=h,
        message_id="<x@y>",
        subject="hi",
        from_addr="a@b",
        to_addrs=["c@d"],
        cc_addrs=[],
        date_sent=1700000000,
        size_bytes=42,
        has_attachments=False,
        blob_path="blobs/aa/aaa.eml",
    )
    mid2 = db.insert_message_if_new(
        content_hash=h,
        message_id="<x@y>",
        subject="hi",
        from_addr="a@b",
        to_addrs=["c@d"],
        cc_addrs=[],
        date_sent=1700000000,
        size_bytes=42,
        has_attachments=False,
        blob_path="blobs/aa/aaa.eml",
    )
    assert mid1 == mid2
    count = db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    assert count == 1
    db.close()


def test_insert_placement_unique_on_uid(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account("tiscali", "x", "imap", "h", 993, True, "u")
    fid = db.upsert_folder(aid, "INBOX", "/")
    mid = db.insert_message_if_new(
        content_hash="b" * 64,
        message_id=None,
        subject="s",
        from_addr="a",
        to_addrs=[],
        cc_addrs=[],
        date_sent=0,
        size_bytes=1,
        has_attachments=False,
        blob_path="blobs/bb/bb.eml",
    )
    db.insert_placement(
        message_id=mid, folder_id=fid, imap_uid=42, uidvalidity=1, flags=["\\Seen"]
    )
    db.insert_placement(
        message_id=mid, folder_id=fid, imap_uid=42, uidvalidity=1, flags=["\\Seen"]
    )
    count = db.conn.execute("SELECT COUNT(*) FROM message_placements").fetchone()[0]
    assert count == 1  # second insert is a no-op
    db.close()


def test_update_account(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    aid = db.insert_account(
        provider_id="tiscali",
        display_name="Old Name",
        kind="imap",
        host="imap.tiscali.it",
        port=993,
        use_ssl=True,
        username="old@tiscali.it",
    )
    db.update_account(
        account_id=aid,
        display_name="New Name",
        host="imap.new.it",
        port=143,
        use_ssl=False,
        username="new@tiscali.it",
    )
    row = db.get_account(aid)
    assert row["display_name"] == "New Name"
    assert row["host"] == "imap.new.it"
    assert row["port"] == 143
    assert row["use_ssl"] == 0
    assert row["username"] == "new@tiscali.it"
    # immutable fields unchanged
    assert row["provider_id"] == "tiscali"
    assert row["kind"] == "imap"
    db.close()


def test_deleted_messages_table_exists(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    cur = db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='deleted_messages'"
    )
    assert cur.fetchone() is not None
    cols = {row[1] for row in db.conn.execute("PRAGMA table_info(deleted_messages)")}
    assert cols == {"content_hash", "deleted_at"}
    db.close()


def test_schema_version_bumped_to_3(tmp_path):
    db = Database.open(tmp_path / "catalog.db")
    version = db.conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 3
    db.close()
