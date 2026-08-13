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

echo "==> 設定開機自動啟動"
# SwiftBar 自己不會註冊登入項目，不設的話重開機後選單列就是空的
if login_items="$(osascript -e 'tell application "System Events" to get the name of every login item' 2>/dev/null)"; then
  if print -r -- "$login_items" | grep -qE '(^|, )SwiftBar(, |$)'; then
    echo "已設定，略過"
  elif osascript -e 'tell application "System Events" to make login item at end with properties {path:"/Applications/SwiftBar.app", hidden:false}' >/dev/null 2>&1; then
    echo "已加入登入項目"
  else
    echo "加入登入項目失敗，請手動到「系統設定 → 一般 → 登入項目與擴充功能」加入 SwiftBar。"
  fi
else
  echo "讀不到登入項目清單（通常是控制「系統事件」的自動化權限被拒）。"
  echo "請手動到「系統設定 → 一般 → 登入項目與擴充功能」把 SwiftBar 加進去，"
  echo "否則下次重開機選單列不會出現。"
fi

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
