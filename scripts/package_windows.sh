#!/usr/bin/env bash
#
# 为 JMDownloader 构建 Windows 绿色（便携版）zip。
#
# 流程：
#   1. 用 PyInstaller（onedir 模式）冻结 Python worker -> dist/jm_worker/
#   2. 从中文路径启动冻结后的 worker，执行打包冒烟测试
#   3. 以 release 模式构建 Flutter 桌面应用
#   4. 组装暂存目录树：release runner 的输出，加上冻结后的 worker
#      放到 JMDownloader.exe 旁边的 `worker/` 子目录中
#      （WorkerLaunchConfig.resolve() 会在那里查找 worker/jm_worker.exe）
#   5. 将暂存目录树打包为 dist/JMDownloader-windows-<version>.zip
#
# 在 worker venv 中从仓库根目录运行：
#   bash scripts/package_windows.sh
#
set -euo pipefail

# --- 定位仓库根目录（本脚本位于 <root>/scripts）-----------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

WORKER_DIR="$ROOT/services/jm_worker"
APP_DIR="$ROOT/apps/flutter_desktop"
VENV_PY="$WORKER_DIR/.venv/Scripts/python.exe"

VERSION="$(grep -m1 '^version' "$WORKER_DIR/pyproject.toml" | sed -E 's/.*"(.*)".*/\1/')"
STAGE="$ROOT/dist/JMDownloader-windows"
ZIP_PATH="$ROOT/dist/JMDownloader-windows-$VERSION.zip"

echo ">> repo root: $ROOT"
echo ">> version:   $VERSION"

# --- 1. 冻结 worker ---------------------------------------------------------
echo ">> [1/5] freezing worker with PyInstaller"
(cd "$WORKER_DIR" && "$VENV_PY" -m PyInstaller --noconfirm jm_worker.spec)

# --- 2. 中文路径打包冒烟测试 -----------------------------------------------
echo ">> [2/5] smoke testing frozen worker from a CJK path"
JM_WORKER_DIST_DIR="$WORKER_DIR/dist/jm_worker" \
  "$VENV_PY" -B -m pytest -p no:cacheprovider \
  "$WORKER_DIR/tests/test_packaged_worker_startup.py" -q

# --- 3. 构建 flutter release ------------------------------------------------
echo ">> [3/5] building flutter windows release"
(cd "$APP_DIR" && flutter build windows --release)

# --- 4. 组装暂存目录树 ------------------------------------------------------
echo ">> [4/5] assembling staging tree at $STAGE"
RELEASE_DIR="$APP_DIR/build/windows/x64/runner/Release"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -r "$RELEASE_DIR"/. "$STAGE/"
# 把冻结后的 worker（onedir）放到应用 exe 旁边的 worker/ 目录下。
cp -r "$WORKER_DIR/dist/jm_worker" "$STAGE/worker"

# --- 5. zip -----------------------------------------------------------------
echo ">> [5/5] zipping -> $ZIP_PATH"
rm -f "$ZIP_PATH"
# PowerShell 需要原生 Windows 路径，而不是 Git Bash 的 /d/... POSIX 形式。
STAGE_WIN="$(cygpath -w "$STAGE")"
ZIP_WIN="$(cygpath -w "$ZIP_PATH")"
powershell -NoProfile -Command \
  "Compress-Archive -Path '$STAGE_WIN\\*' -DestinationPath '$ZIP_WIN' -Force"

echo ">> done: $ZIP_PATH"
