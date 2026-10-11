"""Idempotently configure the AK Threads Firehose topic tap.

The management key is read from FIREHOSE_MGMT_KEY and is never written to disk.
Existing non-AK taps and rules are left untouched.
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from typing import Any


API_BASE = "https://api.firehose.com"
TAP_NAME = "AK Threads Topic Radar"
RULES = {
    "ak-ai-agent-concept-v1": (
        '(("AI agent" OR "AI agents" OR "agentic AI" OR "autonomous agent" '
        'OR "autonomous agents" OR "agent framework" OR "agent workflow" '
        'OR "multi-agent system" OR "tool calling" OR "function calling" '
        'OR "model context protocol" OR "MCP server" OR "computer use agent" '
        'OR "coding agent" OR "browser agent" OR "AI代理" OR "人工智慧代理" '
        'OR "代理式AI" OR "自主代理" OR "多代理系統" OR "工具調用" '
        'OR "模型上下文協議" OR "智能體") '
        'AND (workflow OR framework OR orchestration OR tool OR tools OR task OR tasks '
        'OR planning OR reasoning OR memory OR benchmark OR protocol OR deployment '
        'OR safety OR automation OR browser OR code OR coding OR "human in the loop" '
        'OR 工作流 OR 框架 OR 編排 OR 工具 OR 任務 OR 規劃 OR 推理 OR 記憶 '
        'OR 評測 OR 協議 OR 部署 OR 安全 OR 自動化)) '
        'AND recent:7d'
    ),
    "ak-seo-concept-v1": (
        '(("search engine optimization" OR SEO OR "technical SEO" OR "local SEO" '
        'OR "enterprise SEO" OR "international SEO" OR "SEO audit" '
        'OR "SEO strategy" OR "programmatic SEO" OR "搜尋引擎優化" '
        'OR "搜尋引擎最佳化" OR "技術SEO") '
        'AND (ranking OR rankings OR algorithm OR crawl OR crawling OR index OR indexing '
        'OR SERP OR keyword OR keywords OR backlink OR backlinks OR canonical OR schema '
        'OR Googlebot OR "robots.txt" OR "structured data" OR "internal linking" '
        'OR "link building" OR "organic traffic" OR "search intent" OR "crawl budget" '
        'OR "content pruning" OR "topical authority" OR 排名 OR 演算法 OR 爬取 '
        'OR 索引 OR 關鍵字 OR 反向連結 OR 結構化資料 OR 內部連結 OR 自然流量 '
        'OR 搜尋意圖 OR 主題權威)) '
        'AND recent:7d'
    ),
}


def request_json(
    path: str,
    token: str | None = None,
    method: str = "GET",
    body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    payload = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(API_BASE + path, data=payload, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read()
            return response.status, json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(raw)
        except json.JSONDecodeError:
            detail = {"error": raw[:300]}
        raise RuntimeError(f"Firehose HTTP {exc.code}: {detail}") from None


def validate_rules() -> None:
    for tag, query in RULES.items():
        _, result = request_json(
            "/v1/validate/public",
            method="POST",
            body={"query": query, "quality": True, "nsfw": False},
        )
        if not result.get("valid"):
            raise RuntimeError(f"Rule {tag} is invalid: {result.get('diagnostics')}")


def configure(management_key: str, dry_run: bool = False) -> dict[str, Any]:
    validate_rules()
    if dry_run:
        return {"validated": list(RULES), "changed": False, "dry_run": True}

    _, taps_payload = request_json("/v1/taps", management_key)
    taps = taps_payload.get("data") if isinstance(taps_payload, dict) else []
    tap = next((item for item in taps or [] if item.get("name") == TAP_NAME), None)
    created_tap = False
    if tap is None:
        request_json(
            "/v1/taps",
            management_key,
            method="POST",
            body={"name": TAP_NAME},
        )
        created_tap = True
        _, taps_payload = request_json("/v1/taps", management_key)
        taps = taps_payload.get("data") if isinstance(taps_payload, dict) else []
        tap = next((item for item in taps or [] if item.get("name") == TAP_NAME), None)
        if tap is None:
            raise RuntimeError("Firehose created the tap but it was not returned by the tap list")
    if tap.get("status") == "paused":
        _, tap = request_json(
            f"/v1/taps/{tap['id']}",
            management_key,
            method="PUT",
            body={"status": "active"},
        )

    tap_token = str(tap.get("token") or "")
    if not tap_token.startswith("fh_"):
        raise RuntimeError("Firehose did not return a usable tap token")
    _, rules_payload = request_json("/v1/rules", tap_token)
    existing = {
        str(rule.get("tag") or ""): rule
        for rule in (rules_payload.get("data") or [])
        if isinstance(rule, dict)
    }
    created: list[str] = []
    updated: list[str] = []
    unchanged: list[str] = []
    for tag, query in RULES.items():
        rule = existing.get(tag)
        body = {"value": query, "tag": tag, "quality": True, "nsfw": False}
        if rule is None:
            request_json("/v1/rules", tap_token, method="POST", body=body)
            created.append(tag)
        elif rule.get("value") != query or not rule.get("quality", True) or rule.get("nsfw", False):
            request_json(f"/v1/rules/{rule['id']}", tap_token, method="PUT", body=body)
            updated.append(tag)
        else:
            unchanged.append(tag)
    return {
        "tap": {"id": tap.get("id"), "name": tap.get("name"), "status": tap.get("status")},
        "created_tap": created_tap,
        "created_rules": created,
        "updated_rules": updated,
        "unchanged_rules": unchanged,
        "stream_opened": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Configure Firehose for AK Threads topic radar")
    parser.add_argument("--dry-run", action="store_true", help="Validate rules without changing Firehose")
    args = parser.parse_args()
    management_key = os.environ.get("FIREHOSE_MGMT_KEY", "").strip()
    if not args.dry_run and not management_key.startswith("fhm_"):
        raise SystemExit("FIREHOSE_MGMT_KEY is missing or is not a management key")
    print(json.dumps(configure(management_key, args.dry_run), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
