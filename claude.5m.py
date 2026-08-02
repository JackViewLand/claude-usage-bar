#!/usr/bin/env python3

# <xbar.title>Claude Usage</xbar.title>
# <xbar.version>v2.0</xbar.version>
# <xbar.desc>顯示 Claude 訂閱方案的剩餘用量（查詢 Anthropic 官方用量 API）</xbar.desc>
# <xbar.dependencies>python3</xbar.dependencies>

"""SwiftBar / xbar 插件：顯示 Claude 剩餘用量。

檔名中的 5m 代表每 5 分鐘刷新一次。
資料來源是 Anthropic 的 OAuth 用量端點，認證用的 token 取自 Keychain 裡
Claude Code 存的那份憑證。取回的結果會快取在本機，連線失敗時沿用舊值並標記過期。
"""

import datetime
import json
import os
import subprocess

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
# Claude Code 登入後把 OAuth 憑證存在這個 Keychain 項目裡
KEYCHAIN_SERVICE = "Claude Code-credentials"
CACHE = os.path.expanduser("~/Library/Caches/claude-usage-bar/usage.json")
# 快取超過 6 小時就視為過期，數字後面標問號
STALE_AFTER = datetime.timedelta(hours=6)
TIMEOUT = 10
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


class UsageError(Exception):
    """訊息直接顯示給使用者看，所以要寫成人話。"""


def access_token():
    """從 Keychain 取出 Claude Code 的 OAuth access token。"""
    raw = subprocess.run(
        ["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
    )
    if raw.returncode != 0:
        raise UsageError("Keychain 裡找不到 Claude 憑證，請先執行 claude 登入")
    try:
        return json.loads(raw.stdout)["claudeAiOauth"]["accessToken"]
    except (json.JSONDecodeError, KeyError):
        raise UsageError("Keychain 憑證格式無法解析")


def fetch(token):
    """用 curl 而不是 urllib：python.org 版的 Python 沒有 CA bundle，
    urllib 會 CERTIFICATE_VERIFY_FAILED，而 curl 走的是 macOS 系統信任存放區。"""
    proc = subprocess.run(
        [
            "curl", "-sS", "--max-time", str(TIMEOUT),
            "-H", f"Authorization: Bearer {token}",
            # 沒帶這個 header 端點會拒絕 OAuth token
            "-H", "anthropic-beta: oauth-2025-04-20",
            "-w", "\n%{http_code}",
            USAGE_URL,
        ],
        capture_output=True,
        text=True,
        timeout=TIMEOUT + 5,
    )
    if proc.returncode != 0:
        raise UsageError("連不上用量 API")

    body, _, status = proc.stdout.rpartition("\n")
    if status == "401" or status == "403":
        raise UsageError("憑證已過期，請重新執行 claude 登入")
    if status != "200":
        raise UsageError(f"用量 API 回應 {status}")

    try:
        return json.loads(body)
    except json.JSONDecodeError:
        raise UsageError("用量 API 回傳的內容無法解析")


def save_cache(payload):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    body = {"fetched_at": datetime.datetime.now().timestamp(), "usage": payload}
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(body, f)


def load_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            body = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None, None
    fetched_at = datetime.datetime.fromtimestamp(body["fetched_at"])
    return fetched_at, body["usage"]


def parse_reset(value):
    """把 API 回傳的 ISO 時間轉成本地時間。"""
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value).astimezone()
    except ValueError:
        return None


def display_width(text):
    """中日韓字元佔兩個半形寬，用來把標籤對齊成一欄。"""
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in text)


def pad_to(text, width):
    """補到指定寬度：先用全形空白，剩下的奇數半形寬用普通空白補。"""
    gap = width - display_width(text)
    return "　" * (gap // 2) + " " * (gap % 2)


def label_for(limit):
    """把 API 的 limit 種類翻成選單裡的中文標籤。"""
    if limit.get("group") == "session":
        return "5 小時視窗"
    kind = limit.get("kind", "")
    if kind == "weekly_all":
        return "週限額"
    if kind.startswith("weekly_"):
        return f"週限額（{kind[len('weekly_'):].title()}）"
    return kind or "未知限額"


def limits_from(payload):
    """取出有百分比的限額，已用最多的排前面。"""
    rows = [
        limit
        for limit in payload.get("limits", [])
        if isinstance(limit.get("percent"), (int, float))
    ]
    return sorted(rows, key=lambda limit: limit["percent"], reverse=True)


def main():
    fetched_at, payload = None, None
    error = None

    try:
        payload = fetch(access_token())
        fetched_at = datetime.datetime.now()
        save_cache(payload)
    except UsageError as exc:
        error = str(exc)
    except (OSError, subprocess.SubprocessError):
        error = "無法執行查詢用量的指令"

    # 這次取不到就退回快取，讓選單列不要突然變空白
    if payload is None:
        fetched_at, payload = load_cache()
        if payload is None:
            unavailable(error or "沒有可用的用量資料")
            return

    rows = limits_from(payload)
    if not rows:
        unavailable("API 沒有回傳任何限額資料")
        return

    strictest_used = max(limit["percent"] for limit in rows)
    remaining = max(0, min(100, round(100 - strictest_used)))

    age = datetime.datetime.now() - fetched_at
    stale = bool(error) or age > STALE_AFTER

    # 過期時選單列標記問號，避免把舊數字當成現況
    suffix = "?" if stale else ""
    print(menu_bar_line(f"{remaining}%{suffix}", color_for(remaining)))
    print("---")

    labels = [label_for(limit) for limit in rows]
    width = max(display_width(label) for label in labels)
    for limit, label in zip(rows, labels):
        line = f"{label}{pad_to(label, width)}　剩餘 {100 - limit['percent']:g}%"
        resets_at = parse_reset(limit.get("resets_at"))
        if resets_at:
            same_day = resets_at.date() == datetime.datetime.now().astimezone().date()
            stamp = f"{resets_at:%H:%M}" if same_day else f"{resets_at:%m-%d %H:%M}"
            line += f"（{stamp} 重置）"
        print(line)

    print("---")
    minutes = int(age.total_seconds() // 60)
    print(f"更新於 {fetched_at:%m-%d %H:%M}（{minutes} 分鐘前）| color=gray")
    if error:
        print(f"⚠️ {error} | color=orange")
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
