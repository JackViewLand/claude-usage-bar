# claude-usage-bar

在 macOS 選單列顯示 Claude 訂閱方案的剩餘用量。

## 在新機器上要做什麼

使用者 clone 這個 repo 後，通常的意圖就是「把它裝起來」。直接執行：

```sh
./install.sh
```

腳本是冪等的，重複執行安全。它會依序：安裝 SwiftBar（若未安裝）→ 設定插件目錄
`~/SwiftBarPlugins` → 複製 `claude.5m.py` → 啟動並刷新 SwiftBar →
把 SwiftBar 加進登入項目 → 檢查 Keychain 憑證。

裝完後確認選單列出現橘色 Claude 星芒加百分比即可。可用這行手動刷新：

```sh
open "swiftbar://refreshallplugins"
```

## 這個專案怎麼運作

`claude.5m.py` 是 SwiftBar 插件。SwiftBar 依檔名裡的 `5m` 每 5 分鐘執行它一次，
把 stdout 第一行顯示在選單列，`---` 之後的行變成下拉選單。

資料來源是 Anthropic 官方的用量端點 `https://api.anthropic.com/api/oauth/usage`，
帶 `anthropic-beta: oauth-2025-04-20` header（沒帶會被拒）。

回應裡 `limits` 陣列是最好用的部分：每筆有 `kind`（`session` / `weekly_all` / …）、
`percent`（已用百分比）、`resets_at`。頂層另有 `five_hour` / `seven_day` 等舊欄位，
內容重複，插件只讀 `limits`。結果快取在 `~/Library/Caches/claude-usage-bar/usage.json`，
以來源為 key 分開存。

## 兩個憑證來源

**Claude Desktop 和 claude CLI 可以登入不同帳號**，那樣兩邊的百分比和重置時間都會不同。
這不是 bug，插件把兩個都查、都列出來。

顯示順序和主要來源都由 `SOURCE_ORDER` 決定：選單列的數字只反映第一個查得到的來源
（目前是 `claude` CLI），其餘帳號只出現在下拉選單。要改成以 Desktop 為主就對調它。
注意這代表選單列不會反映次要帳號——次要帳號快用完時只有展開選單才看得到。

兩邊登同一個帳號時數字會一模一樣，這時 `dedupe()` 會合併成一個區塊、不顯示帳號標題。

| 來源 | 憑證位置 | 取法 |
| --- | --- | --- |
| `claude` CLI | Keychain `Claude Code-credentials` | 明文 JSON，直接讀 |
| Claude Desktop | `~/Library/Application Support/Claude/config.json` 的 `oauth:tokenCache` | 加密，見下 |

Desktop 那份是 Electron safeStorage（也就是 Chromium OSCrypt）加密的：base64 解開後
前 3 bytes 是版本標記 `v10`，其後為 AES-128-CBC 密文；金鑰是 Keychain 項目
`Claude Safe Storage` 的密碼經 `PBKDF2-HMAC-SHA1(salt="saltysalt", iterations=1003, dklen=16)`
導出，IV 是 16 個空白字元。解密用 `openssl`，因為 Python 標準函式庫沒有 AES。
解出來是一個 dict，同一帳號會有多筆不同 scope 的 token，數字都一樣，取最晚過期的即可。

讀 `Claude Safe Storage` 會跳一次 Keychain 授權（那個項目的 ACL 只允許 Claude.app），
按「永遠允許」後就不再跳。

早期版本讀的是 `~/Library/Application Support/Claude/plan-usage-history.json`，
但現在的 Claude Desktop 不會寫這個檔，所以已經改掉，別再回去用它。

## 修改時要知道的事

**圖示必須剝除 metadata。** SwiftBar 的 `image=` 參數讀不到含 EXIF/XMP 的 PNG——
選單列會只顯示文字、圖不出現，且不會報錯。`sips` 縮圖後 metadata 仍會殘留原始尺寸，
光縮圖不夠。必須只保留 `IHDR / PLTE / IDAT / IEND / tRNS` 這幾個 chunk。
剝除工具在 `tools/strip-png.py`。尺寸用 16px，36px 在選單列會過大。

**SwiftBar 不會自己註冊登入項目。** 只是 `open` 它，重開機後就沒人啟動，
選單列會整個空掉——插件和設定都還在，但看起來像壞了。`install.sh` 用
`osascript` 對 System Events 加登入項目來處理，並先讀清單確保冪等。
這一步會跳一次自動化授權對話框；被拒時腳本不中止，只印出手動設定的指引。

**顏色門檻**在 `claude.5m.py` 開頭的 `WARN_BELOW` / `DANGER_BELOW`。
警告色刻意用黃而非橘，避免和標誌本身的橘撞色。

**必須用 curl 而不是 urllib 發請求。** python.org 版的 Python 沒裝 CA bundle，
`urllib` 會直接 `CERTIFICATE_VERIFY_FAILED`；`curl` 走 macOS 系統信任存放區，
而且 macOS 一定有。SwiftBar 用的 python3 是哪一個並不保證，所以不能賭。

**改刷新頻率**直接改檔名（`claude.1m.py`），不用動內容。但每次刷新都是一次
API 查詢，不建議刷得太密。

## 已知限制

- 憑證過期時查詢會 401，該來源退回快取值並標 `?`
- 用量端點自己會限流，刷太密會拿到 429（一般 5 分鐘一次不會踩到）
- Desktop 憑證的解密方式依賴 Electron safeStorage 的實作細節，官方改版可能失效
- macOS 的選單列圖示只顯示在主顯示器，這是系統行為，無法讓兩個螢幕都顯示
- 用量端點沒有官方文件，欄位可能隨時改變
