#!/usr/bin/env bash
# 新環境初始化：檢查工具與憑證，必要時呼叫 install.sh 把插件裝進 SwiftBar。
# 可重複執行。
#
# 用法：
#   scripts/init.sh           檢查後執行 ./install.sh（安裝/更新 SwiftBar 插件）
#   scripts/init.sh --check   只檢查，不安裝、不複製任何東西
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

CHECK_ONLY=0
case "${1:-}" in
  --check) CHECK_ONLY=1 ;;
  "") ;;
  *) echo "用法：scripts/init.sh [--check]" >&2; exit 2 ;;
esac

PLUGIN_DIR="$HOME/SwiftBarPlugins"
PLUGIN="claude.5m.py"
missing=()
warn=0

echo "==> 檢查必要工具"
[ "$(uname -s)" = "Darwin" ] || { echo "❌ 這個專案只支援 macOS" >&2; exit 1; }
command -v brew    >/dev/null 2>&1 || missing+=("Homebrew：/bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\"")
command -v python3 >/dev/null 2>&1 || missing+=("python3：brew install python")
command -v curl    >/dev/null 2>&1 || missing+=("curl：macOS 內建，找不到代表系統異常")
command -v openssl >/dev/null 2>&1 || missing+=("openssl：macOS 內建（LibreSSL），或 brew install openssl")
command -v zsh     >/dev/null 2>&1 || missing+=("zsh：macOS 內建（install.sh 需要）")

if [ "${#missing[@]}" -gt 0 ]; then
  echo "❌ 缺少以下工具，請先安裝："
  for m in "${missing[@]}"; do echo "   - $m"; done
  exit 1
fi
echo "   brew / python3 ($(python3 --version 2>&1 | cut -d' ' -f2)) / curl / openssl 都在"

echo "==> 語法檢查 $PLUGIN"
python3 - "$PLUGIN" <<'PY'
import ast, sys
ast.parse(open(sys.argv[1], encoding="utf-8").read())
PY
echo "   OK"

echo "==> 檢查 SwiftBar 與插件安裝狀態"
if [ -d /Applications/SwiftBar.app ]; then
  echo "   SwiftBar 已安裝"
else
  echo "   ⚠️  SwiftBar 未安裝（install.sh 會用 brew install --cask swiftbar 安裝）"; warn=1
fi
cur_dir="$(defaults read com.ameba.SwiftBar PluginDirectory 2>/dev/null || true)"
if [ "$cur_dir" = "$PLUGIN_DIR" ]; then
  echo "   插件目錄：$cur_dir"
else
  echo "   ⚠️  SwiftBar 插件目錄目前是「${cur_dir:-未設定}」，install.sh 會設成 $PLUGIN_DIR"; warn=1
fi
if [ -f "$PLUGIN_DIR/$PLUGIN" ]; then
  if cmp -s "$PLUGIN" "$PLUGIN_DIR/$PLUGIN"; then
    echo "   已安裝的插件與 repo 版本一致"
  else
    echo "   ⚠️  $PLUGIN_DIR/$PLUGIN 與 repo 版本不同，執行 install.sh 會覆蓋成 repo 版本"; warn=1
  fi
else
  echo "   ⚠️  插件尚未安裝到 $PLUGIN_DIR"; warn=1
fi

echo "==> 檢查 Claude 憑證（只查項目是否存在，不讀密碼）"
if security find-generic-password -s "Claude Code-credentials" >/dev/null 2>&1; then
  echo "   claude CLI 憑證：有"
else
  echo "   ⚠️  claude CLI 憑證：沒有（在終端機執行 claude 並登入）"; warn=1
fi
if [ -f "$HOME/Library/Application Support/Claude/config.json" ]; then
  echo "   Claude Desktop 設定檔：有"
else
  echo "   Claude Desktop 設定檔：沒有（沒裝或沒登入 Claude Desktop 也能跑，只顯示 CLI 帳號）"
fi

if [ "$CHECK_ONLY" = "1" ]; then
  echo
  if [ "$warn" = "1" ]; then
    echo "檢查完成（有 ⚠️ 項目）。執行 scripts/init.sh（不帶 --check）會呼叫 ./install.sh 處理。"
  else
    echo "檢查完成，一切齊全。"
  fi
  exit 0
fi

echo
echo "==> 執行 ./install.sh"
./install.sh

echo
echo "下一步："
echo "  - 確認選單列出現橘色 Claude 星芒加百分比；手動刷新：open \"swiftbar://refreshallplugins\""
echo "  - 第一次讀 Claude Desktop 憑證會跳 Keychain 授權，按「永遠允許」"
echo "  - 加登入項目若被拒，到「系統設定 → 一般 → 登入項目與擴充功能」手動加入 SwiftBar"
