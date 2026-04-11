"""Resolve the portable data directory.

The app NEVER writes outside of this directory. Resolution order:
  1. $MAILSTORE_DATA_DIR if set (explicit override).
  2. <dir-of-AppImage>/data when running inside an AppImage. The AppImage
     runtime sets the $APPIMAGE env var to the absolute path of the .AppImage
     file, so we anchor the portable data dir next to that file — NOT next
     to sys.executable, which would point inside the read-only squashfs
     FUSE mount and be wiped on exit.
  3. <dir-of-sys.executable>/data as a last-resort fall-back, used when the
     app is launched as a regular Python script in a writable venv.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def resolve_data_dir() -> Path:
    """Return the absolute path to the data directory, creating it if missing."""
    override = os.environ.get("MAILSTORE_DATA_DIR")
    if override:
        data = Path(override).resolve()
    else:
        appimage = os.environ.get("APPIMAGE")
        if appimage:
            data = Path(appimage).resolve().parent / "data"
        else:
            exe_dir = Path(sys.executable).resolve().parent
            if os.access(exe_dir, os.W_OK):
                data = exe_dir / "data"
            else:
                # Running from a system Python or non-writable location;
                # fall back to XDG data directory.
                xdg = os.environ.get("XDG_DATA_HOME") or str(
                    Path.home() / ".local" / "share"
                )
                data = Path(xdg) / "mailstore"
    data.mkdir(parents=True, exist_ok=True)
    (data / "archives").mkdir(exist_ok=True)
    (data / ".tmp").mkdir(exist_ok=True)
    return data
