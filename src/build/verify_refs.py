#!/usr/bin/env python3
"""獨立驗證所有引用是否真實存在，且標題與識別碼對得上。

生醫走 PubMed（pmid），人文社科走 Crossref（doi）——PubMed 幾乎不收邏輯學、
論證理論與倫理學的期刊，在那些主題硬要 PMID 只會逼出捏造的引用。

不信任任何上游宣稱（含 agent 自稱已驗證），一律重打 PubMed E-utilities 或 Crossref。
捏造的引用比沒有引用更糟，這是最後一道關卡。

用法：
    python3 verify_refs.py           # 驗證並列出不符者
    python3 verify_refs.py --fix     # 額外用 API 回傳值覆寫 title/journal/year
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("COURSE") or ROOT / "course").resolve() / "data"
ESUMMARY = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
CROSSREF = "https://api.crossref.org/works/"
BATCH = 180

# Crossref 的 polite pool 要求 User-Agent 帶聯絡信箱，沒帶會被降速。
CONTACT = os.environ.get("CROSSREF_MAILTO", "curate-course@example.com")
UA = f"curate-course/1.0 (mailto:{CONTACT})"


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def fetch(pmids: list[str]) -> dict:
    data = urllib.parse.urlencode(
        {"db": "pubmed", "retmode": "json", "id": ",".join(pmids)}
    ).encode()
    req = urllib.request.Request(ESUMMARY, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as res:
        return json.loads(res.read()).get("result", {})


def fetch_doi(doi: str) -> dict | None:
    """Crossref 逐筆反查，回傳與 esummary 對齊的 {title, source, pubdate}。"""
    url = CROSSREF + urllib.parse.quote(doi, safe="")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as res:
            m = json.loads(res.read())["message"]
    except Exception:
        return None
    return {
        "title": (m.get("title") or [""])[0],
        "source": (m.get("container-title") or [""])[0],
        "pubdate": str((m.get("issued", {}).get("date-parts") or [[""]])[0][0] or ""),
    }


BLOBS: dict[Path, dict] = {}


def collect() -> list[tuple[str, str, str, dict]]:
    """回傳 (檔名, 類別／單元 id, 識別碼, citation dict)。citation 是可就地修改的參照。

    兩層都要掃：`drill-evidence-*.json` 的類別層級與 `oe-*.json` 的單元層級。
    只驗其中一層等於留了一半的門沒鎖。

    識別碼優先取 `pmid`（生醫），沒有就取 `doi`（人文社科走 Crossref）。
    """
    out = []
    sources = [
        ("drill-evidence-*.json", "categories", "id"),
        ("oe-*.json", "conditions", "unit"),
        ("evidence-*.json", "conditions", "unit"),
    ]
    for pattern, key, id_field in sources:
        for path in sorted(DATA.glob(pattern)):
            blob = json.loads(path.read_text())
            BLOBS[path] = blob
            for entry in blob.get(key, []):
                if not isinstance(entry, dict):
                    continue
                eid = entry.get(id_field, "?")
                for c in entry.get("citations", []):
                    pmid = str(c.get("pmid") or "").strip()
                    doi = str(c.get("doi") or "").strip()
                    url = str(c.get("url") or "").strip()
                    if pmid.isdigit():
                        out.append((path.name, eid, f"pmid:{pmid}", c))
                    elif doi.startswith("10."):
                        out.append((path.name, eid, f"doi:{doi}", c))
                    elif url.startswith("http"):
                        # 技術主題的引用是官方文件，沒有 PMID／DOI。
                        # 驗不了標題，但驗得了「這一頁真的存在」——捏造的網址會 404。
                        out.append((path.name, eid, f"url:{url}", c))
                    else:
                        out.append((path.name, eid, "", c))
    return out


def fetch_url(url: str) -> dict:
    """HTTP 取回文件頁。2xx 視為存在；其餘一律當成查無此頁。"""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ai-onduty-verify/1.0 (+https://github.com/htlin222/ai-onduty)",
            "Accept": "text/html,application/xhtml+xml,*/*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            code = res.getcode()
            body = res.read(200_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        return {"error": f"HTTP {err.code}"}
    except Exception as err:
        return {"error": str(err)}
    if not (200 <= code < 300):
        return {"error": f"HTTP {code}"}
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    # 回傳頁面標題只是給人看的線索，不拿來比對——文件站的 <title> 常含站名後綴
    return {"title": (m.group(1).strip() if m else ""), "ok": True}


def main() -> int:
    fix = "--fix" in sys.argv
    rows = collect()
    bad_pmid = [r for r in rows if not r[2]]
    rows = [r for r in rows if r[2]]
    url_rows = [r for r in rows if r[2].startswith("url:")]
    rows = [r for r in rows if not r[2].startswith("url:")]
    ids = sorted({r[2] for r in rows})
    pmids = [i.removeprefix("pmid:") for i in ids if i.startswith("pmid:")]
    dois = [i.removeprefix("doi:") for i in ids if i.startswith("doi:")]
    urls = sorted({r[2].removeprefix("url:") for r in url_rows})

    parts = [f"{len(pmids)} 個 PMID"] if pmids else []
    if dois:
        parts.append(f"{len(dois)} 個 DOI")
    if urls:
        parts.append(f"{len(urls)} 個文件網址")
    print(f"檢查 {len(rows) + len(url_rows)} 筆引用（{'、'.join(parts) or '0 個識別碼'}）…\n")

    dead_urls = []
    for url in urls:
        rec = fetch_url(url)
        if rec.get("error"):
            dead_urls.append((url, rec["error"]))
        time.sleep(0.2)
    if dead_urls:
        print(f"✗ 文件網址打不開 {len(dead_urls)} 個（極可能是捏造的）：")
        for url, err in dead_urls[:20]:
            print(f"   {err:<12} {url}")
        print()
    elif urls:
        print(f"✓ {len(urls)} 個官方文件網址全部可存取\n")

    meta: dict = {}
    for i in range(0, len(pmids), BATCH):
        meta.update({f"pmid:{k}": v for k, v in fetch(pmids[i : i + BATCH]).items()})
        time.sleep(0.4)
    for doi in dois:  # Crossref 沒有批次端點，逐筆打
        rec = fetch_doi(doi)
        if rec:
            meta[f"doi:{doi}"] = rec
        time.sleep(0.15)

    missing, mismatch = [], []
    for fname, cid, pmid, c in rows:
        rec = meta.get(pmid)
        if not rec or rec.get("error") or not rec.get("title"):
            missing.append((fname, cid, pmid, c.get("title", "")))
            continue
        actual, claimed = rec["title"].rstrip("."), c.get("title", "")
        a, b = norm(actual), norm(claimed)
        if not (a.startswith(b[:55]) or b.startswith(a[:55]) or b[:55] in a):
            mismatch.append((fname, cid, pmid, claimed, actual))
        if fix:
            c["title"] = actual
            c["journal"] = rec.get("source", c.get("journal"))
            year = (rec.get("pubdate") or "")[:4]
            if year.isdigit():
                c["year"] = int(year)

    if bad_pmid:
        print(f"✗ 缺少可驗證的識別碼（pmid 或 doi）{len(bad_pmid)} 筆：")
        for f, cid, _, c in bad_pmid[:10]:
            print(f"   {f} · {cid} · {c.get('title', '')[:60]}")

    if missing:
        print(f"\n✗ API 查無此筆 {len(missing)} 個（極可能是捏造的）：")
        for f, cid, p, t in missing[:20]:
            print(f"   {f} · {cid} · {p} · {t[:56]}")

    if mismatch:
        print(f"\n⚠ 標題與識別碼不符 {len(mismatch)} 筆：")
        for _f, cid, p, claimed, actual in mismatch[:15]:
            print(f"   {cid} · {p}")
            print(f"      宣稱: {claimed[:78]}")
            print(f"      實際: {actual[:78]}")

    total = len(rows) + len(url_rows)
    ok = total - len(missing) - len(mismatch) - len(dead_urls)
    if rows:
        print(f"\n識別碼引用通過 {len(rows) - len(missing) - len(mismatch)} / {len(rows)}")
    print(f"引用合計通過 {ok} / {total}（{ok / max(total, 1) * 100:.1f}%）")

    if fix:
        for path, blob in BLOBS.items():
            path.write_text(json.dumps(blob, ensure_ascii=False, indent=1))
        print(f"→ --fix：已用 API 回傳值覆寫 {len(BLOBS)} 個檔案的 title/journal/year")

    return 1 if (missing or bad_pmid or dead_urls) else 0


if __name__ == "__main__":
    sys.exit(main())
