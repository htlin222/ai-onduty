#!/usr/bin/env python3
"""技術名詞正規化與分組。

各章的策展 agent 各自命名，同一個東西會有一堆寫法：
「GitHub Actions／GHA／Actions」、「Cloudflare Workers／CF Worker／Worker」、
「Cron Trigger／排程觸發器／定時觸發」。不先統一就不能拿來當篩選維度。

英文別名一律小寫比對，中文別名照原樣比對。
"""

from __future__ import annotations

import re

# 標準名 -> 別名。比對時「別名出現在字串中」即視為命中。
SYNONYMS: dict[str, list[str]] = {
    # ── GitHub ──────────────────────────────────────────────
    "GitHub Actions": ["github actions", "gh actions", "gha", "actions 工作流", "action 工作流"],
    "Workflow YAML": ["workflow yaml", "workflow 檔", "yaml 語法", "工作流檔", ".github/workflows"],
    "Job 與 Step": ["job", "step", "steps", "作業與步驟", "jobs"],
    "Runner": ["runner", "ubuntu-latest", "self-hosted", "執行器", "跑者"],
    "Marketplace Action": [
        "marketplace",
        "actions/checkout",
        "actions/setup",
        "第三方 action",
        "現成 action",
    ],
    "Matrix 策略": ["matrix", "矩陣", "strategy.matrix", "多版本測試"],
    "Actions 快取": ["actions/cache", "快取相依", "cache 相依", "dependency cache"],
    "Artifacts": ["artifact", "upload-artifact", "download-artifact", "產物上傳"],
    "Workflow 觸發事件": [
        "workflow_dispatch",
        "repository_dispatch",
        "pull_request 觸發",
        "push 觸發",
        "on:",
        "觸發事件",
    ],
    "schedule 排程": ["schedule:", "on schedule", "actions 排程", "定時工作流", "排程工作流"],
    "GitHub Secrets": ["secrets", "repository secret", "encrypted secret", "金鑰管理", "密鑰"],
    "GitHub Environments": ["environment", "environments", "部署環境", "審核閘門", "required reviewer"],
    "OIDC 短期憑證": ["oidc", "id-token", "openid connect", "短期憑證", "免長期金鑰"],
    "GITHUB_TOKEN 權限": ["github_token", "permissions:", "權限最小化", "token 權限"],
    "Status Badge": ["badge", "狀態徽章", "build 徽章"],
    "Git 基礎": ["git", "commit", "branch", "分支", "merge", "版本控制"],
    "Pull Request": ["pull request", "pr 流程", "code review", "審查流程"],
    "GitHub CLI": ["gh cli", "gh command", "gh 指令"],
    # ── Cloudflare ──────────────────────────────────────────
    "Cloudflare Workers": ["cloudflare workers", "cf worker", "workers 平台", "邊緣函式", "edge function"],
    "wrangler": ["wrangler", "wrangler.jsonc", "wrangler.toml", "wrangler deploy"],
    "fetch handler": ["fetch handler", "fetch 處理器", "request handler"],
    "scheduled handler": ["scheduled handler", "scheduled 事件", "scheduled(", "排程處理器"],
    "Cron Triggers": ["cron trigger", "cron triggers", "排程觸發器", "定時觸發", "triggers.crons"],
    "Cron 運算式": ["cron 運算式", "cron expression", "cron 語法", "五欄位", "crontab"],
    "waitUntil": ["waituntil", "ctx.waituntil", "背景任務", "executioncontext"],
    "Workers KV": ["workers kv", "kv namespace", "kv 綁定", " kv "],
    "D1": ["d1 database", "d1 資料庫", " d1 ", "cloudflare d1"],
    "Durable Objects": ["durable object", "durable objects", " do ", "持久物件"],
    "DO Alarms": ["alarm", "alarms", "setalarm", "鬧鐘 api"],
    "Queues": ["cloudflare queues", "queue 消費", "訊息佇列", " queues "],
    "Bindings": ["binding", "bindings", "env.", "綁定"],
    "Cloudflare Pages": ["cloudflare pages", "cf pages", "pages deploy", "靜態部署"],
    "Workers 免費額度": ["免費額度", "free tier", "cpu 時間", "每日請求數", "配額限制"],
    "Workers 觀測": ["wrangler tail", "workers logs", "observability", "即時日誌", "tail 日誌"],
    # ── Claude Code / Agent ─────────────────────────────────
    "Claude Code": ["claude code", "claude cli"],
    "Headless 模式": ["headless", "claude -p", "非互動模式", "print 模式", "-p 旗標"],
    "Claude Code 排程": ["/schedule", "routine", "routines", "雲端排程", "排程代理"],
    "CLAUDE.md": ["claude.md", "專案指示", "memory 檔"],
    "Hooks": ["hook", "hooks", "stop hook", "pretooluse", "posttooluse"],
    "Subagent": ["subagent", "sub-agent", "子代理", "agent 分工"],
    "MCP": ["mcp", "model context protocol", "mcp server"],
    "Anthropic API 金鑰": ["anthropic_api_key", "api 金鑰", "api key"],
    "Token 成本": ["token 成本", "token 花費", "用量", "成本控制", "計費"],
    "Prompt Injection": ["prompt injection", "提示注入", "注入攻擊"],
    # ── 通用工程 ────────────────────────────────────────────
    "冪等性": ["冪等", "idempotent", "idempotency", "重複執行"],
    "重試與退避": ["retry", "重試", "backoff", "指數退避"],
    "告警": ["告警", "alert", "alerting", "通知", "webhook 通知"],
    "結構化日誌": ["結構化日誌", "structured log", "json log", "日誌"],
    "Rate Limit": ["rate limit", "限流", "速率限制", "429"],
    "時區與 UTC": ["utc", "時區", "timezone", "夏令時間"],
}

