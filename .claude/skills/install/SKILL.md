---
name: install
description: 在這台 Mac 上安裝 claude-usage-bar 選單列插件。當使用者說要安裝、部署、設定這個專案，或在新機器上 clone 後想把它跑起來時使用。
---

# 安裝 claude-usage-bar

## 做法

執行專案根目錄的安裝腳本：

```sh
./install.sh
```

腳本是冪等的，重複執行安全。它會安裝 SwiftBar、設定插件目錄 `~/SwiftBarPlugins`、
複製插件、啟動 SwiftBar 並刷新，最後把 SwiftBar 加進登入項目。

## 執行後要確認的事

1. 腳本最後會印出資料來源檢查結果。若顯示找不到憑證，代表使用者兩邊都沒登入——
   請他們登入 Claude Desktop 或在終端機執行 `claude` 登入，數字才會出現。

2. 第一次執行插件時，讀 Claude Desktop 的憑證會跳一次 Keychain 授權對話框，
   請使用者按「永遠允許」，之後就不會再跳。加登入項目那步也會跳一次
   控制「系統事件」的自動化授權，同樣請他們允許。

3. 請使用者確認選單列出現了橘色 Claude 星芒加百分比。

## 使用者回報問題時

**重開機後就不見了**：SwiftBar 沒被設成開機自動啟動——這是最常見的原因，
插件和設定通常都還在。用
`osascript -e 'tell application "System Events" to get the name of every login item'`
確認清單裡有沒有 SwiftBar，沒有就重跑 `./install.sh` 補上。

**看不到任何東西**：先確認 SwiftBar 有在跑（`pgrep -x SwiftBar`），
再確認 `defaults read com.ameba.SwiftBar PluginDirectory` 指向 `~/SwiftBarPlugins`。

**只有一個螢幕看得到**：這是 macOS 的行為，不是 bug。選單列右側圖示只顯示在主顯示器。
要換螢幕得到「系統設定 → 顯示器 → 排列方式」拖動白色長條，且會連帶搬動所有選單列圖示。
沒有辦法讓兩個螢幕同時顯示。

**有數字但沒圖示**：PNG metadata 沒剝乾淨。用 `tools/strip-png.py` 重新產生 base64，
細節見 CLAUDE.md 的「修改時要知道的事」。

**數字後面有 `?`**：這次查詢失敗，顯示的是快取值。展開選單會在對應帳號下寫原因，
常見是憑證過期（重新登入）或連不上網。

**數字和 Claude Desktop 的 Usage 頁對不上**：Desktop 和 `claude` CLI 登入不同帳號時，
用量是分開計的。展開選單會看到兩個帳號各自的數字，這是正常的。

## 手動刷新

```sh
open "swiftbar://refreshallplugins"
```
