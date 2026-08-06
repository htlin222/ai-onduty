# AI 自動化工作流：困難部分

把提示詞串成一條流程是簡單的部分。讓它在你不在的時候仍然準時、仍然有權限、
壞了還會回頭來找你——那是困難的部分，也是這門課的全部內容。

一門講**排程與 CI/CD** 的策展影片課：從第一個 workflow 綠燈，做到 Cloudflare Cron Triggers、
有狀態的排程，再到把 Claude Code 放進 CI 自己跑。

13 個章節、49 個單元、201 支影片。全部免費，沒有帳號、沒有後端。

**線上課程**：<https://ai-onduty.pages.dev>

---

## 這門課跟其他自動化教學的差別

**一、每支影片都標了「在 2026 年還能不能照做」。**

技術教學最大的問題不是講錯，是**過期**。`actions/checkout@v2`、`::set-output`、
`wrangler publish`、`claude-code-action@beta`——這些寫法在教學影片裡活得好好的，
在你的終端機裡已經是壞的。

所以這門課把時效當成一等公民。29 個單元對照 2026 年的官方文件查核過，標成四級之一——
**結果是 17 個已經飄移**，這個比例本身就是這門課存在的理由：

| | |
|---|---|
| **現行有效** | 對得上現行官方文件，照做會過 |
| **已飄移** | 還能跑，但官方已有新寫法（附差異說明） |
| **已淘汰** | **照做會壞**，附正確版本 |
| **無官方依據** | 社群做法，官方文件沒有背書 |

引用直接掛官方文件連結，而且 `make verify` 會**逐一打開每一個網址**——捏造的文件連結會回 404 而不是矇混過關。
目前 201 支影片連結與 57 個官方文件網址，全數可存取。

**二、每個單元都有你自己跑得動的驗收標準。**

不是「你應該懂了」，是一個具體動作加一個可觀察的結果。例如：

> 在你的測試 repo 建立 `.github/workflows/hello.yml`，push 後到 Actions 分頁應該看到
> 一次綠燈的執行，展開 log 能看到你 echo 的字串。看不到就先檢查檔案路徑與副檔名。

**三、找不到好影片的格子，誠實留空。**

課程有 2 個格子沒有影片——Durable Object Alarms 與「cron 呼叫 CLI agent 的環境地雷」，
YouTube 上就是沒有夠格的教學。這兩格寫明查過哪些關鍵字、為什麼都不合格，並給官方文件當替代路徑。
**一個誠實的空格，比一支不對題的影片有價值。**

---

## 課程結構

| | 章節 | 單元 |
|---|---|---|
| **地基** | CH0 課程使用說明 · CH1 無人值守的心智模型 · CH2 Git 與 GitHub 的最小必要 | 9 |
| **GitHub Actions** | CH3 入門 · CH4 CI · CH5 CD 與審核閘門 · CH6 排程的真相 | 16 |
| **Cloudflare Workers** | CH7 入門 · CH8 Cron Triggers · CH9 有狀態的排程 | 12 |
| **Claude Code 與生產化** | CH10 放進 CI · CH11 排程能力 · CH12 安全、成本與觀測 | 12 |

CH2 是零基礎補丁，只教自動化真的會用到的 Git，不是完整的 Git 課。
CH12 不是選修——這門課的終點是可觀測性，不是設定檔。

---

## 這門課的立場

首頁有一頁「立場」，把四個最根本的問題丟回官方文件查證，結果照實寫，包含對課程自己不利的部分：

- **GitHub Actions 的 `schedule` 是盡力而為，不是準時鬧鐘。** 官方文件自己寫：高負載時會延遲，
  負載夠高時佇列工作「可能被丟棄」，而且公開 repo 60 天沒活動排程就自動停用。
- **Cloudflare Cron Triggers 比較準，但官方沒承諾恰好執行一次。** 文件把設定、語法、時區都寫清楚了，
  唯獨對執行保證隻字未提。查不到就是查不到，本課不替它補一個聽起來安心的說法。
  順帶一提：**免費方案每次 cron 觸發只有 10 毫秒 CPU 時間**，那不是筆誤。
- **把 agent 放進 CI，難的不是排程，是權限邊界與提示注入。**
- **無人值守真正的成本，不在建置，在它壞掉時沒人知道。** 這條標成「無官方依據」——
  它是本課的主張，不是任何一份文件的結論，讀者可以不同意。

