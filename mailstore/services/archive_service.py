"""ArchiveService - create, list, and open archives.

An archive is a self-contained namespace under data/archives/<name>/ that
holds catalog.db + blobs/. Multiple archives can coexist in one data dir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from mailstore.storage.blob_store import BlobStore
from mailstore.storage.database import Database

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


@dataclass
class Archive:
    name: str
    root: Path
    db: Database
    blobs: BlobStore

    def close(self) -> None:
        self.db.close()

    def delete_message_by_id(self, message_id: int) -> None:
        """Hard-delete a single message + tombstone + blob file.

        If message_id does not exist the call is a no-op (no tombstone
        recorded, since we have no content_hash to tombstone).
        """
        row = self.db.get_message(message_id)
        if row is None:
            return
        content_hash = row["content_hash"]
        blob_path = row["blob_path"]
        self.db.delete_message(content_hash)
        self.blobs.delete(blob_path)

    def delete_folder_contents(self, folder_id: int) -> int:
        """Recursively delete all messages placed in folder_id and subfolders.

        Folder rows are preserved. Returns the count of messages deleted.
        """
        pairs = self.db.delete_messages_in_folder(folder_id, recursive=True)
        for _chash, blob_path in pairs:
            self.blobs.delete(blob_path)
        return len(pairs)


class ArchiveService:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.archives_dir = self.data_dir / "archives"
        self.archives_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_name(name: str) -> None:
        if not name or not _NAME_RE.match(name):
            raise ValueError(
                f"invalid archive name {name!r}: use letters, digits, '_', '-'"
            )

    def create(self, name: str) -> Archive:
        self._validate_name(name)
        root = self.archives_dir / name
        if root.exists():
            raise FileExistsError(f"archive {name!r} already exists")
        root.mkdir(parents=True)
        db = Database.open(root / "catalog.db")
        blobs = BlobStore(root)
        return Archive(name=name, root=root, db=db, blobs=blobs)

    def open(self, name: str) -> Archive:
        self._validate_name(name)
        root = self.archives_dir / name
        if not (root / "catalog.db").is_file():
            raise FileNotFoundError(f"archive {name!r} does not exist")
        db = Database.open(root / "catalog.db")
        blobs = BlobStore(root)
        return Archive(name=name, root=root, db=db, blobs=blobs)

    def list(self) -> list[Archive]:
        out: list[Archive] = []
        for entry in sorted(self.archives_dir.iterdir()):
            if entry.is_dir() and (entry / "catalog.db").is_file():
                out.append(self.open(entry.name))
        return out
