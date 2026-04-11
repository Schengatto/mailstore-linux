"""Shared pytest fixtures."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from mailstore.storage.blob_store import BlobStore
from mailstore.storage.database import Database
from tests.fakes.fake_imap import FakeFolder, FakeImap, FakeMessage


def make_eml(subject: str, from_addr: str, body: str, uid_seed: int = 0) -> bytes:
    return (
        f"From: {from_addr}\r\n"
        f"To: me@example.com\r\n"
        f"Subject: {subject}\r\n"
        f"Message-ID: <{uid_seed}@example.com>\r\n"
        f"Date: Mon, 1 Apr 2024 09:00:00 +0000\r\n"
        f"\r\n"
        f"{body}\r\n"
    ).encode()


@dataclass
class TmpArchive:
    root: Path
    db: Database
    blobs: BlobStore


@pytest.fixture
def tmp_archive(tmp_path) -> TmpArchive:
    root = tmp_path / "archive"
    root.mkdir()
    db = Database.open(root / "catalog.db")
    blobs = BlobStore(root)
    return TmpArchive(root=root, db=db, blobs=blobs)


@pytest.fixture
def sample_inbox_fake_imap() -> FakeImap:
    folders = {
        "INBOX": FakeFolder(
            name="INBOX",
            uidvalidity=42,
            messages=[
                FakeMessage(uid=1, raw=make_eml("primo", "alice@example.com", "ciao", 1)),
                FakeMessage(uid=2, raw=make_eml("secondo", "bob@example.com", "salve", 2)),
                FakeMessage(uid=3, raw=make_eml("terzo", "carol@example.com", "buongiorno", 3)),
            ],
        ),
        "Sent": FakeFolder(
            name="Sent",
            uidvalidity=7,
            messages=[
                FakeMessage(uid=10, raw=make_eml("inviata", "me@example.com", "hi", 10)),
            ],
        ),
    }
    return FakeImap(folders)
