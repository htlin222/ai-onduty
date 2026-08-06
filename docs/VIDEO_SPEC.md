# 影片策展規格（所有策展 agent 共用）

## 任務本質

為「AI 自動化工作流：困難部分」的每個單元，挑選 **YouTube 上現存最佳的教學影片**。你不是在生成內容，
你是在策展——每一條連結都必須是真實存在、而且你已經親自確認過的影片。

> **最容易犯、也最嚴重的錯：憑印象拼一個看起來合理的 video ID。**
> 11 個字元的 ID 沒有任何冗餘，猜出來的必定是別支影片或死連結。
> ID 的唯一合法來源是 `tools/yt_search.py` 的搜尋輸出。

## 唯一入口

```bash
# 搜尋：回傳 videoId | 長度 | 觀看數 | 發布時間 | 頻道 | 標題
uv run python tools/yt_search.py "your query" --limit 12

# 冷門主題放寬門檻
uv run python tools/yt_search.py "query" --min-sec 120 --min-views 300 --limit 15

# 驗證（交件前必跑，全部要 ✓）
uv run python tools/yt_search.py --check ID1 ID2 ID3
```

`--check` 走 YouTube oEmbed：200 代表存在且可公開嵌入，401 / 403 / 404 代表已刪除、
轉為私人或禁止嵌入。**實測中確實有多支搜尋得到、但 oEmbed 回 401 的影片**，
所以搜尋不能取代驗證。

以 `-` 開頭的 ID（例如 `--tjLvfg_r0`）可以直接傳，工具已處理前導連字號。

## 語言

繁體中文或英文皆可，同等品質下優先繁中。但這個主題領域的中文優質內容極少——
實際策展的結果是絕大多數章節全用英文。**品質優先於語言**，不要為了湊中文而降標。

## 頻道品質門檻（由高到低）

**官方**
- GitHub、Cloudflare Developers、Anthropic、Google Cloud Tech、Microsoft DevRadio

**具實務背景的創作者**
- TechWorld with Nana、Fireship、DevOps Toolkit（Viktor Farcic）、DevOps Directive、
  Mickey Gousset、freeCodeCamp、anthonywritescode、ArjanCodes、ByteByteGo、
  Dreams of Code、TomDoesTech、Matt Pocock

**研討會實錄**
- GOTO、NDC、InfoQ、fwd:cloudsec、GitHub Universe

**一律排除**
- 內容農場、標題殺人（「7 天精通」「這招年薪翻倍」）、純口播無實作、
  廠商推銷包裝成教學、簡體內容農場

## 長度與觀看數

| | 下限 | 上限 |
|---|---|---|
| 主課 | 4:00 | 45:00 |
| 延伸影片 | 1:00 | 35:00 |

觀看數原則 ≥ 1,000。冷門主題（OIDC、Cron Triggers、DO Alarms、Claude Code 排程）
可放寬到 300–500，但**必須在 `why` 寫明為什麼放寬**。

## 時效：這個領域最大的風險

CI/CD 與雲端平台的指令改得比影片下架還快。已知的飄移點：

| 已淘汰 | 現行 |
|---|---|
| `actions/checkout@v2`、`actions/cache@v2` | `@v4` 以上 |
| `::set-output` / `save-state` | 寫入 `$GITHUB_OUTPUT` |
| `wrangler publish`、wrangler 1/2 語法 | `wrangler deploy`、wrangler 4 |
| `claude-code-action@beta`、`mode` 輸入、`direct_prompt` | `@v1`、自動判斷模式、`prompt` |

**同等品質下優先近兩年的影片。** 若舊影片仍是該主題最佳教材，可以採用，
但要在 `why` 或該格的 `note` 明講「它用的是舊版 X，現在應該用 Y」——
這些標註會餵進單元的時效查核。

## 留空是合法答案

找不到合格影片時，`"url": null` 並加 `"note"`，寫清楚**查過哪些關鍵字、為什麼都不合格**。

```json
{ "name": "…", "kind": "demo", "target": "…", "dose": "…",
  "url": null,
  "note": "跑過 5 組關鍵字（含放寬到 --min-views 50），結果幾乎全是實體警報器的同名雜訊；
           唯一對題的那支只有 106 次觀看且走第三方包裝而非原生 API，故不採用。" }
```

留空而沒有 `note` 會被 `make audit` 判為錯誤。全課留空總數上限寫在
`course.config.json` 的 `audit.allowMissingUrls`。

**一個誠實的空格，比一支不對題的影片有價值。**

## 資料格式

```json
{
  "chapter": "CH8",
  "title": "章節標題",
  "units": [{
    "id": "ch8-u1",
    "name": "單元名稱",
    "type": "capability",
    "assessment": "讀者可以自己跑、自己看結果的檢核方法，至少 80 字",
    "tight": ["最常踩的坑"],
    "weak": ["學完你能做到"],
    "lesson": { "title": "", "channel": "", "url": "", "duration": "", "why": "" },
    "drills": [{
      "name": "在課程裡的定位名稱（中文，不是照抄標題）",
      "kind": "demo",
      "target": "涉及的技術名詞，用、分隔",
      "dose": "看完該動手做的一件事",
      "title": "", "channel": "", "url": "", "duration": ""
    }]
  }]
}
```

- `type` 對應 `ui.unitTypes`：`capability` / `foundation` / `guide` / `concept`
- `kind` 只能是 `demo`（跟著做）/ `deep`（挖原理）/ `pitfall`（踩坑與除錯），
  每單元盡量三種都有
- `target` 必須從 `course/taxonomy/stack.py` 的標準名詞挑，它會餵進技術棧分面篩選；
  `tight` 與 `weak` 也會被抽取
- `assessment` 要是**可以自己跑、自己看結果的檢核**，不是「你應該懂了」。
  具體動作 ＋ 可觀察的結果。

## 交付前

1. `uv run python -c "import json;json.load(open('course/data/chN.json'))"` 可解析
2. `--check` 全部 ID，**全數 ✓**
3. 配額對得上 `course.config.json` 的 `units` 與 `drills`
