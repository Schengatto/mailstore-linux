"""Resolve the portable data directory.

The app NEVER writes outside of this directory. It is located either:
  1. At $MAILSTORE_DATA_DIR if that env var is set.
  2. At ./data/ next to sys.executable (the AppImage / dev script).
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
        exe_dir = Path(sys.executable).resolve().parent
        data = exe_dir / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "archives").mkdir(exist_ok=True)
    (data / ".tmp").mkdir(exist_ok=True)
    return data
