#!/bin/zsh
# 在 macOS 選單列安裝 Claude 用量顯示。重複執行是安全的。
set -euo pipefail

repo="${0:A:h}"
plugin_dir="$HOME/SwiftBarPlugins"

echo "==> 檢查 Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  echo "找不到 Homebrew，請先安裝：https://brew.sh" >&2
  exit 1
fi

echo "==> 檢查 SwiftBar"
if [[ -d /Applications/SwiftBar.app ]]; then
  echo "已安裝，略過"
else
  brew install --cask swiftbar
fi

echo "==> 設定插件目錄：$plugin_dir"
mkdir -p "$plugin_dir"
# 先寫好設定，SwiftBar 首次啟動就不會再跳出選擇資料夾的對話框
defaults write com.ameba.SwiftBar PluginDirectory -string "$plugin_dir"

echo "==> 安裝插件"
cp "$repo/claude.5m.py" "$plugin_dir/claude.5m.py"
chmod +x "$plugin_dir/claude.5m.py"

echo "==> 啟動 SwiftBar"
# 用完整路徑：剛用 brew 裝完時 LaunchServices 還沒登錄，open -a SwiftBar 會失敗
open /Applications/SwiftBar.app
sleep 2
open "swiftbar://refreshallplugins" || true

echo "==> 檢查資料來源"
if security find-generic-password -s "Claude Code-credentials" -w >/dev/null 2>&1; then
  echo "找到 Claude 憑證，選單列應該已經顯示用量。"
  "$plugin_dir/claude.5m.py" | sed -n '3,$p' | grep -Ev '^(---|重新整理)'
else
  echo "Keychain 裡找不到 Claude 憑證。"
  echo "請先在終端機執行 claude 並登入 Claude 訂閱帳號，數字才會出現。"
fi

echo
echo "完成。若選單列沒出現圖示，請確認 SwiftBar 顯示在「主顯示器」上"
echo "（系統設定 → 顯示器 → 排列方式，選單列白色長條所在的那台）。"
