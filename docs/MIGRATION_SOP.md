# 新環境移植 SOP：claude-usage-bar

## 1. 專案簡介

macOS 選單列外掛（SwiftBar 插件），顯示 Claude 訂閱方案剩餘用量。單一 Python 腳本
`claude.5m.py`，只用標準函式庫 + 系統內建的 `curl` / `openssl` / `security`。
只在本機跑，沒有伺服器端。

## 2. 新機前置需求

- macOS
- Homebrew：`/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"`
- python3（舊機是 3.11；`/usr/bin/python3` 或 `brew install python` 都可以）
- 已登入 Claude 訂閱帳號的 `claude` CLI 或 Claude Desktop（至少一個）
- SwiftBar 不用先裝，`install.sh` 會用 `brew install --cask swiftbar` 裝

## 3. 舊機打包

```sh
cd ~/Documents/Jack/claude-usage-bar
git status && git push        # 先把 commit 推上去（壓縮檔也會帶 .git，但 GitHub 是第二份備份）
scripts/pack.sh               # 產出 ~/Documents/Jack/_migration/claude-usage-bar.tar.gz(.sha256)
```

約 100 KB。只排除 `__pycache__` 等快取。

## 4. 搬運與解包

AirDrop `claude-usage-bar.tar.gz` 與 `.sha256` 到新機（假設在 `~/Downloads`）：

```sh
cd ~/Downloads
shasum -a 256 -c claude-usage-bar.tar.gz.sha256
mkdir -p ~/Documents/Jack
tar -xzf claude-usage-bar.tar.gz -C ~/Documents/Jack
cd ~/Documents/Jack/claude-usage-bar
```

（也可以直接 `git clone https://github.com/JackViewLand/claude-usage-bar.git`，這個專案沒有需要帶走的未版控檔案。）

## 5. 初始化

```sh
scripts/init.sh --check   # 只檢查：工具、SwiftBar、插件目錄、已安裝插件是否與 repo 一致、Keychain 憑證項目
scripts/init.sh           # 檢查後呼叫 ./install.sh
```

`install.sh` 會：安裝 SwiftBar（沒有才裝）→ `defaults write com.ameba.SwiftBar PluginDirectory ~/SwiftBarPlugins`
→ **複製**（不是 symlink）`claude.5m.py` 到 `~/SwiftBarPlugins/` → 啟動 SwiftBar 並刷新
→ 用 osascript 把 SwiftBar 加進登入項目 → 檢查 Keychain 憑證並試跑一次插件。

## 6. 需要手動處理的項目

- **插件裝在 repo 外面**：實際被 SwiftBar 執行的是 `~/SwiftBarPlugins/claude.5m.py`（複製品，不綁 repo 路徑）。
  壓縮檔不含它，新機一定要跑 `scripts/init.sh` 或 `./install.sh`。之後改了 repo 裡的插件，也要重跑 `./install.sh` 才會生效。
- **SwiftBar 偏好設定**（`com.ameba.SwiftBar` 的 PluginDirectory）在 `~/Library/Preferences`，不會搬過去；install.sh 會重設。
- **登入項目**：install.sh 會跳「終端機想要控制系統事件」授權，按允許。被拒就到
  「系統設定 → 一般 → 登入項目與擴充功能」手動加 `/Applications/SwiftBar.app`，不然重開機後選單列是空的。
- **Keychain 憑證不會跟著搬**：
  - `claude` CLI：新機執行 `claude` 登入，產生 Keychain 項目 `Claude Code-credentials`。
  - Claude Desktop：新機登入 Claude Desktop；插件第一次讀 `Claude Safe Storage` 會跳 Keychain 授權，按「永遠允許」。
- **快取** `~/Library/Caches/claude-usage-bar/usage.json` 不用搬，第一次查詢會重建。
- `.claude/settings.local.json`（Claude Code 本機權限，沒進 git）會在壓縮檔裡；用 git clone 的話沒有，也不影響功能。
- 專案內沒有寫死 `/Users/...` 的絕對路徑（已 grep 確認），沒有 launchd / cron。

## 7. 驗證清單

- [ ] `scripts/init.sh --check` 全部沒有 ⚠️
- [ ] 選單列出現橘色 Claude 星芒加百分比（不在的話看主顯示器）
- [ ] 展開選單看到帳號區塊，沒有「連不上用量 API」或 `--`
- [ ] `osascript -e 'tell application "System Events" to get the name of every login item'` 清單裡有 SwiftBar
- [ ] 重開機後選單列仍然出現

## 8. 疑難排解

見 README.md「疑難排解」一節（重開機不見、沒有圖示、數字有 `?`、顯示 `--` 等）。
