#!/usr/bin/env bash
# Convenience wrapper: rebuild the MailStore Linux AppImage (Electron version)
# from the current working tree.
#
# Usage:
#   ./rebuild-appimage-electron.sh              # run tests, then build
#   ./rebuild-appimage-electron.sh --skip-tests # build only, skip the test suite
#
# The underlying build uses electron-builder and drops the final artifact
# in dist/ at the repository root.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
ELECTRON_DIR="$REPO_ROOT/mailstore-electron"

if [[ ! -d "$ELECTRON_DIR" ]]; then
  echo "ERROR: $ELECTRON_DIR not found." >&2
  exit 1
fi

cd "$ELECTRON_DIR"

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

# Ensure node and npm are available.
if ! command -v node >/dev/null 2>&1; then
  echo "ERROR: node is required but not found." >&2
  exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "ERROR: npm is required but not found." >&2
  exit 1
fi

# Install dependencies if node_modules is missing.
if [[ ! -d node_modules ]]; then
  echo ">>> Installing npm dependencies"
  npm install
  echo
fi

if [[ "$SKIP_TESTS" -eq 0 ]]; then
  # better-sqlite3 may be left compiled against Electron's ABI by a prior
  # electron-builder run. Vitest runs under Node, so rebuild for the current
  # Node ABI before testing. electron-builder will rebuild for Electron again
  # during packaging (npmRebuild is on by default).
  echo ">>> Rebuilding native modules for Node (tests)"
  npm rebuild better-sqlite3
  echo

  echo ">>> Running test suite with vitest"
  npx vitest run
  echo
fi

# Remove any stale build output so we never accidentally run a previous build.
rm -rf dist release

echo ">>> Compiling main process (TypeScript)"
npx tsc -p tsconfig.main.json
echo

echo ">>> Building renderer (Vite)"
npx vite build --config vite.config.ts
echo

# Rebuild native modules for Electron's ABI. If tests were run above we left
# better-sqlite3 compiled for Node; electron-builder may skip rebuilding if it
# thinks the binaries are already present, so force it explicitly here.
echo ">>> Rebuilding native modules for Electron"
npx --no-install electron-rebuild -f -w better-sqlite3
echo

echo ">>> Packaging AppImage (electron-builder)"
npx electron-builder --linux AppImage
echo

SRC=$(ls -1 release/MailStore*Linux*.AppImage 2>/dev/null | head -1 || true)
if [[ -z "$SRC" ]]; then
  echo "ERROR: build completed but no AppImage found in release/." >&2
  exit 1
fi

# --------------------------------------------------------------------------
# Repack with FUSE-less appimagetool (static squashfuse runtime)
# electron-builder uses an old AppImage runtime that requires libfuse2.
# We re-pack with the continuous release of appimagetool, which uses a
# static runtime — same approach as the Python AppImage build.
# --------------------------------------------------------------------------

echo ">>> Repacking AppImage with FUSE-less runtime"

EXTRACT_DIR="$(mktemp -d -t mailstore-electron-extract-XXXXXX)"
trap 'rm -rf "$EXTRACT_DIR"' EXIT

cd "$EXTRACT_DIR"
"$ELECTRON_DIR/$SRC" --appimage-extract >/dev/null
APPDIR="$EXTRACT_DIR/squashfs-root"

# Download appimagetool if not cached.
APPIMAGETOOL_CACHE="$REPO_ROOT/.cache/appimagetool-x86_64.AppImage"
if [[ ! -x "$APPIMAGETOOL_CACHE" ]]; then
  mkdir -p "$(dirname "$APPIMAGETOOL_CACHE")"
  echo "   Downloading appimagetool..."
  curl -sL "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage" \
    -o "$APPIMAGETOOL_CACHE"
  chmod +x "$APPIMAGETOOL_CACHE"
fi

# Move artifact to dist/ at repo root, normalising the filename.
DIST_DIR="$REPO_ROOT/dist"
mkdir -p "$DIST_DIR"
rm -f "$DIST_DIR"/MailStoreLinux-*.AppImage

VERSION=$(node -p "require('$ELECTRON_DIR/package.json').version")
DEST="$DIST_DIR/MailStoreLinux-${VERSION}-x86_64.AppImage"

ARCH=x86_64 "$APPIMAGETOOL_CACHE" --appimage-extract-and-run "$APPDIR" "$DEST" 2>&1 | tail -5
chmod +x "$DEST"

# Remove the original (FUSE-requiring) AppImage from release/.
rm -f "$ELECTRON_DIR/$SRC"

echo "Build complete."
echo "  Artifact: $DEST"
echo "  Size:     $(du -h "$DEST" | cut -f1)"
echo
echo "Run it with:"
echo "  $DEST"