# 標準名 -> 分組。決定側欄篩選的排列順序。
GROUPS: list[str] = ["GitHub", "Cloudflare", "Claude Code", "工程實務"]

_GROUP_MEMBERS: dict[str, list[str]] = {
    "GitHub": [
        "GitHub Actions",
        "Workflow YAML",
        "Job 與 Step",
        "Runner",
        "Marketplace Action",
        "Matrix 策略",
        "Actions 快取",
        "Artifacts",
        "Workflow 觸發事件",
        "schedule 排程",
        "GitHub Secrets",
        "GitHub Environments",
        "OIDC 短期憑證",
        "GITHUB_TOKEN 權限",
        "Status Badge",
        "Git 基礎",
        "Pull Request",
        "GitHub CLI",
    ],
    "Cloudflare": [
        "Cloudflare Workers",
        "wrangler",
        "fetch handler",
        "scheduled handler",
        "Cron Triggers",
        "Cron 運算式",
        "waitUntil",
        "Workers KV",
        "D1",
        "Durable Objects",
        "DO Alarms",
        "Queues",
        "Bindings",
        "Cloudflare Pages",
        "Workers 免費額度",
        "Workers 觀測",
    ],
    "Claude Code": [
        "Claude Code",
        "Headless 模式",
        "Claude Code 排程",
        "CLAUDE.md",
        "Hooks",
        "Subagent",
        "MCP",
        "Anthropic API 金鑰",
        "Token 成本",
        "Prompt Injection",
    ],
    "工程實務": [
        "冪等性",
        "重試與退避",
        "告警",
        "結構化日誌",
        "Rate Limit",
        "時區與 UTC",
    ],
}

GROUP_OF: dict[str, str] = {
    name: group for group, names in _GROUP_MEMBERS.items() for name in names
}

# 長別名優先，避免「actions」先命中而吃掉「github actions」
_LOOKUP: list[tuple[str, str]] = sorted(
    [(alias, canon) for canon, aliases in SYNONYMS.items() for alias in [canon, *aliases]],
    key=lambda pair: -len(pair[0]),
)

# 這些是泛稱或情境描述，不是可篩選的技術實體
NOT_A_TERM = re.compile(
    r"^(自動化|部署|排程|測試|安全|除錯|入門|基礎|概念|流程|實作|範例|其他|雲端|伺服器)$"
)


def split_targets(text: str | None) -> list[str]:
    """把 'GitHub Actions、Workflow YAML' 這種字串拆成片段。"""
    if not text:
        return []
    parts = re.split(r"[、,，/／;；]|\s+與\s+|\s+及\s+|\s+和\s+", text)
    return [p.strip(" 　()（）「」") for p in parts if p.strip(" 　()（）「」")]


def canonical(term: str) -> str | None:
    """把一個片段映射到標準技術名；不是技術實體則回 None。"""
    term = term.strip()
    if not term or NOT_A_TERM.match(term):
        return None
    # 前後補空白，讓 " d1 " 這種需要邊界的別名比對得到
    padded = f" {term.lower()} "
    for alias, canon in _LOOKUP:
        if not alias:
            continue
        needle = alias.lower()
        if needle in padded:
            return canon
    return None


def extract(*texts: str | None) -> list[str]:
    """從任意數量的描述字串中抽出去重後的標準技術名（保持出現順序）。"""
    out: list[str] = []
    for text in texts:
        for part in split_targets(text):
            c = canonical(part)
            if c and c not in out:
                out.append(c)
    return out
