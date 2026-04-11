#!/usr/bin/env bash
# Convenience wrapper: rebuild the MailStore Linux AppImage from the current
# working tree.
#
# Usage:
#   ./rebuild-appimage.sh              # run tests, then build
#   ./rebuild-appimage.sh --skip-tests # build only, skip the test suite
#
# The underlying build is done by packaging/appimage/build.sh, which calls
# python-appimage and drops the artifact in dist/.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$REPO_ROOT"

SKIP_TESTS=0
for arg in "$@"; do
  case "$arg" in
    --skip-tests) SKIP_TESTS=1 ;;
    -h|--help)
      sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

# Prefer the project venv if present; otherwise fall back to system python3.
if [[ -x ".venv/bin/python" ]]; then
  PY=".venv/bin/python"
else
  PY="$(command -v python3)"
fi

if [[ "$SKIP_TESTS" -eq 0 ]]; then
  echo ">>> Running test suite with $PY"
  "$PY" -m pytest -q
  echo
fi

# python-appimage must be importable as a module. The build script invokes
# `python-appimage` from PATH; if it is only installed inside the venv, put
# the venv's bin on PATH for the duration of the build.
if [[ -x ".venv/bin/python-appimage" ]]; then
  export PATH="$REPO_ROOT/.venv/bin:$PATH"
fi

# Ensure python-appimage is available (install if missing).
if ! command -v python-appimage >/dev/null 2>&1; then
  echo ">>> python-appimage not found, installing..."
  "$PY" -m pip install python-appimage 2>&1
  if ! command -v python-appimage >/dev/null 2>&1; then
    echo "ERROR: python-appimage still not found in PATH after install." >&2
    echo "Install manually with: $PY -m pip install python-appimage" >&2
    exit 1
  fi
fi

# Ensure curl is available (needed to download appimagetool and debs).
if ! command -v curl >/dev/null 2>&1; then
  echo "ERROR: curl is required but not found." >&2
  exit 1
fi

# Remove any stale AppImage so we never accidentally run a previous build.
rm -f dist/MailStoreLinux-*.AppImage

echo ">>> Building AppImage (with bundled system libraries)"
bash packaging/appimage/build.sh

BUILT=$(ls -1 dist/MailStoreLinux-*.AppImage 2>/dev/null | head -1 || true)
if [[ -z "$BUILT" ]]; then
  echo "ERROR: build completed but no AppImage found in dist/." >&2
  exit 1
fi

echo
echo "Build complete."
echo "  Artifact: $BUILT"
echo "  Size:     $(du -h "$BUILT" | cut -f1)"
echo
echo "Run it with:"
echo "  $BUILT"
