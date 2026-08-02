# claude-usage-bar

在 macOS 選單列即時顯示 Claude 訂閱方案的剩餘用量。

```
🟠 84%
├─ 5 小時視窗　剩餘 84%（約 02:23 重置）
├─ 週限額　　　剩餘 98%
├─ 採樣於 08-02 21:23（2 分鐘前）
└─ 重新整理
```

剩餘低於 40% 數字轉黃、低於 20% 轉紅。所有資料只在本機讀取，不連網、不上傳。

## 安裝

需求：macOS、[Homebrew](https://brew.sh)、已安裝並登入的 Claude Desktop。

```sh
git clone <這個 repo> claude-usage-bar
cd claude-usage-bar
./install.sh
```

腳本會自動安裝 SwiftBar、設定插件目錄、複製插件並啟動。重複執行是安全的。

裝完選單列就會出現橘色 Claude 星芒加百分比。如果沒出現，往下看疑難排解。

## 手動安裝

如果你想自己來，或 `install.sh` 出錯：

```sh
brew install --cask swiftbar
mkdir -p ~/SwiftBarPlugins
defaults write com.ameba.SwiftBar PluginDirectory -string "$HOME/SwiftBarPlugins"
cp claude.5m.py ~/SwiftBarPlugins/
chmod +x ~/SwiftBarPlugins/claude.5m.py
open -a SwiftBar
```

## 它從哪裡拿到數字

Claude Desktop 會把用量快照存在本機：

```
~/Library/Application Support/Claude/plan-usage-history.json
```

這份檔案由 Claude 官方客戶端向伺服器取得後保存，本專案只是唯讀解析它。
不讀取 token、對話內容或帳號資訊，也不會發出任何網路請求。

因為資料是 Claude Desktop 抓的，**Claude Desktop 沒開的時候數字不會更新**。
超過 6 小時的舊資料會在百分比後面標一個 `?`。

## 不用選單列，只想查一次

```sh
./claude.5m.py
```

直接印出結果（會夾帶一行 base64 圖示資料，可忽略）。

## 疑難排解

**選單列沒有任何東西**
SwiftBar 沒在跑，或插件目錄設錯。執行 `open -a SwiftBar`，然後確認
`defaults read com.ameba.SwiftBar PluginDirectory` 指向放插件的資料夾。

**只在一個螢幕看得到**
這是 macOS 的行為，選單列右側圖示只顯示在**主顯示器**上，沒辦法兩邊都顯示。
要換螢幕：系統設定 → 顯示器 → 排列方式，把代表選單列的白色長條拖到目標螢幕。
注意這會把時鐘、WiFi 等整排圖示一起搬過去。

**有數字但沒有圖示**
PNG 的 metadata 沒剝乾淨，見下方「換圖示」。

**數字一直不動**
Claude Desktop 沒開。開啟並用一次，快照才會更新。

**顯示 `--`**
找不到快照檔，代表 Claude Desktop 沒裝或還沒登入使用過。

## 自訂

**改刷新頻率**：改檔名即可，`claude.1m.py` 就是每分鐘。不用動內容。
（數字是 Claude Desktop 抓的，刷太快也不會更即時。）

**改顏色門檻**：`claude.5m.py` 開頭的 `WARN_BELOW` / `DANGER_BELOW`。

**換圖示**：SwiftBar 讀不到含 EXIF/XMP 的 PNG，而且不會報錯，只會安靜地不顯示圖。
必須把 metadata 剝乾淨：

```sh
sips -Z 16 你的圖.png --out /tmp/mark.png
./tools/strip-png.py /tmp/mark.png
```

把輸出貼進 `claude.5m.py` 末端的 `MARK` 常數。尺寸用 16px，36px 在選單列會過大。

## 授權

MIT。Claude 標誌的著作權與商標權屬於 Anthropic，本專案僅在本機顯示用途使用。
這是非官方的個人工具，與 Anthropic 無隸屬或背書關係。
