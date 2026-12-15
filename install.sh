#!/usr/bin/env bash
# One-time setup for Keryx Node Sentinel on Linux: choose a folder, private Python environment, packages, application-menu entry.
# Usage: bash install.sh [install-folder]
SRC="$(cd "$(dirname "$0")" && pwd)" || exit 1

echo "Keryx Node Sentinel - one-time setup"
echo "Privacy: everything runs on your computer, no account, no telemetry, no private keys."
echo "The Sentinel looks up the KRX price, Keryx network data, your wallet balance and new releases online."
echo "Each can be switched off in its start menu. Details: PRIVACY.md"
echo
if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 was not found. Install it first, e.g.:  sudo apt install python3 python3-venv python3-pip"
  exit 1
fi
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "Python 3.10 or newer is required (found: $(python3 --version 2>&1))."
  exit 1
fi

# ---- install folder (argument, or ask; Enter keeps the current folder) ----
TARGET="$1"
if [ -z "$TARGET" ]; then
  echo "Install folder: $SRC"
  read -r -p "Press Enter to use this folder, or type another path: " TARGET
fi
TARGET="${TARGET:-$SRC}"
case "$TARGET" in "~"*) TARGET="$HOME${TARGET#\~}";; esac   # expand a leading ~
mkdir -p "$TARGET" 2>/dev/null || { echo "Could not create $TARGET"; exit 1; }
TARGET="$(cd "$TARGET" && pwd)"
if [ "$TARGET" != "$SRC" ]; then
  echo "Copying files to $TARGET ..."
  (cd "$SRC" && tar --exclude=./venv --exclude=__pycache__ --exclude=./.git --exclude=sentinel_state.json --exclude=keryx_data.db -cf - .) \
    | (cd "$TARGET" && tar -xf -) || { echo "Copy failed."; exit 1; }
fi
cd "$TARGET" || exit 1
DIR="$TARGET"
echo "Installing into: $DIR"

if [ ! -d venv ]; then
  echo "Creating the private environment ..."
  if ! python3 -m venv venv 2>/dev/null; then
    rm -rf venv
    echo "The venv module is missing. On Debian/Ubuntu install it with:  sudo apt install python3-venv"
    exit 1
  fi
fi
. venv/bin/activate
echo "Installing packages (takes a minute) ..."
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt || { echo "Package installation failed - check your internet connection."; exit 1; }
chmod +x start.sh 2>/dev/null

# application-menu entry (skipped silently if the folder is not writable)
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
if mkdir -p "$APPS" 2>/dev/null; then
  cat > "$APPS/keryx-node-sentinel.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Keryx Node Sentinel
Comment=Dashboard for Keryx miners
Exec=bash "$DIR/start.sh"
Path=$DIR
Terminal=true
Categories=Utility;
DESK
  echo "Added \"Keryx Node Sentinel\" to your application menu."
fi

echo
echo "Done. Installed in: $DIR"
echo "Start the Sentinel with:  bash \"$DIR/start.sh\"   (or from the application menu)"
echo "Optional AI explanations: bash \"$DIR/setup-ai.sh\""
