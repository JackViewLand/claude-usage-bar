#!/usr/bin/env python3

# <xbar.title>Claude Usage</xbar.title>
# <xbar.version>v1.3</xbar.version>
# <xbar.desc>顯示 Claude 訂閱方案的剩餘用量（讀取 Claude Desktop 的本機快照）</xbar.desc>
# <xbar.dependencies>python3</xbar.dependencies>

"""SwiftBar / xbar 插件：顯示 Claude 剩餘用量。

檔名中的 5m 代表每 5 分鐘刷新一次。
資料來源是 Claude Desktop 自己寫在本機的快照檔，本插件只做唯讀。
"""

import datetime
import json
import os

SNAPSHOT = os.path.expanduser(
    "~/Library/Application Support/Claude/plan-usage-history.json"
)
# 快照超過 6 小時就視為過期（與 GlassQuota 的判定一致）
STALE_AFTER = datetime.timedelta(hours=6)
# 5 小時視窗在快照裡的 key，其餘 key 一律當成週限額
SESSION_KEY = "fh"
# 剩餘百分比低於這些門檻時，選單列數字改色。
# 用黃色而非橘色，避免和標誌本身的橘撞在一起。
WARN_BELOW = 40
DANGER_BELOW = 20

# Claude 標誌的 base64 PNG，字串定義在檔案末端。
MARK = ""


def color_for(remaining):
    if remaining < DANGER_BELOW:
        return "red"
    if remaining < WARN_BELOW:
        return "yellow"
    return None


def menu_bar_line(text, color=None):
    """組出選單列那一行：文字 | 參數（參數之間用空格分隔）。"""
    params = [f"image={MARK}"]
    if color:
        params.append(f"color={color}")
    return f"{text} | " + " ".join(params)


def unavailable(reason):
    """選單列顯示灰底提示，而不是讓 SwiftBar 顯示錯誤符號。"""
    print(menu_bar_line("--"))
    print("---")
    print(f"{reason} | color=gray")
    print("重新整理 | refresh=true")


def load_latest():
    with open(SNAPSHOT, encoding="utf-8") as f:
        samples = json.load(f)["samples"]

    usable = [s for s in samples if isinstance(s.get("u"), dict) and s["u"]]
    if not usable:
        return None, None

    latest = max(usable, key=lambda s: s["t"])
    captured_at = datetime.datetime.fromtimestamp(latest["t"] / 1000)
    usage = {k: v for k, v in latest["u"].items() if isinstance(v, (int, float))}
    return captured_at, usage


def main():
    if not os.path.exists(SNAPSHOT):
        unavailable("找不到快照檔，請先登入 Claude Desktop")
        return

    try:
        captured_at, usage = load_latest()
    except (json.JSONDecodeError, KeyError, OSError):
        unavailable("快照檔無法解析")
        return

    if not usage:
        unavailable("快照檔沒有可用的用量資料")
        return

    session = usage.get(SESSION_KEY)
    weekly = [v for k, v in usage.items() if k != SESSION_KEY]
    strictest_used = max([session or 0] + weekly)
    remaining = max(0, min(100, round(100 - strictest_used)))

    age = datetime.datetime.now() - captured_at
    stale = age > STALE_AFTER

    # 過期時選單列標記問號，避免把舊數字當成現況
    suffix = "?" if stale else ""
    print(menu_bar_line(f"{remaining}%{suffix}", color_for(remaining)))
    print("---")

    if session is not None:
        window_end = captured_at + datetime.timedelta(hours=5)
        print(f"5 小時視窗　剩餘 {100 - session:g}%（約 {window_end:%H:%M} 重置）")
    if weekly:
        print(f"週限額　　　剩餘 {100 - max(weekly):g}%")

    print("---")
    minutes = int(age.total_seconds() // 60)
    print(f"採樣於 {captured_at:%m-%d %H:%M}（{minutes} 分鐘前）| color=gray")
    if stale:
        print("⚠️ 快照已過期，請開啟 Claude Desktop | color=orange")
    print("重新整理 | refresh=true")


# 放在最後，避免這一大串 base64 擋住上面的程式邏輯。
#
# 來源是 GlassQuota 的 ClaudeMark.png，16px。
# 重點：SwiftBar 讀不到含 EXIF/XMP 的 PNG，必須把輔助 chunk 剝乾淨，
# 只留 IHDR / PLTE / IDAT / IEND / tRNS，否則選單列只會顯示文字沒有圖。
# sips 縮圖後 metadata 還會殘留原始尺寸，光縮圖是不夠的。
MARK = (
    "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAC+ElEQVQ4EX1SW2hUZxCemf/fc7LrkppQFGlzs97WCNr0EhSR+CQt"
    "9EVaWkzUgBVBEtq+1Liu5bTIVvtURVBUTDSXpwYCgVKh0CebB4M3vCS0aVBEiUaT0LiXs+ef8T+bbEgpOIfD/3Hmm+/M/80gLArx"
    "PBoLxg8L8fDqH7qvhKlxr7Uskwverj/e8/ci6gKkBWTBTZgu58A/xH5w8q9T7W6Yy/n+FxrN4B+epxdzS/g/Au96P08LUXdFVK/l"
    "p1MfhSQC2YAgM9s9L7iV2l338GjLldHknmIuzBdV7xxt2RgHaJuUwvGMjhxxfP9TZP7W5gdAZBkDXL/rHYy7/vQvMVc3ZNmcDYvD"
    "KHaARqMwf/amqKFoYBryCMm4ozffT+7eAQLlAuqGzk2driyLNDzNBWfWHOsZmCufF6hPd92cxch7Ang9CuZ3ZEy89M0/BMYDwkoi"
    "2LlE097nOf/PTG38K0SUkgCWQOkcSe3a5wikmbnCspR9A5fQCQT/fanUJ7ECzQoWNrmO2pBl1Yf3Uq0fR6GwNW9g2qpNkcKJgoG3"
    "HOQOAq5mnvuZ9SELpB5aQ7XlPSZUt3x0TmsCGrOcNUQSR8E6FlkJCMaIFBRaun3InrbtF4IwLILXhHAsXzDj9Scujv7vCrc7dq2M"
    "KfRAcKOISdgxRhQh5BmvGoR+B2Cb1XxfKaz0KfL1wnLc8FqXvhEUUgqw2QfpNCxRRDUhwLXCplorXcNGalele3c+/v5AdDbI1sgS"
    "elTsINyyFfnRwTKllmcYvrQef2Bv8TkTdlrciCyuncSHBtQQCS/XHG9958S5mdD44h40eZ7tzv1msirWSKKiJIEHSu9TLKtIYEbK"
    "Ix0oUkVsHjDQb4HO/FRa7blFApC1P3aNRJ5kKwiD86x027pj3ePW1C3W0MlE8vLzAFWbHX+K3Fi/EfCaAOxg5lc5BGE4eTQMen8i"
    "fenqr+3trsCz9YDqQphLpHv77iabJ2xJrj7dMxl+e22IndfIdy3N95ItK15HfAWr40pctwFpDgAAAABJRU5ErkJggg=="
)

if __name__ == "__main__":
    main()
