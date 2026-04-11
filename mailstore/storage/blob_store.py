"""Sharded blob pool for raw .eml bytes.

Layout: <archive_root>/blobs/<first2hex>/<sha256hex>.eml
Sharding by the first 2 hex chars of the sha256 caps any directory at ~1/256
of the total messages, keeping ext4/exFAT happy on archives with millions of
messages.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


class BlobStore:
    """Read/write raw .eml files keyed by sha256 hex."""

    def __init__(self, archive_root: Path) -> None:
        self.root = archive_root
        (self.root / "blobs").mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_hash(h: str) -> None:
        if not _HASH_RE.match(h):
            raise ValueError(f"invalid sha256 hex: {h!r}")

    def relative_path(self, h: str) -> str:
        self._validate_hash(h)
        return f"blobs/{h[:2]}/{h}.eml"

    def absolute_path(self, h: str) -> Path:
        return self.root / self.relative_path(h)

    def exists(self, h: str) -> bool:
        return self.absolute_path(h).is_file()

    def store(self, h: str, raw: bytes) -> str:
        """Atomically write the blob; idempotent if it already exists."""
        rel = self.relative_path(h)
        target = self.root / rel
        if target.is_file():
            return rel
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".eml.tmp")
        with open(tmp, "wb") as fp:
            fp.write(raw)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, target)
        return rel

    def read(self, relative_path: str) -> bytes:
        return (self.root / relative_path).read_bytes()

    def delete(self, relative_path: str) -> None:
        """Remove a blob file. Idempotent: missing file is not an error.

        Does not prune the parent shard directory even if empty.
        Non-ENOENT errors (permissions etc.) are logged and swallowed so the
        caller can keep processing other blobs.
        """
        import logging

        target = self.root / relative_path
        try:
            target.unlink(missing_ok=True)
        except OSError as exc:
            logging.getLogger(__name__).warning(
                "failed to delete blob %s: %s", relative_path, exc
            )
