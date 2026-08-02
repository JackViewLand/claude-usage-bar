#!/usr/bin/env python3

# <xbar.title>Claude Usage</xbar.title>
# <xbar.version>v3.0</xbar.version>
# <xbar.desc>顯示 Claude 訂閱方案的剩餘用量（查詢 Anthropic 官方用量 API）</xbar.desc>
# <xbar.dependencies>python3</xbar.dependencies>

"""SwiftBar / xbar 插件：顯示 Claude 剩餘用量。

檔名中的 5m 代表每 5 分鐘刷新一次。
資料來源是 Anthropic 的 OAuth 用量端點。Claude Desktop 和 claude CLI 可能登入
不同帳號，兩邊的憑證都會查，選單列取較吃緊的那個。結果會快取在本機，
查詢失敗時沿用舊值並標記過期。
"""

import base64
import datetime
import hashlib
import json
import os
import subprocess

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
# Claude Code 登入後把 OAuth 憑證明文存在這個 Keychain 項目裡
CODE_KEYCHAIN_SERVICE = "Claude Code-credentials"
# Claude Desktop 則是把憑證加密寫進 config.json，金鑰放在這個 Keychain 項目
DESKTOP_KEYCHAIN_SERVICE = "Claude Safe Storage"
DESKTOP_CONFIG = os.path.expanduser(
    "~/Library/Application Support/Claude/config.json"
)
SOURCE_LABELS = {"code": "Claude Code", "desktop": "Claude Desktop"}
# 顯示順序，也決定誰是主要來源：選單列的數字取第一個查得到的來源，
# 其餘只列在下拉選單裡。
SOURCE_ORDER = ("code", "desktop")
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


class NotConfigured(Exception):
    """這個來源沒裝或沒登入，安靜略過而不是報錯。"""


def keychain_secret(service):
    raw = subprocess.run(
        ["security", "find-generic-password", "-s", service, "-w"],
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
    )
    if raw.returncode != 0:
        raise NotConfigured(service)
    return raw.stdout.strip()


def code_token():
    """claude CLI 登入後把憑證以明文 JSON 存在 Keychain。"""
    try:
        return json.loads(keychain_secret(CODE_KEYCHAIN_SERVICE))["claudeAiOauth"][
            "accessToken"
        ]
    except (json.JSONDecodeError, KeyError):
        raise UsageError("Keychain 憑證格式無法解析")


def desktop_token():
    """Claude Desktop 用 Electron 的 safeStorage 把憑證加密後寫進 config.json。

    格式是 Chromium 的 OSCrypt：前 3 bytes 是版本標記 v10，其後是
    AES-128-CBC 密文，金鑰由 Keychain 裡的密碼經 PBKDF2 導出，IV 是 16 個空白。
    解密用 openssl 而不是 Python：標準函式庫沒有 AES，而 macOS 一定有 openssl。
    """
    if not os.path.exists(DESKTOP_CONFIG):
        raise NotConfigured(DESKTOP_CONFIG)
    try:
        with open(DESKTOP_CONFIG, encoding="utf-8") as f:
            blob = json.load(f)["oauth:tokenCache"]
    except (OSError, json.JSONDecodeError, KeyError):
        raise NotConfigured(DESKTOP_CONFIG)

    key = hashlib.pbkdf2_hmac(
        "sha1", keychain_secret(DESKTOP_KEYCHAIN_SERVICE).encode(), b"saltysalt", 1003, 16
    )
    proc = subprocess.run(
        ["openssl", "enc", "-d", "-aes-128-cbc", "-K", key.hex(), "-iv", "20" * 16],
        input=base64.b64decode(blob)[3:],
        capture_output=True,
        timeout=TIMEOUT,
    )
    if proc.returncode != 0:
        raise UsageError("Claude Desktop 憑證解不開")

    try:
        entries = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise UsageError("Claude Desktop 憑證格式無法解析")
    if not entries:
        raise NotConfigured(DESKTOP_CONFIG)

    # 同一個帳號會有多筆不同 scope 的 token，數字都一樣，挑最晚過期的用
    newest = max(entries.values(), key=lambda entry: entry.get("expiresAt") or 0)
    return newest["token"]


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
        raise UsageError("憑證已過期，請重新登入")
    if status == "429":
        # 用量端點自己也會限流，刷太密就會踩到，下次刷新自然會恢復
        raise UsageError("查詢太頻繁，稍後自動重試")
    if status != "200":
        raise UsageError(f"用量 API 回應 {status}")

    try:
        return json.loads(body)
    except json.JSONDecodeError:
        raise UsageError("用量 API 回傳的內容無法解析")


