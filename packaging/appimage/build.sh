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

# --------------------------------------------------------------------------
# Phase 1: Build base AppImage with python-appimage
# --------------------------------------------------------------------------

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
echo "Phase 1 done: base AppImage at $TARGET"

# --------------------------------------------------------------------------
# Phase 2: Bundle system libraries for portability on Linux Mint / Ubuntu
# --------------------------------------------------------------------------

echo ">>> Bundling system libraries for portability..."

EXTRACT_DIR="$(mktemp -d -t mailstore-appimage-extract-XXXXXX)"
trap 'rm -rf "$STAGE_DIR" "$EXTRACT_DIR"' EXIT

# Extract AppImage contents
cd "$EXTRACT_DIR"
"$TARGET" --appimage-extract >/dev/null 2>&1
APPDIR="$EXTRACT_DIR/squashfs-root"

# Directory for bundled system libs
BUNDLE_LIB="$APPDIR/usr/lib/bundled"
mkdir -p "$BUNDLE_LIB"

# Libs that may not be present on a fresh Linux Mint 22 install.
# We download the .deb packages and extract the shared objects.
DEB_DIR="$(mktemp -d -t mailstore-debs-XXXXXX)"
trap 'rm -rf "$STAGE_DIR" "$EXTRACT_DIR" "$DEB_DIR"' EXIT

# List of packages to bundle (package_name:lib_glob pairs)
BUNDLE_PACKAGES=(
  "libxcb-cursor0:libxcb-cursor.so*"
  "libxkbcommon0:libxkbcommon.so*"
  "libxkbcommon-x11-0:libxkbcommon-x11.so*"
  "libxcb-icccm4:libxcb-icccm.so*"
  "libxcb-image0:libxcb-image.so*"
  "libxcb-keysyms1:libxcb-keysyms.so*"
  "libxcb-randr0:libxcb-randr.so*"
  "libxcb-render0:libxcb-render.so*"
  "libxcb-render-util0:libxcb-render-util.so*"
  "libxcb-shape0:libxcb-shape.so*"
  "libxcb-shm0:libxcb-shm.so*"
  "libxcb-sync1:libxcb-sync.so*"
  "libxcb-util1:libxcb-util.so*"
  "libxcb-xfixes0:libxcb-xfixes.so*"
  "libxcb-xkb1:libxcb-xkb.so*"
  "libxcb1:libxcb.so*"
  "libx11-xcb1:libX11-xcb.so*"
  "libegl1:libEGL.so*"
  "libgl1:libGL.so*"
  "libglx0:libGLX.so*"
  "libglvnd0:libGLdispatch.so*"
  "libfontconfig1:libfontconfig.so*"
  "libfreetype6:libfreetype.so*"
  "libdbus-1-3:libdbus-1.so*"
)

echo "   Downloading system library packages..."
cd "$DEB_DIR"
for entry in "${BUNDLE_PACKAGES[@]}"; do
  pkg="${entry%%:*}"
  apt-get download "$pkg" 2>/dev/null || echo "   WARNING: could not download $pkg (may need manual install on target)"
done

echo "   Extracting and bundling shared libraries..."
for entry in "${BUNDLE_PACKAGES[@]}"; do
  pkg="${entry%%:*}"
  glob="${entry#*:}"
  deb_file=$(ls "${pkg}"_*.deb 2>/dev/null | head -1)
  if [[ -n "$deb_file" ]]; then
    tmpext="$(mktemp -d)"
    dpkg-deb -x "$deb_file" "$tmpext" 2>/dev/null
    # Copy all matching .so files (follow symlinks to get real files)
    find "$tmpext" -name "$glob" \( -type f -o -type l \) | while read -r lib; do
      cp -aL "$lib" "$BUNDLE_LIB/" 2>/dev/null || cp -a "$lib" "$BUNDLE_LIB/" 2>/dev/null || true
    done
    rm -rf "$tmpext"
  fi
done

