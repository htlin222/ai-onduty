#!/usr/bin/env python3
"""抓每支影片的真實中繼資料，寫進 course/data/video-meta.json。

策展時抄下來的長度常有 ±30 秒誤差，觀看數更是隨手記的。建置會用這份檔案覆寫
長度、頻道與觀看數，課程總時長才會準；`make audit` 也靠它查長度區間與觀看數下限。

    uv run python tools/yt_meta.py            # 只補還沒抓過的
    uv run python tools/yt_meta.py --all      # 全部重抓

資料來源是影片 watch 頁內嵌的 ytInitialPlayerResponse.videoDetails，
順帶記下 playabilityStatus——影片被下架或轉私人時，這裡會第一個看到。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "course" / "data"
OUT = DATA / "video-meta.json"

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
WATCH = "https://www.youtube.com/watch?v={vid}"
ID_RE = re.compile(r"(?:watch\?v=|youtu\.be/)([A-Za-z0-9_-]{11})")


def collect_ids() -> list[str]:
    """從 course/data/*.json 撈出所有 YouTube ID（含主課、延伸、多語言版本）。"""
    ids: list[str] = []
    seen: set[str] = set()
    for path in sorted(DATA.glob("*.json")):
        if path.name == "video-meta.json":
            continue
        for vid in ID_RE.findall(path.read_text(encoding="utf-8")):
            if vid not in seen:
                seen.add(vid)
                ids.append(vid)
    return ids


def fetch(vid: str) -> tuple[str, dict]:
    req = urllib.request.Request(
        WATCH.format(vid=vid),
        headers={"User-Agent": UA, "Accept-Language": "en-US,en"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            html = res.read().decode("utf-8", "replace")
    except Exception as err:  # noqa: BLE001
        return vid, {"status": "FETCH_ERROR", "error": str(err)}

    match = re.search(r"ytInitialPlayerResponse\s*=\s*(\{.+?\})\s*;\s*(?:var|</script>)", html, re.S)
    if not match:
        return vid, {"status": "NO_PLAYER_RESPONSE"}

    try:
        blob = json.loads(match.group(1))
    except json.JSONDecodeError:
        return vid, {"status": "PARSE_ERROR"}

    details = blob.get("videoDetails") or {}
    status = (blob.get("playabilityStatus") or {}).get("status", "UNKNOWN")
    if not details:
        return vid, {"status": status}

    return vid, {
        "status": status,
        "seconds": int(details.get("lengthSeconds") or 0),
        "views": int(details.get("viewCount") or 0),
        "channel": details.get("author", ""),
        "title": details.get("title", ""),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="全部重抓，不沿用既有結果")
    ap.add_argument("--workers", type=int, default=6, help="並行數（預設 6，別調太高）")
    args = ap.parse_args()

    existing: dict = {}
    if OUT.exists() and not args.all:
        existing = json.loads(OUT.read_text(encoding="utf-8"))

    ids = collect_ids()
    todo = [v for v in ids if v not in existing or existing[v].get("status") != "OK"]
    print(f"課程共 {len(ids)} 支影片，這次要抓 {len(todo)} 支")
    if not todo:
        print("已是最新，沒事做")
        return 0

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for n, (vid, meta) in enumerate(pool.map(fetch, todo), 1):
            existing[vid] = meta
            if meta.get("status") != "OK":
                print(f"  ✗ {vid}  {meta.get('status')}  {meta.get('error', '')}")
            if n % 25 == 0:
                print(f"  … {n}/{len(todo)}")

    ordered = {vid: existing[vid] for vid in ids if vid in existing}
    OUT.write_text(json.dumps(ordered, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    ok = sum(1 for m in ordered.values() if m.get("status") == "OK")
    bad = [v for v, m in ordered.items() if m.get("status") != "OK"]
    print(f"→ {OUT.relative_to(ROOT)}  {ok}/{len(ordered)} 正常")
    if bad:
        print(f"⚠ {len(bad)} 支非 OK，需要人工處理：{'、'.join(bad)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
