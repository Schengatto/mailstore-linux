"""Verify the architectural import rules from the spec.

  - imap/     imports nothing from storage/, search/, services/, ui/
  - storage/  imports nothing from imap/, search/, services/, ui/
  - search/   imports nothing from imap/, services/, ui/
  - services/ imports nothing from ui/

ui/ is intentionally not constrained here: it is the consumer of lower
layers (for display-only parsing, search index construction, etc.).

The check is textual via AST: catches direct `from mailstore.X import ...`.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "mailstore"

FORBIDDEN = {
    "imap": {
        "mailstore.storage",
        "mailstore.search",
        "mailstore.services",
        "mailstore.ui",
    },
    "storage": {
        "mailstore.imap",
        "mailstore.search",
        "mailstore.services",
        "mailstore.ui",
    },
    "search": {"mailstore.imap", "mailstore.services", "mailstore.ui"},
    "services": {"mailstore.ui"},
}


def _imports_in(file: Path) -> set[str]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                out.add(alias.name)
    return out


@pytest.mark.parametrize("module,forbidden", list(FORBIDDEN.items()))
def test_module_does_not_import_forbidden(module: str, forbidden: set[str]) -> None:
    module_dir = ROOT / module
    if not module_dir.exists():
        pytest.skip(f"{module} not present yet")
    violations: list[str] = []
    for py in module_dir.rglob("*.py"):
        imports = _imports_in(py)
        for imp in imports:
            for prefix in forbidden:
                if imp == prefix or imp.startswith(prefix + "."):
                    violations.append(f"{py.relative_to(ROOT.parent)}: {imp}")
    assert not violations, "forbidden imports:\n" + "\n".join(violations)
