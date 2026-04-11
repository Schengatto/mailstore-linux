"""Tests for ArchiveService."""

from __future__ import annotations

import pytest

from mailstore.services.archive_service import Archive, ArchiveService


def test_create_archive(tmp_path):
    svc = ArchiveService(tmp_path)
    arc = svc.create("tiscali")
    assert isinstance(arc, Archive)
    assert (tmp_path / "archives" / "tiscali" / "catalog.db").is_file()
    assert (tmp_path / "archives" / "tiscali" / "blobs").is_dir()


def test_create_existing_raises(tmp_path):
    svc = ArchiveService(tmp_path)
    svc.create("x")
    with pytest.raises(FileExistsError):
        svc.create("x")


def test_list_archives(tmp_path):
    svc = ArchiveService(tmp_path)
    svc.create("a")
    svc.create("b")
    names = sorted(a.name for a in svc.list())
    assert names == ["a", "b"]


def test_open_archive(tmp_path):
    svc = ArchiveService(tmp_path)
    svc.create("foo")
    arc = svc.open("foo")
    assert arc.name == "foo"
    assert arc.db is not None
    assert arc.blobs is not None


def test_open_missing_raises(tmp_path):
    svc = ArchiveService(tmp_path)
    with pytest.raises(FileNotFoundError):
        svc.open("doesnotexist")


def test_invalid_name_raises(tmp_path):
    svc = ArchiveService(tmp_path)
    for bad in ("../escape", "with/slash", "", "."):
        with pytest.raises(ValueError):
            svc.create(bad)
