
import pytest

from mailstore.storage.blob_store import BlobStore


def test_store_returns_relative_path(tmp_path):
    bs = BlobStore(tmp_path)
    rel = bs.store("a" * 64, b"hello")
    assert rel == f"blobs/{'a' * 2}/{'a' * 64}.eml"
    assert (tmp_path / rel).read_bytes() == b"hello"


def test_store_creates_shard_directory(tmp_path):
    bs = BlobStore(tmp_path)
    bs.store("ff" + "0" * 62, b"x")
    assert (tmp_path / "blobs" / "ff").is_dir()


def test_store_is_idempotent(tmp_path):
    bs = BlobStore(tmp_path)
    h = "1" * 64
    rel1 = bs.store(h, b"first")
    rel2 = bs.store(h, b"first")
    assert rel1 == rel2
    assert (tmp_path / rel1).read_bytes() == b"first"


def test_exists(tmp_path):
    bs = BlobStore(tmp_path)
    h = "2" * 64
    assert not bs.exists(h)
    bs.store(h, b"x")
    assert bs.exists(h)


def test_read(tmp_path):
    bs = BlobStore(tmp_path)
    rel = bs.store("3" * 64, b"payload")
    assert bs.read(rel) == b"payload"


def test_atomic_write_no_partial_files(tmp_path):
    bs = BlobStore(tmp_path)
    bs.store("4" * 64, b"x" * 1024)
    # No .tmp leftover
    tmps = list(tmp_path.rglob("*.tmp"))
    assert tmps == []


def test_invalid_hash_rejected(tmp_path):
    bs = BlobStore(tmp_path)
    with pytest.raises(ValueError):
        bs.store("not-a-hash", b"x")
    with pytest.raises(ValueError):
        bs.store("a" * 63, b"x")


def test_delete_removes_existing_file(tmp_path):
    bs = BlobStore(tmp_path)
    rel = bs.store("5" * 64, b"data")
    assert (tmp_path / rel).is_file()
    bs.delete(rel)
    assert not (tmp_path / rel).is_file()


def test_delete_missing_file_is_idempotent(tmp_path):
    bs = BlobStore(tmp_path)
    bs.delete("blobs/00/" + "0" * 64 + ".eml")  # never existed, no raise


def test_delete_does_not_prune_shard_directory(tmp_path):
    bs = BlobStore(tmp_path)
    rel = bs.store("6" * 64, b"data")
    shard = (tmp_path / rel).parent
    bs.delete(rel)
    assert shard.is_dir()  # empty but still present


def test_delete_logs_warning_on_oserror(tmp_path, caplog, monkeypatch):
    """OSError during unlink (e.g. permission denied) is logged, not raised."""
    import logging
    from pathlib import Path

    bs = BlobStore(tmp_path)
    rel = bs.store("7" * 64, b"data")

    def fake_unlink(self, missing_ok=False):
        raise PermissionError("simulated permission denied")

    monkeypatch.setattr(Path, "unlink", fake_unlink)

    with caplog.at_level(logging.WARNING, logger="mailstore.storage.blob_store"):
        bs.delete(rel)  # must not raise

    assert any("failed to delete blob" in rec.message for rec in caplog.records)
