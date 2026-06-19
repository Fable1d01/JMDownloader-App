#!/usr/bin/env bash
#
# Builds the Windows green (portable) zip for JM Helper.
#
# Pipeline:
#   1. Freeze the Python worker with PyInstaller (onedir) -> dist/jm_worker/
#   2. Build the Flutter desktop app in release mode
#   3. Assemble a staging tree: the release runner output plus the frozen
#      worker dropped into a `worker/` subfolder next to flutter_desktop.exe
#      (WorkerLaunchConfig.resolve() looks for worker/jm_worker.exe there)
#   4. Zip the staging tree into dist/JMHelper-windows-<version>.zip
#
# Run from the repo root inside the worker venv:
#   bash scripts/package_windows.sh
#
set -euo pipefail

# --- locate repo root (this script lives in <root>/scripts) -----------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

WORKER_DIR="$ROOT/services/jm_worker"
APP_DIR="$ROOT/apps/flutter_desktop"
VENV_PY="$WORKER_DIR/.venv/Scripts/python.exe"

VERSION="$(grep -m1 '^version' "$WORKER_DIR/pyproject.toml" | sed -E 's/.*"(.*)".*/\1/')"
STAGE="$ROOT/dist/JMHelper-windows"
ZIP_PATH="$ROOT/dist/JMHelper-windows-$VERSION.zip"

echo ">> repo root: $ROOT"
echo ">> version:   $VERSION"

# --- 1. freeze the worker ---------------------------------------------------
echo ">> [1/4] freezing worker with PyInstaller"
(cd "$WORKER_DIR" && "$VENV_PY" -m PyInstaller --noconfirm jm_worker.spec)

# --- 2. build the flutter release -------------------------------------------
echo ">> [2/4] building flutter windows release"
(cd "$APP_DIR" && flutter build windows --release)

# --- 3. assemble staging tree -----------------------------------------------
echo ">> [3/4] assembling staging tree at $STAGE"
RELEASE_DIR="$APP_DIR/build/windows/x64/runner/Release"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -r "$RELEASE_DIR"/. "$STAGE/"
# Drop the frozen worker (onedir) under worker/ next to the app exe.
cp -r "$WORKER_DIR/dist/jm_worker" "$STAGE/worker"

# --- 4. zip -----------------------------------------------------------------
echo ">> [4/4] zipping -> $ZIP_PATH"
rm -f "$ZIP_PATH"
# PowerShell needs native Windows paths, not Git Bash's /d/... POSIX form.
STAGE_WIN="$(cygpath -w "$STAGE")"
ZIP_WIN="$(cygpath -w "$ZIP_PATH")"
powershell -NoProfile -Command \
  "Compress-Archive -Path '$STAGE_WIN\\*' -DestinationPath '$ZIP_WIN' -Force"

echo ">> done: $ZIP_PATH"