def save_cache(cache):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f)


def load_cache():
    """快取以來源為 key：{"code": {"fetched_at": …, "usage": …}, …}"""
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    return cache if isinstance(cache, dict) else {}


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


def collect():
    """查兩個來源，回傳 [(來源, 限額列表, 取得時間, 錯誤訊息)]。

    沒安裝或沒登入的來源直接略過；查詢失敗但有快取的來源沿用舊值並帶著錯誤訊息。
    """
    cache = load_cache()
    now = datetime.datetime.now()
    results = []

    token_getters = {"code": code_token, "desktop": desktop_token}
    for source in SOURCE_ORDER:
        token_of = token_getters[source]
        error = None
        try:
            payload = fetch(token_of())
            cache[source] = {"fetched_at": now.timestamp(), "usage": payload}
        except NotConfigured:
            cache.pop(source, None)
            continue
        except UsageError as exc:
            error = str(exc)
        except (OSError, subprocess.SubprocessError):
            error = "無法執行查詢用量的指令"

        entry = cache.get(source)
        if entry is None:
            # 沒有任何可顯示的數字，只留下錯誤訊息
            results.append((source, [], None, error))
            continue

        rows = limits_from(entry["usage"])
        fetched_at = datetime.datetime.fromtimestamp(entry["fetched_at"])
        results.append((source, rows, fetched_at, error))

    save_cache(cache)
    return results


def dedupe(results):
    """兩邊登入同一個帳號時數字會一模一樣，這時只顯示一區塊。"""
    if len(results) != 2:
        return results
    fingerprints = [
        [(limit["kind"], limit["percent"], limit.get("resets_at")) for limit in rows]
        for _, rows, _, _ in results
    ]
    if fingerprints[0] and fingerprints[0] == fingerprints[1]:
        return results[:1]
    return results


def print_rows(rows):
    labels = [label_for(limit) for limit in rows]
    width = max(display_width(label) for label in labels)
    today = datetime.datetime.now().astimezone().date()
    for limit, label in zip(rows, labels):
        line = f"{label}{pad_to(label, width)}　剩餘 {100 - limit['percent']:g}%"
        resets_at = parse_reset(limit.get("resets_at"))
        if resets_at:
            stamp = (
                f"{resets_at:%H:%M}"
                if resets_at.date() == today
                else f"{resets_at:%m-%d %H:%M}"
            )
            line += f"（{stamp} 重置）"
        print(line)


def main():
    results = dedupe(collect())
    usable = [r for r in results if r[1]]

    if not usable:
        reason = next((r[3] for r in results if r[3]), None)
        unavailable(reason or "找不到 Claude 憑證，請先登入 Claude Desktop 或 claude CLI")
        return

    now = datetime.datetime.now()
    # 選單列只反映主要來源（SOURCE_ORDER 裡第一個查得到的），
    # 其他帳號的數字仍然列在下拉選單裡。
    _, primary_rows, primary_at, primary_error = usable[0]
    strictest_used = max(limit["percent"] for limit in primary_rows)
    remaining = max(0, min(100, round(100 - strictest_used)))
    stale = bool(primary_error) or now - primary_at > STALE_AFTER

    # 過期時選單列標記問號，避免把舊數字當成現況
    print(menu_bar_line(f"{remaining}%{'?' if stale else ''}", color_for(remaining)))
    print("---")

    # 只有一個來源時就不必標帳號名稱了。用 results 而不是 usable 判斷，
    # 否則某個來源只剩錯誤訊息時，那行會看起來像是另一個帳號的錯誤。
    show_labels = len(results) > 1
    for source, rows, fetched_at, error in results:
        if show_labels:
            print(f"{SOURCE_LABELS[source]} | color=gray")
        if rows:
            print_rows(rows)
        if error:
            print(f"⚠️ {error} | color=orange")

    print("---")
    newest = max(fetched_at for _, _, fetched_at, _ in usable)
    minutes = int((now - newest).total_seconds() // 60)
    print(f"更新於 {newest:%m-%d %H:%M}（{minutes} 分鐘前）| color=gray")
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
