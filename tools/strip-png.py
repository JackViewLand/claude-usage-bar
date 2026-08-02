#!/usr/bin/env python3
"""剝除 PNG 的輔助 chunk，產生 SwiftBar 能讀的 base64。

SwiftBar 的 image= 參數讀不到含 EXIF/XMP 的 PNG——選單列會只顯示文字、
圖不出現，而且不會報任何錯。sips 縮圖後 metadata 仍會殘留原始尺寸，
所以光縮圖是不夠的，必須把非必要的 chunk 全部拿掉。

用法：
    sips -Z 16 來源.png --out /tmp/mark.png
    ./tools/strip-png.py /tmp/mark.png

輸出可直接貼進 claude.5m.py 末端的 MARK 常數。
"""

import base64
import struct
import sys

# PNG 只有這幾個 chunk 是顯示所必需的
KEEP = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS"}
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def strip(data):
    if not data.startswith(SIGNATURE):
        raise ValueError("不是 PNG 檔")

    out, i = data[:8], 8
    while i < len(data):
        length = struct.unpack(">I", data[i:i + 4])[0]
        ctype = data[i + 4:i + 8]
        # 每個 chunk = 4 長度 + 4 型別 + 資料 + 4 CRC
        chunk = data[i:i + 12 + length]
        if ctype in KEEP:
            out += chunk
        i += 12 + length
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit(f"用法：{sys.argv[0]} <png 檔>")

    with open(sys.argv[1], "rb") as f:
        data = f.read()

    clean = strip(data)
    encoded = base64.b64encode(clean).decode()

    print(f"# {len(data)}B -> {len(clean)}B，base64 {len(encoded)} 字元",
          file=sys.stderr)
    # 折成 100 字元一行，方便貼成 Python 的字串串接
    for start in range(0, len(encoded), 100):
        print(f'    "{encoded[start:start + 100]}"')


if __name__ == "__main__":
    main()
