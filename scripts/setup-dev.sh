#!/usr/bin/env bash
# Set up a development environment for mailstore-linux.
#
# What this script does:
#   1. Installs system packages required by PyQt6/WebEngine on Debian/Ubuntu/Mint.
#   2. Creates a Python virtual environment in .venv (if missing).
#   3. Installs the project in editable mode with the "dev" extras.
#
# Usage:
#   ./scripts/setup-dev.sh
#
# After completion, activate the venv with:
#   source .venv/bin/activate

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

VENV_DIR="${VENV_DIR:-.venv}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

log() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*" >&2; }
die() { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }

# --------------------------------------------------------------------------
# Phase 1: system packages (Debian/Ubuntu/Mint)
# --------------------------------------------------------------------------
install_system_packages() {
    if ! command -v apt-get >/dev/null 2>&1; then
        warn "apt-get not found: skipping system package installation."
        warn "Install the equivalents of: python3, python3-venv, python3-dev,"
        warn "build-essential, libgl1, libxkbcommon0, libegl1, libnss3,"
        warn "libxcb-cursor0, libxcb-xinerama0, libxcb-keysyms1, libxcb-image0,"
        warn "libxcb-icccm4, libxcb-randr0, libxcb-render-util0, libxcb-shape0,"
        warn "libasound2t64 (or libasound2), libdbus-1-3, libfontconfig1,"
        warn "libxkbfile1, libglib2.0-0, libsecret-1-0 for your distribution."
        return
    fi

    log "Installing system packages (sudo required)..."
    local pkgs=(
        python3
        python3-venv
        python3-dev
        python3-pip
        build-essential
        pkg-config
        git
        libgl1
        libegl1
        libglib2.0-0
        libdbus-1-3
        libfontconfig1
        libnss3
        libxkbcommon0
        libxkbfile1
        libxcb-cursor0
        libxcb-xinerama0
        libxcb-keysyms1
        libxcb-image0
        libxcb-icccm4
        libxcb-randr0
        libxcb-render-util0
        libxcb-shape0
        libxcb-shm0
        libxcb-util1
        libsecret-1-0
    )

    # libasound has different names across releases.
    if apt-cache show libasound2t64 >/dev/null 2>&1; then
        pkgs+=(libasound2t64)
    else
        pkgs+=(libasound2)
    fi

    sudo apt-get update
    sudo apt-get install -y --no-install-recommends "${pkgs[@]}"
}

# --------------------------------------------------------------------------
# Phase 2: Python virtual environment
# --------------------------------------------------------------------------
create_venv() {
    if [[ ! -d "$VENV_DIR" ]]; then
        log "Creating virtual environment in $VENV_DIR"
        "$PYTHON_BIN" -m venv "$VENV_DIR"
    else
        log "Reusing existing virtual environment in $VENV_DIR"
    fi
}

# --------------------------------------------------------------------------
# Phase 3: Python dependencies
# --------------------------------------------------------------------------
install_python_deps() {
    # shellcheck disable=SC1091
    source "$VENV_DIR/bin/activate"

    log "Upgrading pip/setuptools/wheel"
    python -m pip install --upgrade pip setuptools wheel

    log "Installing mailstore-linux with dev extras (editable)"
    python -m pip install -e ".[dev]"
}

# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
main() {
    command -v "$PYTHON_BIN" >/dev/null 2>&1 || die "$PYTHON_BIN not found in PATH"

    local py_version
    py_version=$("$PYTHON_BIN" -c 'import sys; print("%d.%d" % sys.version_info[:2])')
    log "Using Python $py_version ($PYTHON_BIN)"
    "$PYTHON_BIN" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
        || die "Python >= 3.11 is required (found $py_version)"

    install_system_packages
    create_venv
    install_python_deps

    cat <<EOF

$(log "Development environment ready.")

Next steps:
  source $VENV_DIR/bin/activate
  pytest                 # run the test suite
  mailstore              # launch the application
  ruff check .           # lint
  mypy mailstore         # type-check
EOF
}

main "$@"