---

## 這個 repo 自己吃自己的狗糧

課程收錄 200 多支第三方影片，它們會被下架、轉私人、關閉嵌入，而且**發生時不會有人通知你**。
所以 `.github/workflows/` 放了課程自己教的那套東西：

| workflow | 做什麼 |
|---|---|
| `audit.yml` | push 與 PR 時跑離線稽核：schema、配額、影片長度、時效查核深度 |
| `verify-links.yml` | 每週一 03:17 UTC 重打每支影片的 oEmbed，死掉就開 issue 來吵你 |
| `deploy.yml` | push 到 main 就建置、稽核、部署到 Cloudflare Pages，稽核沒過就不上線 |

`verify-links.yml` 的排程刻意寫成 `17 3 * * 1` 而不是整點，就是 CH6 教的避開尖峰佇列；
它也留了 `workflow_dispatch` 當逃生門，因為 60 天休眠這件事會發生在這個 repo 自己身上。

---

## 本機跑起來

需要 [uv](https://docs.astral.sh/uv/)。建置腳本只用 Python 標準庫，沒有執行期相依。

```bash
git clone https://github.com/htlin222/ai-onduty.git
cd ai-onduty

make build     # course/ → dist/，含配額驗證與 SEO 產出
make serve     # http://localhost:8899
```

### 指令

```
make build     合併資料 → dist/，配額不符會直接失敗
make audit     離線稽核設定檔、配額、影片長度與查核深度（不打網路，可放 CI）
make test      前端純邏輯的單元測試
make verify    重打每支影片的 oEmbed，並逐一存取每個官方文件引用網址
make serve     本機預覽
make icons     重新下載 Lucide 圖示並打包成內嵌 sprite
make og        重新產生社群預覽圖
make check     lint + test + build + audit，提交前跑這個
make deploy    部署到 Cloudflare Pages
```

### 策展工具

```bash
# 搜尋 YouTube：回傳 videoId | 長度 | 觀看數 | 發布時間 | 頻道 | 標題
uv run python tools/yt_search.py "cloudflare workers cron trigger" --limit 12

# 驗證 ID 是否還活著（走 oEmbed，401/404 = 已刪除或轉私人）
uv run python tools/yt_search.py --check R8_veQiYBjI

# 補齊所有影片的真實長度、觀看數、頻道
uv run python tools/yt_meta.py
```

策展規格見 [docs/VIDEO_SPEC.md](docs/VIDEO_SPEC.md)。最重要的一條：
**video ID 只能來自實際搜尋結果**。11 個字元沒有任何冗餘，猜出來的必定是別支影片或死連結。

---

## 換成你自己的主題

`course/` 以外都是框架，本身不認識「排程」也不認識「CI/CD」。

```
course/
├── course.config.json   站台設定、章節、配額、品質門檻、所有 UI 文案
├── data/                策展資料與時效查核
└── taxonomy/stack.py    技術名詞正規化與分組（分面篩選用）
```

框架來自 [htlin222/curate-course](https://github.com/htlin222/curate-course)，
本 repo 在它之上做了幾處修正：

- 證據資料檔改吃 `evidence-*.json`，不再寫死 OpenEvidence 的 `oe-*.json`
- 引用新增第三種識別碼：**純網址**。原本只驗 PMID 與 DOI，技術主題的官方文件引用會被
  整批略過——等於課程最核心的「有官方依據」這件事根本沒被驗證。現在 `make verify`
  會逐一存取，捏造的網址回 404
- 首頁立場不再限定 `concept-1..3` 三條
- 建置輸出移除「肌群索引」「未分類動作」等主題耦合字樣，分類統計只在真的裝了
  `categories` 模組時才印
- 稽核的「主題耦合」區段加進顯示白名單。**原本那一段的錯誤會讓建置失敗，卻永遠不印出來**
- `index.html` 模板清掉寫死的舊課程 JSON-LD

---

## 授權

程式碼採 MIT，見 [LICENSE](LICENSE)。

**影片著作權屬原 YouTube 頻道**，本專案只存連結與公開中繼資料，不重製也不代管。
Lucide 圖示為 ISC。

時效查核反映的是查核當下（2026-08-06）對照官方文件的結果，不等於此刻仍然成立。
動手前請以各平台官方文件為準；牽涉金鑰、部署權限與計費額度的操作，請先在測試用的 repo 與帳號上跑過。
