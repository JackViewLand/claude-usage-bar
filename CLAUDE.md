# claude-usage-bar

在 macOS 選單列顯示 Claude 訂閱方案的剩餘用量。

## 在新機器上要做什麼

使用者 clone 這個 repo 後，通常的意圖就是「把它裝起來」。直接執行：

```sh
./install.sh
```

腳本是冪等的，重複執行安全。它會依序：安裝 SwiftBar（若未安裝）→ 設定插件目錄
`~/SwiftBarPlugins` → 複製 `claude.5m.py` → 啟動並刷新 SwiftBar → 檢查快照檔是否存在。

裝完後確認選單列出現橘色 Claude 星芒加百分比即可。可用這行手動刷新：

```sh
open "swiftbar://refreshallplugins"
```

## 這個專案怎麼運作

`claude.5m.py` 是 SwiftBar 插件。SwiftBar 依檔名裡的 `5m` 每 5 分鐘執行它一次，
把 stdout 第一行顯示在選單列，`---` 之後的行變成下拉選單。

資料來源是 Claude Desktop 自己寫在本機的快照檔：

```
~/Library/Application Support/Claude/plan-usage-history.json
```

由 Claude 官方客戶端向伺服器取得後保存，本專案只做唯讀，不連網、不上傳任何東西。
快照格式（無官方文件，靠觀察得出）：`samples` 陣列，每筆有 `t`（毫秒時間戳）和
`u`（各限額已用百分比）。`u.fh` 是 5 小時視窗，其餘 key 視為週限額。

## 修改時要知道的事

**圖示必須剝除 metadata。** SwiftBar 的 `image=` 參數讀不到含 EXIF/XMP 的 PNG——
選單列會只顯示文字、圖不出現，且不會報錯。`sips` 縮圖後 metadata 仍會殘留原始尺寸，
光縮圖不夠。必須只保留 `IHDR / PLTE / IDAT / IEND / tRNS` 這幾個 chunk。
剝除工具在 `tools/strip-png.py`。尺寸用 16px，36px 在選單列會過大。

**顏色門檻**在 `claude.5m.py` 開頭的 `WARN_BELOW` / `DANGER_BELOW`。
警告色刻意用黃而非橘，避免和標誌本身的橘撞色。

**改刷新頻率**直接改檔名（`claude.1m.py`），不用動內容。但數字是 Claude Desktop
抓回來的，刷太快也不會更即時。

## 已知限制

- Claude Desktop 沒開時快照不會更新，超過 6 小時的資料會在數字後標 `?`
- macOS 的選單列圖示只顯示在主顯示器，這是系統行為，無法讓兩個螢幕都顯示
- 重置時間是「採樣時間 + 5 小時」的估算，不是伺服器回傳的真實視窗結束點