# Create symlinks for versioned libs
cd "$BUNDLE_LIB"
for f in *.so.*.*.*; do
  base="${f%%.*}"
  # Create .so.N symlink (e.g., libxcb-cursor.so.0 -> libxcb-cursor.so.0.0.0)
  major_link="${base}.so.$(echo "$f" | sed 's/.*\.so\.\([0-9]*\).*/\1/')"
  [[ ! -e "$major_link" ]] && ln -sf "$f" "$major_link" 2>/dev/null || true
done
cd "$REPO_ROOT"

BUNDLED_COUNT=$(ls "$BUNDLE_LIB"/*.so* 2>/dev/null | wc -l)
echo "   Bundled $BUNDLED_COUNT shared library files"

# --------------------------------------------------------------------------
# Phase 3: Patch AppRun to set LD_LIBRARY_PATH and Qt plugin path
# --------------------------------------------------------------------------

cat > "$APPDIR/AppRun" << 'APPRUN_EOF'
#!/bin/bash

# If running from an extracted image, then export APPDIR
if [ -z "${APPIMAGE}" ]; then
    self="$(readlink -f -- "$0")"
    export APPDIR="${self%/*}"
fi

# Python + site-packages root inside the AppImage
PYTHON_PREFIX="${APPDIR}/opt/python3.12"
SITE_PACKAGES="${PYTHON_PREFIX}/lib/python3.12/site-packages"

# Qt6 paths inside PyQt6 wheel
QT6_DIR="${SITE_PACKAGES}/PyQt6/Qt6"

# Set library search path: bundled system libs + Qt6 libs
export LD_LIBRARY_PATH="${APPDIR}/usr/lib/bundled:${QT6_DIR}/lib:${LD_LIBRARY_PATH:-}"

# Tell Qt where to find its plugins (platform, imageformats, etc.)
export QT_PLUGIN_PATH="${QT6_DIR}/plugins"

# Tell Qt to use the bundled XCB platform plugin
export QT_QPA_PLATFORM_PLUGIN_PATH="${QT6_DIR}/plugins/platforms"

# Disable Qt's automatic high-DPI scaling quirks that can cause issues
# on some Linux Mint configurations
export QT_AUTO_SCREEN_SCALE_FACTOR=1

# XDG data dirs for icon themes / fonts
if [ -n "${XDG_DATA_DIRS:-}" ]; then
    export XDG_DATA_DIRS="${APPDIR}/usr/share:${XDG_DATA_DIRS}"
else
    export XDG_DATA_DIRS="${APPDIR}/usr/share:/usr/local/share:/usr/share"
fi

# Launch MailStore Linux
exec "${APPDIR}/usr/bin/python3.12" -m mailstore "$@"
APPRUN_EOF
chmod +x "$APPDIR/AppRun"

echo "   AppRun patched with library paths"

# --------------------------------------------------------------------------
# Phase 4: Repack AppImage
# --------------------------------------------------------------------------

echo ">>> Repacking AppImage..."

# Download appimagetool if not available
APPIMAGETOOL=""
if command -v appimagetool >/dev/null 2>&1; then
  APPIMAGETOOL="appimagetool"
else
  APPIMAGETOOL_BIN="$EXTRACT_DIR/appimagetool"
  if [[ ! -x "$APPIMAGETOOL_BIN" ]]; then
    echo "   Downloading appimagetool..."
    curl -sL "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage" \
      -o "$APPIMAGETOOL_BIN"
    chmod +x "$APPIMAGETOOL_BIN"
  fi
  APPIMAGETOOL="$APPIMAGETOOL_BIN"
fi

# appimagetool needs FUSE or --appimage-extract-and-run
ARCH=x86_64 "$APPIMAGETOOL" --appimage-extract-and-run "$APPDIR" "$TARGET" 2>&1

chmod +x "$TARGET"

echo
echo "Built: $TARGET"
echo "Size:  $(du -h "$TARGET" | cut -f1)"
