# claude-usage-bar

在 macOS 選單列即時顯示 Claude 訂閱方案的剩餘用量。

```
🟠 87%
├─ Claude Code
│    5 小時視窗　剩餘 87%（02:29 重置）
│    週限額　　　剩餘 98%（08-09 00:59 重置）
├─ Claude Desktop
│    5 小時視窗　剩餘 77%（01:40 重置）
│    週限額　　　剩餘 97%（08-08 13:00 重置）
├─ 更新於 08-02 21:53（2 分鐘前）
└─ 重新整理
```

Claude Desktop 和 `claude` CLI 如果登入不同帳號，兩邊的用量是分開計的。
插件兩個都查、都列出來，**選單列的數字以 `claude` CLI 為主**，Desktop 只列在下拉選單裡；
CLI 沒登入時才改用 Desktop。登同一個帳號時會自動合併成一區。

要改成以 Desktop 為主，把 `claude.5m.py` 開頭的 `SOURCE_ORDER` 對調即可。

剩餘低於 40% 數字轉黃、低於 20% 轉紅。

## 安裝

需求：macOS、[Homebrew](https://brew.sh)，以及已登入 Claude 訂閱帳號的 Claude Desktop 或 `claude` CLI（有一個就能跑，兩個都有就兩個都顯示）。

```sh
git clone <這個 repo> claude-usage-bar
cd claude-usage-bar
./install.sh
```

腳本會自動安裝 SwiftBar、設定插件目錄、複製插件、把 SwiftBar 加進登入項目並啟動。
重複執行是安全的。

加登入項目那一步會跳一次「終端機想要控制系統事件」的授權對話框，按允許即可；
拒絕的話腳本會照樣裝完，只是重開機後選單列不會自己出現。

裝完選單列就會出現橘色 Claude 星芒加百分比。如果沒出現，往下看疑難排解。

## 手動安裝

如果你想自己來，或 `install.sh` 出錯：

```sh
brew install --cask swiftbar
mkdir -p ~/SwiftBarPlugins
defaults write com.ameba.SwiftBar PluginDirectory -string "$HOME/SwiftBarPlugins"
cp claude.5m.py ~/SwiftBarPlugins/
chmod +x ~/SwiftBarPlugins/claude.5m.py
open /Applications/SwiftBar.app
```

再到「系統設定 → 一般 → 登入項目與擴充功能」把 SwiftBar 加進去，
否則重開機後不會自動啟動。要用指令的話：

```sh
osascript -e 'tell application "System Events" to make login item at end with properties {path:"/Applications/SwiftBar.app", hidden:false}'
```

## 它從哪裡拿到數字

向 Anthropic 官方的用量端點查詢：

```
https://api.anthropic.com/api/oauth/usage
```

認證用的 OAuth token 有兩個來源，有哪個就用哪個：

- **`claude` CLI**：Keychain 裡的 `Claude Code-credentials`，明文 JSON。
- **Claude Desktop**：`config.json` 裡的 `oauth:tokenCache`，用 Electron safeStorage
  加密，金鑰在 Keychain 的 `Claude Safe Storage`。第一次讀會跳一次 Keychain 授權，
  按「永遠允許」後就不再跳。

插件只讀 token 拿來認證，不碰對話內容，除了這個端點之外不連任何地方。
回應會快取在 `~/Library/Caches/claude-usage-bar/usage.json`。
查詢失敗時沿用快取的舊值，並在百分比後面標一個 `?`。

## 不用選單列，只想查一次

```sh
./claude.5m.py
```

直接印出結果（會夾帶一行 base64 圖示資料，可忽略）。

## 疑難排解

**重開機後就不見了**
SwiftBar 沒被設成開機自動啟動。檢查：

```sh
osascript -e 'tell application "System Events" to get the name of every login item'
```

清單裡沒有 SwiftBar 的話，重跑 `./install.sh` 補上，或到
「系統設定 → 一般 → 登入項目與擴充功能」手動加入 `/Applications/SwiftBar.app`。

**選單列沒有任何東西**
SwiftBar 沒在跑，或插件目錄設錯。執行 `open -a SwiftBar`，然後確認
`defaults read com.ameba.SwiftBar PluginDirectory` 指向放插件的資料夾。

**只在一個螢幕看得到**
這是 macOS 的行為，選單列右側圖示只顯示在**主顯示器**上，沒辦法兩邊都顯示。
要換螢幕：系統設定 → 顯示器 → 排列方式，把代表選單列的白色長條拖到目標螢幕。
注意這會把時鐘、WiFi 等整排圖示一起搬過去。

**有數字但沒有圖示**
PNG 的 metadata 沒剝乾淨，見下方「換圖示」。

**數字和 Claude Desktop 的 Usage 頁對不上**
先展開選單看是不是列出了兩個帳號——Desktop 和 `claude` CLI 登入不同帳號時，
用量是分開計的，兩邊的數字和重置時間本來就不一樣。

**數字後面有 `?`**
這次查詢失敗，顯示的是快取的舊值。展開選單看對應帳號下的橘色說明。

**顯示 `--`**
兩個來源都沒有憑證，或憑證都已過期。登入 Claude Desktop，或在終端機執行 `claude` 登入。

## 自訂

**改刷新頻率**：改檔名即可，`claude.1m.py` 就是每分鐘。不用動內容。
（每個帳號每次刷新都是一次 API 查詢，刷太密會被端點限流回 429。）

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
