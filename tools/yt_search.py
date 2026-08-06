#!/usr/bin/env python3
"""YouTube 搜尋 + oEmbed 驗證，給策展用。

存在的理由：策展最大的失敗模式是「憑印象拼一個看起來合理的 video ID」。
這支工具讓 ID 只能來自真實搜尋結果，而且順手把長度、觀看數、頻道一起帶回來，
不必事後再猜。

    # 搜尋（預設濾掉短於 4 分、長於 45 分、觀看數低於 1000 的）
    uv run python tools/yt_search.py "cloudflare workers cron trigger tutorial"

    # 放寬條件、要 JSON
    uv run python tools/yt_search.py "claude code headless" --min-sec 60 --min-views 300 --json

    # 驗證手上的 ID 還活著（等同 make verify 的單支版本）
    uv run python tools/yt_search.py --check dQw4w9WgXcQ R8_veQiYBjI
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
# sp=EgIQAQ%3D%3D 只回傳影片（濾掉頻道、播放清單、Shorts 專區）
SEARCH = "https://www.youtube.com/results?search_query={q}&sp=EgIQAQ%3D%3D&hl=en&gl=US"
OEMBED = "https://www.youtube.com/oembed?url={url}&format=json"
WATCH = "https://www.youtube.com/watch?v={vid}"


def _get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return res.read().decode("utf-8", "replace")


def _walk(node):
    """深度優先走訪 ytInitialData，吐出所有帶 videoId 的節點。"""
    if isinstance(node, dict):
        if "videoId" in node and "title" in node:
            yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def _text(field) -> str:
    if not isinstance(field, dict):
        return ""
    if "simpleText" in field:
        return field["simpleText"]
    return "".join(run.get("text", "") for run in field.get("runs", []))


def _seconds(length: str) -> int | None:
    """'32:31' -> 1951；'3:42:36' -> 13356。"""
    if not length:
        return None
    parts = length.strip().split(":")
    if not all(p.isdigit() for p in parts):
        return None
    total = 0
    for part in parts:
        total = total * 60 + int(part)
    return total


def _views(text: str) -> int | None:
    """'2,223,543 views' -> 2223543。無觀看數（首播／直播）回 None。"""
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits else None


def search(query: str, limit: int) -> list[dict]:
    html = _get(SEARCH.format(q=urllib.parse.quote(query)))
    match = re.search(r"var ytInitialData = (\{.*?\});</script>", html, re.S)
    if not match:
        print("!! 抓不到 ytInitialData，YouTube 可能改版或擋了這次請求", file=sys.stderr)
        return []

    out: list[dict] = []
    seen: set[str] = set()
    for node in _walk(json.loads(match.group(1))):
        vid = node.get("videoId")
        title = _text(node.get("title"))
        if not vid or vid in seen or not title:
            continue
        seen.add(vid)
        length = _text(node.get("lengthText"))
        channel = ""
        for key in ("ownerText", "longBylineText", "shortBylineText"):
            channel = _text(node.get(key))
            if channel:
                break
        out.append(
            {
                "videoId": vid,
                "title": title,
                "channel": channel,
                "duration": length,
                "seconds": _seconds(length),
                "views": _views(_text(node.get("viewCountText"))),
                "published": _text(node.get("publishedTimeText")),
                "url": WATCH.format(vid=vid),
            }
        )
        if len(out) >= limit * 4:  # 多抓一些，篩選後才會夠
            break
    return out


def check(vid: str) -> dict:
    """oEmbed：200 = 存在且可公開嵌入；401/403/404 = 已刪除、私人或禁止嵌入。"""
    url = OEMBED.format(url=urllib.parse.quote(WATCH.format(vid=vid), safe=""))
    try:
        data = json.loads(_get(url, timeout=20))
        return {
            "videoId": vid,
            "ok": True,
            "title": data.get("title", ""),
            "channel": data.get("author_name", ""),
        }
    except urllib.error.HTTPError as err:
        return {"videoId": vid, "ok": False, "error": f"HTTP {err.code}"}
    except Exception as err:  # noqa: BLE001 - 網路層什麼都可能丟
        return {"videoId": vid, "ok": False, "error": str(err)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", nargs="?", help="搜尋字串")
    # YouTube 的 ID 可能以 - 開頭（例如 --tjLvfg_r0），argparse 會誤判成旗標。
    # 這裡自己剝掉 --check 後面的值，繞開 argparse 對前導連字號的處理。
    argv = sys.argv[1:]
    forced_check: list[str] = []
    if "--check" in argv:
        idx = argv.index("--check")
        rest = argv[idx + 1 :]
        take = []
        for token in rest:
            if token in ("--json", "--limit", "--min-sec", "--max-sec", "--min-views"):
                break
            take.append(token)
        forced_check = take
        argv = argv[:idx] + rest[len(take) :]
    ap.add_argument("--check", nargs="*", metavar="VIDEO_ID", help="改成驗證這些 ID 是否存活")
    ap.add_argument("--limit", type=int, default=12, help="最多輸出幾筆（預設 12）")
    ap.add_argument("--min-sec", type=int, default=240, help="最短秒數（預設 240 = 4:00）")
    ap.add_argument("--max-sec", type=int, default=2700, help="最長秒數（預設 2700 = 45:00）")
    ap.add_argument("--min-views", type=int, default=1000, help="最低觀看數（預設 1000）")
    ap.add_argument("--json", action="store_true", help="輸出 JSON 而非表格")
    args = ap.parse_args(argv)
    if forced_check:
        args.check = forced_check

    if args.check:
        results = [check(v) for v in args.check]
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            for r in results:
                mark = "✓" if r["ok"] else "✗"
                detail = f"{r.get('channel', '')} · {r.get('title', '')}" if r["ok"] else r.get("error", "")
                print(f"{mark} {r['videoId']}  {detail}")
        return 0 if all(r["ok"] for r in results) else 1

    if not args.query:
        ap.error("要嘛給 query，要嘛給 --check")

    rows = search(args.query, args.limit)
    kept = [
        r
        for r in rows
        if r["seconds"] is not None
        and args.min_sec <= r["seconds"] <= args.max_sec
        and (r["views"] is None or r["views"] >= args.min_views)
    ][: args.limit]

    if args.json:
        print(json.dumps(kept, ensure_ascii=False, indent=2))
        return 0

    if not kept:
        print(f"（{len(rows)} 筆結果全被長度／觀看數濾掉，放寬 --min-sec / --min-views 再試）")
        return 0
    for r in kept:
        views = f"{r['views']:,}" if r["views"] is not None else "—"
        print(f"{r['videoId']} | {r['duration']:>8} | {views:>12} | {r['published']:<14} | {r['channel'][:24]:<24} | {r['title'][:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
