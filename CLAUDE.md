# claude-usage-bar

在 macOS 選單列顯示 Claude 訂閱方案的剩餘用量。

## 在新機器上要做什麼

使用者 clone 這個 repo 後，通常的意圖就是「把它裝起來」。直接執行：

```sh
./install.sh
```

腳本是冪等的，重複執行安全。它會依序：安裝 SwiftBar（若未安裝）→ 設定插件目錄
`~/SwiftBarPlugins` → 複製 `claude.5m.py` → 啟動並刷新 SwiftBar → 檢查 Keychain 憑證。

裝完後確認選單列出現橘色 Claude 星芒加百分比即可。可用這行手動刷新：

```sh
open "swiftbar://refreshallplugins"
```

## 這個專案怎麼運作

`claude.5m.py` 是 SwiftBar 插件。SwiftBar 依檔名裡的 `5m` 每 5 分鐘執行它一次，
把 stdout 第一行顯示在選單列，`---` 之後的行變成下拉選單。

資料來源是 Anthropic 官方的用量端點 `https://api.anthropic.com/api/oauth/usage`，
帶 `anthropic-beta: oauth-2025-04-20` header（沒帶會被拒），token 從 Keychain 的
`Claude Code-credentials` 項目取得——就是 `claude` CLI 登入後存的那份。

回應裡 `limits` 陣列是最好用的部分：每筆有 `kind`（`session` / `weekly_all` / …）、
`percent`（已用百分比）、`resets_at`。頂層另有 `five_hour` / `seven_day` 等舊欄位，
內容重複，插件只讀 `limits`。結果快取在 `~/Library/Caches/claude-usage-bar/usage.json`。

早期版本讀的是 `~/Library/Application Support/Claude/plan-usage-history.json`，
但現在的 Claude Desktop 不會寫這個檔，所以已經改掉，別再回去用它。

## 修改時要知道的事

**圖示必須剝除 metadata。** SwiftBar 的 `image=` 參數讀不到含 EXIF/XMP 的 PNG——
選單列會只顯示文字、圖不出現，且不會報錯。`sips` 縮圖後 metadata 仍會殘留原始尺寸，
光縮圖不夠。必須只保留 `IHDR / PLTE / IDAT / IEND / tRNS` 這幾個 chunk。
剝除工具在 `tools/strip-png.py`。尺寸用 16px，36px 在選單列會過大。

**顏色門檻**在 `claude.5m.py` 開頭的 `WARN_BELOW` / `DANGER_BELOW`。
警告色刻意用黃而非橘，避免和標誌本身的橘撞色。

**必須用 curl 而不是 urllib 發請求。** python.org 版的 Python 沒裝 CA bundle，
`urllib` 會直接 `CERTIFICATE_VERIFY_FAILED`；`curl` 走 macOS 系統信任存放區，
而且 macOS 一定有。SwiftBar 用的 python3 是哪一個並不保證，所以不能賭。

**改刷新頻率**直接改檔名（`claude.1m.py`），不用動內容。但每次刷新都是一次
API 查詢，不建議刷得太密。

## 已知限制

- 憑證過期（`claude` 太久沒登入）時查詢會 401，選單列退回快取值並標 `?`
- macOS 的選單列圖示只顯示在主顯示器，這是系統行為，無法讓兩個螢幕都顯示
- 用量端點沒有官方文件，欄位可能隨時改變
