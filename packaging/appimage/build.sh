#!/usr/bin/env bash
# Build a portable AppImage for MailStore Linux using python-appimage.
#
# Requirements (build host):
#   - Python 3.12
#   - pip
#   - python-appimage  (pip install python-appimage)
#   - x86_64 Linux with glibc (target: manylinux2014)
#   - internet access (to fetch the Python base AppImage)
#
# Output:
#   dist/MailStoreLinux-<version>-x86_64.AppImage

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
DIST_DIR="$REPO_ROOT/dist"
APPDIR_SRC="$REPO_ROOT/packaging/appimage"
mkdir -p "$DIST_DIR"

VERSION=$(python3 -c "import tomllib; print(tomllib.load(open('$REPO_ROOT/pyproject.toml','rb'))['project']['version'])")

echo "Building MailStore Linux AppImage v$VERSION"

# python-appimage reads requirements.txt from the appdir as pip arguments.
# We materialise a temporary appdir with an absolute path to the repo so that
# `pip install <REPO_ROOT>` installs our package.
STAGE_DIR="$(mktemp -d -t mailstore-appimage-XXXXXX)"
trap 'rm -rf "$STAGE_DIR"' EXIT

cp -a "$APPDIR_SRC"/* "$STAGE_DIR/"
sed -i "s|{{REPO_ROOT}}|$REPO_ROOT|g" "$STAGE_DIR/requirements.txt"

# Build from STAGE_DIR. python-appimage drops the .AppImage in CWD.
pushd "$STAGE_DIR" >/dev/null
python-appimage build app \
  --python-version 3.12 \
  --name MailStoreLinux \
  --linux-tag manylinux2014_x86_64 \
  "$STAGE_DIR"
popd >/dev/null

# Move the produced AppImage to dist/.
BUILT=$(ls "$STAGE_DIR"/MailStoreLinux-*.AppImage 2>/dev/null | head -1 || true)
if [[ -z "$BUILT" ]]; then
  echo "ERROR: python-appimage did not produce an AppImage" >&2
  exit 1
fi
TARGET="$DIST_DIR/MailStoreLinux-${VERSION}-x86_64.AppImage"
mv "$BUILT" "$TARGET"
chmod +x "$TARGET"

echo
echo "Built: $TARGET"
echo "Size:  $(du -h "$TARGET" | cut -f1)"
