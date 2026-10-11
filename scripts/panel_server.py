"""Serve the AK Threads Booster local SaaS panel.

The server is dependency-free, binds to localhost by default, and exposes only
allowlisted agent workflows. User text is sent to the CLI over stdin; it is
never interpolated into a shell command.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import functools
import hashlib
import http.server
import json
import os
import queue
import re
import signal
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
import webbrowser
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

try:
    from scripts.setup_firehose import RULES as FIREHOSE_RULES
    from scripts.setup_firehose import TAP_NAME as FIREHOSE_TAP_NAME
    from scripts.setup_firehose import request_json as firehose_request_json
except ModuleNotFoundError:  # direct script execution
    from setup_firehose import RULES as FIREHOSE_RULES
    from setup_firehose import TAP_NAME as FIREHOSE_TAP_NAME
    from setup_firehose import request_json as firehose_request_json


MAX_REQUEST_BYTES = 64 * 1024
MAX_TASKS_RETURNED = 50
THREADS_API_BASE = "https://graph.threads.net/v1.0"
INSPIRATION_CACHE_TTL = 10 * 60
INSPIRATION_MAX_BYTES = 2 * 1024 * 1024
TRENDS_NAMESPACE = {"ht": "https://trends.google.com/trending/rss"}
ATOM_NAMESPACE = {"atom": "http://www.w3.org/2005/Atom"}
TOPIC_ALIAS_GROUPS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("ai", "人工智慧", "生成式"),
        ("ai", "gpt", "llm", "openai", "claude", "gemini", "agent", "人工智慧", "生成式"),
    ),
    (
        ("geo", "ai搜尋", "ai search"),
        ("geo", "ai search", "ai搜尋", "生成式引擎優化", "answer engine"),
    ),
    (
        ("seo", "搜尋引擎", "google更新", "google 更新"),
        ("seo", "google search", "search engine", "serp", "ranking", "搜尋引擎", "搜尋演算法"),
    ),
    (
        ("黑帽", "灰帽", "black hat", "gray hat"),
        ("黑帽", "灰帽", "black hat", "grey hat", "gray hat", "pbn", "backlink", "反向連結"),
    ),
    (
        ("threads", "社群", "個人品牌"),
        ("threads", "meta", "instagram", "social media", "社群經營", "個人品牌"),
    ),
)
STRICT_TOPIC_KINDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("blackhat", ("黑帽", "灰帽", "black hat", "grey hat", "gray hat", "pbn")),
    ("social", ("threads", "社群", "個人品牌", "instagram")),
    ("geo", ("geo", "ai搜尋", "ai search", "生成式引擎")),
    ("seo_update", ("seo", "搜尋引擎", "google更新", "google 更新", "搜尋演算法")),
    ("ai_tools", ("ai", "人工智慧", "生成式", "gpt", "llm", "模型")),
)

ACTION_CATALOG: dict[str, dict[str, Any]] = {
    "translate": {
        "label": "繁中翻譯",
        "description": "把目前外語題材批次翻成繁體中文，保留原文供查證。",
        "placeholder": "",
        "requires_input": True,
        "writes_data": False,
        "route": "/translate",
        "hidden": True,
    },
    "topics": {
        "label": "找下一個題目",
        "description": "從歷史貼文與留言找出下一個值得發的方向。",
        "placeholder": "可選：想避開或優先的主題",
        "requires_input": False,
        "writes_data": False,
        "route": "/topics",
    },
    "draft": {
        "label": "起草新貼文",
        "description": "依你的 Brand Voice 與資料，把題目寫成可編輯初稿。",
        "placeholder": "輸入主題、觀點或想講的故事",
        "requires_input": True,
        "writes_data": False,
        "route": "/draft",
    },
    "analyze": {
        "label": "發文前檢查",
        "description": "保留原稿，找出紅線、卡點與最高價值的修改。",
        "placeholder": "貼上準備發布的完整貼文",
        "requires_input": True,
        "writes_data": False,
        "route": "/analyze",
    },
    "predict": {
        "label": "預估 24 小時表現",
        "description": "用歷史相似貼文建立合理區間，不做爆文保證。",
        "placeholder": "貼上準備發布的完整貼文",
        "requires_input": True,
        "writes_data": False,
        "route": "/predict",
    },
    "audience": {
        "label": "虛擬群眾預檢",
        "description": "用真實留言反應分布檢查 Stop／Keep／Trust／Pass-on，不生成假留言。",
        "placeholder": "貼上準備發布的完整貼文",
        "requires_input": True,
        "writes_data": False,
        "route": "/analyze",
    },
    "review": {
        "label": "回顧貼文（預覽）",
        "description": "比較預估與實際結果，先產生復盤建議，不直接修改 tracker。",
        "placeholder": "輸入貼文 ID、實際觀看／互動數與補充觀察",
        "requires_input": True,
        "writes_data": False,
        "route": "/review",
    },
}

AUDIENCE_TYPES = {"teach_me", "agreement", "skepticism", "case_addition", "other", "silent_save"}
AUDIENCE_DESCRIPTIONS = {
    "teach_me": "偏好能立即照做的步驟、工具與設定。",
    "agreement": "對真實經驗與被說中的感受反應較明顯。",
    "skepticism": "會檢查證據、限制、可行性與反例。",
    "case_addition": "喜歡補充自己的案例，容易把貼文變成討論串。",
    "other": "歷史留言未呈現穩定的單一反應形狀。",
    "silent_save": "較少公開回覆，但可能透過分享或轉發保存內容。",
}

PROVIDER_SPECS: dict[str, dict[str, Any]] = {
    "codex": {
        "label": "Codex",
        "candidates": ("codex", "codex.cmd", "codex.exe"),
        "recommended": True,
        "ready_status": "ready_strict",
        "safety": "嚴格唯讀 sandbox",
        "description": "推薦。支援 stdin、唯讀 sandbox 與非互動任務。",
    },
    "claude": {
        "label": "Claude Code",
        "candidates": ("claude", "claude.exe"),
        "recommended": True,
        "ready_status": "ready_tool_limited",
        "safety": "唯讀工具白名單",
        "description": "推薦。透過 Read／Glob／Grep 白名單限制為唯讀。",
    },
    "opencode": {
        "label": "OpenCode",
        "candidates": ("opencode", "opencode.cmd", "opencode.exe"),
        "recommended": False,
        "ready_status": "installed_unsafe",
        "safety": "尚無已驗證唯讀 sandbox",
        "description": "已偵測，但不開放無人值守執行，避免 Agent 寫入工作區。",
    },
    "cursor": {
        "label": "Cursor",
        "candidates": ("cursor-agent", "cursor", "cursor.cmd"),
        "recommended": False,
        "ready_status": "installed_no_agent_cli",
        "safety": "Agent CLI 尚未驗證",
        "description": "可偵測編輯器；只有 cursor-agent 存在時才可能啟用。",
    },
    "hermes": {
        "label": "Hermes",
        "candidates": ("hermes", "hermes-cli", "hermes-agent"),
        "recommended": False,
        "ready_status": "not_installed",
        "safety": "尚未安裝或驗證",
        "description": "保留 adapter 插槽；偵測到安全的非互動 CLI 後才啟用。",
    },
    "grok": {
        "label": "Grok CLI",
        "candidates": ("grok", "grok-cli", "xai"),
        "recommended": False,
        "ready_status": "not_installed",
        "safety": "尚未安裝或驗證",
        "description": "OpenCode 內的 Grok 模型不等於獨立 Grok CLI。",
    },
}


def agent_model_catalog(provider_id: str) -> tuple[list[dict[str, Any]], str]:
    """Return local model choices without making a paid model call."""
    if provider_id == "codex":
        codex_root = Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex"))
        payload = load_json_file(codex_root / "models_cache.json", {})
        raw_models = payload.get("models") if isinstance(payload, dict) else []
        models: list[dict[str, Any]] = []
        for item in raw_models if isinstance(raw_models, list) else []:
            if not isinstance(item, dict) or item.get("visibility") != "list" or not item.get("slug"):
                continue
            slug = str(item["slug"])
            description = str(item.get("description") or "")
            searchable = f"{slug} {description}".lower()
            if any(marker in searchable for marker in ("affordable", "cost-efficient", "ultra-fast", "luna", "mini", "spark")):
                tier = "economy"
            elif any(marker in searchable for marker in ("latest frontier", "frontier model", "sol")):
                tier = "premium"
            else:
                tier = "balanced"
            models.append({
                "id": slug,
                "label": str(item.get("display_name") or slug),
                "description": description,
                "tier": tier,
            })
        preferred = next((model["id"] for model in models if model["id"] == "gpt-5.6-luna"), "")
        preferred = preferred or next((model["id"] for model in models if model["tier"] == "economy"), "")
        preferred = preferred or (models[0]["id"] if models else "")
        if not models:
            models = [{
                "id": "auto",
                "label": "沿用 Codex CLI 預設",
                "description": "本機模型快取尚未建立；由 Codex CLI 決定模型。",
                "tier": "balanced",
            }]
            preferred = "auto"
        return models, preferred
    if provider_id == "claude":
        models = [
            {"id": "haiku", "label": "Claude Haiku", "description": "快速、省成本，適合日常整理與簡單分析。", "tier": "economy"},
            {"id": "sonnet", "label": "Claude Sonnet", "description": "品質與成本平衡，適合重要內容任務。", "tier": "balanced"},
            {"id": "opus", "label": "Claude Opus", "description": "最高品質選項，Token 成本也最高。", "tier": "premium"},
        ]
        return models, "haiku"
    return [], ""


def detect_agent_providers() -> dict[str, dict[str, Any]]:
    providers: dict[str, dict[str, Any]] = {}
    for provider_id, spec in PROVIDER_SPECS.items():
        executable = ""
        matched = ""
        for candidate in spec["candidates"]:
            found = shutil.which(candidate)
            if found:
                executable = found
                matched = candidate
                break
        status = spec["ready_status"] if executable else "not_installed"
        if provider_id == "cursor" and matched == "cursor-agent":
            status = "installed_unverified"
        models, default_model = agent_model_catalog(provider_id)
        providers[provider_id] = {
            "id": provider_id,
            "label": spec["label"],
            "available": status in {"ready_strict", "ready_tool_limited"},
            "installed": bool(executable),
            "status": status,
            "recommended": bool(spec["recommended"]),
            "safety": spec["safety"],
            "description": spec["description"],
            "models": models,
            "default_model": default_model,
            "executable": executable,
        }
    return providers


def atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def load_json_file(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback


def terminate_process_tree(process: subprocess.Popen[Any], timeout: float = 3.0) -> bool:
    """Terminate one task's exact process tree and verify the parent exited."""
    if process.poll() is not None:
        return True
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                check=False,
            )
        else:  # pragma: no cover - Windows is the primary panel runtime
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
    except (OSError, ProcessLookupError, subprocess.TimeoutExpired):
        try:
            process.kill()
        except OSError:
            pass
    try:
        process.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        try:
            if os.name == "nt":
                process.kill()
            else:  # pragma: no cover - Windows is the primary panel runtime
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            process.wait(timeout=1.0)
        except (OSError, ProcessLookupError, subprocess.TimeoutExpired):
            pass
    return process.poll() is not None


def panel_config_path(data_root: Path) -> Path:
    return data_root / ".ak-panel" / "config.json"


def provider_health_path(data_root: Path) -> Path:
    return data_root / ".ak-panel" / "provider_health.json"


def load_panel_config(data_root: Path) -> dict[str, Any]:
    default = {
        "schema_version": 1,
        "onboarding_completed": False,
        "provider": "auto",
        "data_mode": "auto",
        "token_mode": "low",
        "account_handle": "",
    }
    loaded = load_json_file(panel_config_path(data_root), {})
    return {**default, **loaded} if isinstance(loaded, dict) else default


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def find_root(explicit_root: str | None) -> Path:
    if explicit_root:
        root = Path(explicit_root).expanduser().resolve()
    else:
        cwd = Path.cwd().resolve()
        root = cwd if (cwd / "panel" / "index.html").exists() else Path(__file__).resolve().parents[1]
    if not (root / "panel" / "index.html").exists():
        raise SystemExit(f"Could not find panel/index.html under {root}")
    return root


def find_port(host: str, requested: int) -> int:
    for port in range(requested, requested + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind((host, port))
            except OSError:
                continue
            return port
    raise SystemExit(f"No available port found from {requested} to {requested + 49}")


def newest_file(root: Path, names: tuple[str, ...]) -> Path | None:
    if not root.exists():
        return None
    wanted = set(names)
    matches = [
        path
        for path in root.rglob("*")
        if path.is_file() and path.name in wanted and ".legacy-" not in path.name
    ]
    return max(matches, key=lambda item: item.stat().st_mtime) if matches else None


def pick_data_root(root: Path, explicit_data_root: str | None) -> Path:
    candidates: list[Path] = []
    if explicit_data_root:
        candidates.append(Path(explicit_data_root).expanduser())
    if os.environ.get("AK_THREADS_DATA_ROOT"):
        candidates.append(Path(os.environ["AK_THREADS_DATA_ROOT"]).expanduser())
    candidates.extend([Path.cwd(), root, root.parent / "threads data"])
    for candidate in candidates:
        resolved = candidate.resolve()
        if newest_file(resolved, ("threads_daily_tracker.json",)):
            return resolved
    return candidates[0].resolve() if candidates else root


def resolve_data_files(data_root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    tracker = newest_file(data_root, ("threads_daily_tracker.json",))
    if tracker:
        files["tracker"] = tracker
    text_keys = {
        "next_move_queue.md": ("next_move_queue.md",),
        "account_state.md": ("account_state.md",),
        "brand_voice.md": ("brand_voice.md",),
        "style_guide.md": ("style_guide.md", "寫作風格指南.md"),
        "posts_by_date.md": ("posts_by_date.md", "歷史貼文-按時間排序.md"),
        "posts_by_topic.md": ("posts_by_topic.md", "歷史貼文-按主題分類.md"),
        "comments.md": ("comments.md", "留言記錄.md"),
    }
    for key, names in text_keys.items():
        found = newest_file(data_root, names)
        if found:
            files[key] = found
    return files


def audience_lenses_path(data_root: Path) -> Path:
    return data_root / ".ak-panel" / "audience_lenses.json"


def build_audience_lenses(tracker_path: Path, data_root: Path) -> dict[str, Any]:
    """Build editable audience lenses from real response evidence.

    These are display/editing overlays on objective comment buckets, not
    simulated people and never invented comments.
    """
    try:
        from build_reader_personas import build_report
    except ModuleNotFoundError:  # pragma: no cover - module execution fallback
        from scripts.build_reader_personas import build_report

    report = build_report(tracker_path)
    meta = report.get("_meta") or {}
    existing = load_json_file(audience_lenses_path(data_root), {})
    existing_by_type = {
        str(item.get("response_type")): item
        for item in (existing.get("lenses") or [])
        if isinstance(item, dict)
    }
    lenses: list[dict[str, Any]] = []
    for row in report.get("overall_distribution") or []:
        response_type = str(row.get("comment_type") or "other")
        previous = existing_by_type.get(response_type, {})
        source_share = float(row.get("share_pct") or 0)
        generated = {
            "id": f"lens-{response_type}",
            "response_type": response_type,
            "name": str(row.get("label") or response_type),
            "description": AUDIENCE_DESCRIPTIONS.get(response_type, AUDIENCE_DESCRIPTIONS["other"]),
            "priority": max(10, min(100, round(source_share))),
            "enabled": True,
            "source_count": int(row.get("count") or 0),
            "source_share_pct": source_share,
            "confidence": str(row.get("confidence") or "Directional"),
            "user_edited": False,
        }
        if previous.get("user_edited"):
            for key in ("name", "description", "priority", "enabled", "user_edited"):
                generated[key] = previous.get(key, generated[key])
        lenses.append(generated)

    silent = report.get("silent_save_signal") or {}
    if silent.get("present"):
        previous = existing_by_type.get("silent_save", {})
        generated = {
            "id": "lens-silent-save",
            "response_type": "silent_save",
            "name": str(silent.get("label") or "沉默分享者"),
            "description": AUDIENCE_DESCRIPTIONS["silent_save"],
            "priority": 50,
            "enabled": True,
            "source_count": int(silent.get("post_count") or 0),
            "source_share_pct": None,
            "confidence": str(silent.get("confidence") or "Directional"),
            "user_edited": False,
        }
        if previous.get("user_edited"):
            for key in ("name", "description", "priority", "enabled", "user_edited"):
                generated[key] = previous.get(key, generated[key])
        lenses.append(generated)

    payload = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "source_tracker_hash": meta.get("source_tracker_hash") or hashlib.sha256(tracker_path.read_bytes()).hexdigest(),
        "posts_count": int(meta.get("posts_count") or 0),
        "comments_count": int(meta.get("comments_count") or 0),
        "confidence_level": str(meta.get("confidence_level") or "Directional"),
        "boundary": "以真實留言反應分類生成；不是虛構人物，也不預測一定會留言。",
        "lenses": lenses,
    }
    atomic_write_json(audience_lenses_path(data_root), payload)
    return payload


def load_or_build_audience_lenses(
    tracker_path: Path | None,
    data_root: Path,
    force: bool = False,
) -> dict[str, Any]:
    path = audience_lenses_path(data_root)
    existing = load_json_file(path, {})
    if not tracker_path or not tracker_path.exists():
        return existing if existing else {
            "schema_version": 1,
            "generated_at": utc_now(),
            "comments_count": 0,
            "confidence_level": "Directional",
            "boundary": "尚未連接 tracker，無法建立資料型群眾。",
            "lenses": [],
        }
    current_hash = hashlib.sha256(tracker_path.read_bytes()).hexdigest()
    if force or existing.get("source_tracker_hash") != current_hash:
        return build_audience_lenses(tracker_path, data_root)
    return existing


def validate_audience_lenses(payload: Any, current: dict[str, Any]) -> dict[str, Any]:
    raw_lenses = payload.get("lenses") if isinstance(payload, dict) else None
    if not isinstance(raw_lenses, list) or len(raw_lenses) > 8:
        raise ValueError("群眾視角必須是最多 8 個項目的陣列")
    known = {
        str(item.get("response_type")): item
        for item in (current.get("lenses") or [])
        if isinstance(item, dict)
    }
    validated = []
    for raw in raw_lenses:
        if not isinstance(raw, dict):
            raise ValueError("群眾視角格式錯誤")
        response_type = str(raw.get("response_type") or "")
        if response_type not in AUDIENCE_TYPES or response_type not in known:
            raise ValueError("不支援的群眾反應類型")
        base = known[response_type]
        name = str(raw.get("name") or "").strip()
        description = str(raw.get("description") or "").strip()
        if not name or len(name) > 40 or len(description) > 240:
            raise ValueError("名稱需為 1–40 字，描述不可超過 240 字")
        try:
            priority = int(raw.get("priority", base.get("priority", 50)))
        except (TypeError, ValueError):
            raise ValueError("優先度必須是 0–100 的整數") from None
        if not 0 <= priority <= 100:
            raise ValueError("優先度必須是 0–100 的整數")
        validated.append({
            **base,
            "name": name,
            "description": description,
            "priority": priority,
            "enabled": bool(raw.get("enabled", True)),
            "user_edited": True,
        })
    return {**current, "updated_at": utc_now(), "lenses": validated}


def public_task(task: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in task.items()
        if key not in {"prompt", "process", "provider_diagnostics"}
    }


def reduce_legacy_codex_log(log: str) -> tuple[str, int | None]:
    """Extract the repeated final answer emitted by pre-JSON Codex tasks."""
    marker = "\ntokens used\n"
    marker_index = log.rfind(marker)
    if marker_index < 0:
        return log, None
    remainder = log[marker_index + len(marker):].lstrip()
    token_line, separator, result = remainder.partition("\n")
    normalized_tokens = token_line.replace(",", "").strip()
    if not separator or not normalized_tokens.isdigit() or not result.strip():
        return log, None
    return result.strip(), int(normalized_tokens)


def fetch_public_feed(url: str, timeout: int = 15) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AK-Threads-OS/1.0 (+local inspiration radar)",
            "Accept": "application/json, application/rss+xml, application/xml, text/xml",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        content_length = int(response.headers.get("Content-Length") or 0)
        if content_length > INSPIRATION_MAX_BYTES:
            raise ValueError("即時資料來源回傳內容過大")
        payload = response.read(INSPIRATION_MAX_BYTES + 1)
    if len(payload) > INSPIRATION_MAX_BYTES:
        raise ValueError("即時資料來源回傳內容過大")
    return payload


def parse_google_trends(payload: bytes, limit: int = 8) -> list[dict[str, Any]]:
    root = ET.fromstring(payload)
    items: list[dict[str, Any]] = []
    for index, node in enumerate(root.findall("./channel/item")[:limit]):
        title = (node.findtext("title") or "").strip()
        if not title:
            continue
        traffic = (node.findtext("ht:approx_traffic", namespaces=TRENDS_NAMESPACE) or "Rising").strip()
        news = node.find("ht:news_item", TRENDS_NAMESPACE)
        news_title = ""
        news_url = ""
        news_source = ""
        if news is not None:
            news_title = (news.findtext("ht:news_item_title", namespaces=TRENDS_NAMESPACE) or "").strip()
            news_url = (news.findtext("ht:news_item_url", namespaces=TRENDS_NAMESPACE) or "").strip()
            news_source = (news.findtext("ht:news_item_source", namespaces=TRENDS_NAMESPACE) or "").strip()
        items.append({
            "id": f"trends-{index}-{hashlib.sha1(title.encode('utf-8')).hexdigest()[:8]}",
            "source": "Google Trends",
            "source_kind": "search",
            "title": title,
            "description": news_title or "台灣搜尋量正在上升；先確認是否能連回你的專業與讀者問題。",
            "signal": traffic,
            "published_at": (node.findtext("pubDate") or "").strip(),
            "url": news_url or "https://trends.google.com/trending?geo=TW",
            "context": news_source or "台灣即時搜尋",
        })
    return items


def parse_google_news(payload: bytes, limit: int = 8) -> list[dict[str, Any]]:
    return parse_news_rss(payload, "Google News", limit)


def parse_news_rss(payload: bytes, source_label: str, limit: int = 8) -> list[dict[str, Any]]:
    root = ET.fromstring(payload)
    items: list[dict[str, Any]] = []
    for index, node in enumerate(root.findall("./channel/item")[:limit]):
        title = (node.findtext("title") or "").strip()
        if not title:
            continue
        source = node.find("source")
        source_name = (source.text or "").strip() if source is not None else source_label
        items.append({
            "id": f"{source_label.casefold().replace(' ', '-')}-{index}-{hashlib.sha1(title.encode('utf-8')).hexdigest()[:8]}",
            "source": source_label,
            "source_kind": "news",
            "title": title,
            "description": "同一主題若同時出現在搜尋與多家新聞來源，才值得提高即時選題優先度。",
            "signal": "最新",
            "published_at": (node.findtext("pubDate") or "").strip(),
            "url": (node.findtext("link") or "https://news.google.com/").strip(),
            "context": source_name,
        })
    return items


def parse_reddit(payload: bytes, limit: int = 24) -> list[dict[str, Any]]:
    root = ET.fromstring(payload)
    items: list[dict[str, Any]] = []
    for entry in root.findall("atom:entry", ATOM_NAMESPACE)[:limit]:
        title = (entry.findtext("atom:title", namespaces=ATOM_NAMESPACE) or "").strip()
        link_node = entry.find("atom:link", ATOM_NAMESPACE)
        url = (link_node.get("href") or "").strip() if link_node is not None else ""
        if not title or not url:
            continue
        author = entry.findtext("atom:author/atom:name", namespaces=ATOM_NAMESPACE) or "Reddit 公開討論"
        published_at = (
            entry.findtext("atom:published", namespaces=ATOM_NAMESPACE)
            or entry.findtext("atom:updated", namespaces=ATOM_NAMESPACE)
            or ""
        )
        items.append({
            "id": f"reddit-{hashlib.sha1(url.encode('utf-8')).hexdigest()[:12]}",
            "source": "Reddit",
            "source_kind": "social",
            "title": title,
            "description": "大型公開社群的近期討論；用來找真實問題、反方意見與正在擴散的敘事。",
            "signal": "近 30 天討論",
            "published_at": published_at,
            "url": url,
            "context": author.strip(),
        })
    return items


def parse_hacker_news_search(payload: bytes, limit: int = 24) -> list[dict[str, Any]]:
    data = json.loads(payload.decode("utf-8"))
    hits = data.get("hits") if isinstance(data, dict) else []
    items: list[dict[str, Any]] = []
    for hit in hits[:limit] if isinstance(hits, list) else []:
        if not isinstance(hit, dict):
            continue
        title = str(hit.get("title") or hit.get("story_title") or "").strip()
        object_id = str(hit.get("objectID") or "").strip()
        if not title or not object_id:
            continue
        points = int(hit.get("points") or 0)
        comments = int(hit.get("num_comments") or 0)
        items.append({
            "id": f"hn-{object_id}",
            "source": "Hacker News",
            "source_kind": "community",
            "title": title,
            "description": "國際科技社群正在討論；適合找工具實測、反方觀點或台灣使用情境。",
            "signal": f"{points} 分 · {comments} 回覆",
            "engagement_total": points + comments * 2,
            "published_at": str(hit.get("created_at") or ""),
            "url": str(hit.get("url") or f"https://news.ycombinator.com/item?id={object_id}"),
            "context": "Hacker News 題材搜尋",
        })
    return items


def parse_hacker_news(
    ids_payload: bytes,
    fetcher=None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    fetcher = fetcher or fetch_public_feed
    story_ids = json.loads(ids_payload.decode("utf-8"))
    if not isinstance(story_ids, list):
        return []

    def load_story(story_id: Any) -> dict[str, Any] | None:
        try:
            payload = fetcher(f"https://hacker-news.firebaseio.com/v0/item/{int(story_id)}.json")
            story = json.loads(payload.decode("utf-8"))
        except (OSError, TimeoutError, TypeError, ValueError, json.JSONDecodeError):
            return None
        return story if isinstance(story, dict) else None

    selected_ids = story_ids[:limit]
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, len(selected_ids)))) as executor:
        stories = list(executor.map(load_story, selected_ids))
    items: list[dict[str, Any]] = []
    for story in stories:
        if not story or story.get("type") != "story" or not story.get("title"):
            continue
        score = int(story.get("score") or 0)
        comments = int(story.get("descendants") or 0)
        items.append({
            "id": f"hn-{story.get('id')}",
            "source": "Hacker News",
            "source_kind": "community",
            "title": str(story["title"]).strip(),
            "description": "國際科技社群正在討論；適合找工具實測、反方觀點或台灣使用情境。",
            "signal": f"{score} 分 · {comments} 回覆",
            "published_at": int(story.get("time") or 0),
            "url": str(story.get("url") or f"https://news.ycombinator.com/item?id={story.get('id')}"),
            "context": "全球科技討論",
        })
    return items


class _TextOnlyHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        clean = " ".join(data.split())
        if clean:
            self.parts.append(clean)


def html_to_text(value: str) -> str:
    parser = _TextOnlyHTMLParser()
    parser.feed(value)
    return " ".join(parser.parts).strip()


def parse_bluesky(payload: bytes, limit: int = 16) -> list[dict[str, Any]]:
    data = json.loads(payload.decode("utf-8"))
    posts = data.get("posts") if isinstance(data, dict) else []
    items: list[dict[str, Any]] = []
    for post in posts[:limit] if isinstance(posts, list) else []:
        record = post.get("record") if isinstance(post, dict) else {}
        author = post.get("author") if isinstance(post, dict) else {}
        text = " ".join(str(record.get("text") or "").split())
        uri = str(post.get("uri") or "")
        if not text or not uri:
            continue
        handle = str(author.get("handle") or "").strip()
        rkey = uri.rsplit("/", 1)[-1]
        likes = int(post.get("likeCount") or 0)
        reposts = int(post.get("repostCount") or 0)
        replies = int(post.get("replyCount") or 0)
        items.append({
            "id": f"bsky-{hashlib.sha1(uri.encode('utf-8')).hexdigest()[:12]}",
            "source": "Bluesky",
            "source_kind": "social",
            "title": text[:220],
            "description": "社群使用者正在公開討論；優先找出可補充的實測、機制或反方觀點。",
            "signal": f"{likes} 讚 · {reposts} 轉發 · {replies} 回覆",
            "engagement_total": likes + reposts * 2 + replies * 2,
            "published_at": str(post.get("indexedAt") or record.get("createdAt") or ""),
            "url": f"https://bsky.app/profile/{urllib.parse.quote(handle)}/post/{urllib.parse.quote(rkey)}",
            "context": f"@{handle}" if handle else "Bluesky 公開貼文",
        })
    return items


def parse_mastodon(payload: bytes, limit: int = 24) -> list[dict[str, Any]]:
    statuses = json.loads(payload.decode("utf-8"))
    if not isinstance(statuses, list):
        return []
    items: list[dict[str, Any]] = []
    for status in statuses[:limit]:
        if not isinstance(status, dict):
            continue
        text = html_to_text(str(status.get("content") or ""))
        url = str(status.get("url") or "").strip()
        if not text or not url:
            continue
        account = status.get("account") if isinstance(status.get("account"), dict) else {}
        reblogs = int(status.get("reblogs_count") or 0)
        favourites = int(status.get("favourites_count") or 0)
        replies = int(status.get("replies_count") or 0)
        items.append({
            "id": f"mastodon-{hashlib.sha1(url.encode('utf-8')).hexdigest()[:12]}",
            "source": "Mastodon",
            "source_kind": "social",
            "title": text[:220],
            "description": "已進入 Mastodon 公開趨勢；互動熱度較高，但仍需符合你的帳號題材。",
            "signal": f"{favourites} 喜歡 · {reblogs} 轉發 · {replies} 回覆",
            "engagement_total": favourites + reblogs * 2 + replies * 2,
            "published_at": str(status.get("created_at") or ""),
            "url": url,
            "context": f"@{account.get('acct')}" if account.get("acct") else "Mastodon 趨勢貼文",
        })
    return items


def topic_kind(topic: str) -> str:
    normalized = topic.casefold()
    for kind, triggers in STRICT_TOPIC_KINDS:
        if any(trigger.casefold() in normalized for trigger in triggers):
            return kind
    return "custom"


def contains_topic_term(haystack: str, term: str) -> bool:
    clean = term.casefold().strip()
    if not clean:
        return False
    if clean.isascii() and len(clean) <= 3:
        return bool(re.search(rf"(?<![a-z0-9]){re.escape(clean)}(?![a-z0-9])", haystack))
    return clean in haystack


def topic_relevance(item: dict[str, Any], topic_profiles: list[dict[str, str]]) -> dict[str, Any]:
    # Relevance is decided from source content, not our own templated
    # description/context labels. Including labels such as "題材搜尋" made an
    # unrelated article containing only "algorithm" look like an SEO update.
    haystack = str(item.get("title") or "").casefold()
    matched: list[dict[str, Any]] = []

    def any_term(terms: tuple[str, ...]) -> bool:
        return any(contains_topic_term(haystack, term) for term in terms)

    for profile in topic_profiles:
        topic = profile["topic"]
        kind = profile["kind"]
        score = 0
        reason = ""
        if contains_topic_term(haystack, topic):
            score, reason = 100, "完整命中題材"
        elif kind == "geo":
            ai_hit = any_term(("ai", "gpt", "llm", "openai", "claude", "gemini", "生成式"))
            search_hit = any_term(("geo", "ai search", "ai搜尋", "google search", "搜尋引擎", "answer engine", "ai overview"))
            if ai_hit and search_hit:
                score, reason = 92, "同時命中 AI 與搜尋／GEO"
        elif kind == "seo_update":
            search_hit = any_term(("seo", "google search", "search engine", "serp", "搜尋引擎", "搜尋"))
            change_hit = any_term(("algorithm", "演算法", "update", "更新", "ranking", "排名", "core update", "search console"))
            if search_hit and change_hit:
                score, reason = 90, "同時命中搜尋與演算法／更新"
        elif kind == "blackhat":
            direct_hit = any_term(("黑帽", "灰帽", "black hat", "grey hat", "gray hat", "pbn", "link farm", "寄生 seo"))
            link_hit = any_term(("backlink", "反向連結", "link building")) and any_term(("seo", "ranking", "排名"))
            if direct_hit or link_hit:
                score, reason = (94, "命中黑灰帽專屬詞") if direct_hit else (82, "命中 SEO 連結策略")
        elif kind == "ai_tools":
            model_hit = any_term(("gpt", "llm", "claude", "gemini", "deepseek", "copilot", "ai agent", "ai工具", "ai 工具"))
            ai_hit = any_term(("ai", "人工智慧", "生成式", "openai"))
            tool_hit = any_term(("tool", "工具", "model", "模型", "agent", "代理", "workflow", "工作流"))
            if model_hit or (ai_hit and tool_hit):
                score, reason = (92, "命中具名 AI 模型／工具") if model_hit else (80, "同時命中 AI 與工具／模型")
        elif kind == "social":
            threads_hit = any_term(("threads", "threads algorithm", "threads演算法"))
            named_platform_hit = any_term(("instagram", "meta", "tiktok", "facebook"))
            generic_social_hit = any_term(("social media", "社群媒體"))
            threads_operation_hit = any_term(("algorithm", "演算法", "growth", "經營", "reach", "觸及", "engagement", "互動", "creator", "創作者"))
            named_platform_operation_hit = any_term(("algorithm", "演算法", "growth", "經營", "engagement", "互動", "creator", "創作者", "marketing", "行銷", "content strategy", "內容策略"))
            creator_operation_hit = any_term(("growth", "經營", "reach", "觸及", "engagement", "互動", "creator", "創作者", "marketing", "行銷", "content", "內容"))
            threads_context = any_term(("threads app", "meta threads", "threads platform", "threads 帳號", "threads 貼文", "threads app"))
            if (
                (threads_hit and (threads_operation_hit or threads_context))
                or (named_platform_hit and named_platform_operation_hit)
                or (generic_social_hit and creator_operation_hit)
            ):
                score, reason = (96, "命中 Threads 平台與經營語境") if threads_hit else (84, "同時命中社群平台與經營訊號")
        else:
            tokens = [
                token for token in re.split(r"\W+", topic.casefold())
                if len(token) >= 2
            ]
            hits = sum(contains_topic_term(haystack, token) for token in tokens)
            if tokens and hits >= min(2, len(tokens)) and hits / len(tokens) >= 0.6:
                score, reason = 76, "命中自訂題材關鍵概念"
        if score:
            matched.append({"topic": topic, "score": score, "reason": reason})

    matched.sort(key=lambda entry: entry["score"], reverse=True)
    best = matched[0] if matched else {}
    return {
        "score": int(best.get("score") or 0),
        "matched_topics": [entry["topic"] for entry in matched[:3]],
        "reason": str(best.get("reason") or ""),
    }


def rank_topic_candidates(
    candidates: list[dict[str, Any]],
    topic_profiles: list[dict[str, str]],
    limit: int = 8,
) -> list[dict[str, Any]]:
    ranked: list[dict[str, Any]] = []
    seen: list[set[str]] = []
    for item in candidates:
        relevance = topic_relevance(item, topic_profiles)
        if relevance["score"] < 75:
            continue
        title_tokens = {
            token for token in re.findall(r"[\w\u4e00-\u9fff]+", str(item.get("title") or "").casefold())
            if len(token) >= 2
        }
        if any(
            title_tokens and previous
            and len(title_tokens & previous) / min(len(title_tokens), len(previous)) >= 0.82
            for previous in seen
        ):
            continue
        seen.append(title_tokens)
        engagement = int(item.get("engagement_total") or 0)
        ranked.append({
            **item,
            "relevance_score": relevance["score"],
            "matched_topics": relevance["matched_topics"],
            "relevance_reason": relevance["reason"],
            "rank_score": relevance["score"] + min(12, engagement // 25),
        })
    ranked.sort(
        key=lambda item: (int(item.get("rank_score") or 0), int(item.get("engagement_total") or 0)),
        reverse=True,
    )
    return ranked[:limit]


def bluesky_queries(topic_profiles: list[dict[str, str]]) -> list[str]:
    queries: list[str] = []
    for profile in topic_profiles:
        kind = profile["kind"]
        queries.extend({
            "geo": ["AI search", "GEO SEO"],
            "seo_update": ["Google update SEO", "Search Console"],
            "blackhat": ["PBN SEO", "black hat SEO"],
            "ai_tools": ["GPT", "Claude", "Gemini", "AI agent"],
            "social": ["Threads", "Instagram", "social media"],
        }.get(kind, [profile["topic"]]))
    return list(dict.fromkeys(queries))[:12]


def primary_topic_queries(topic_profiles: list[dict[str, str]]) -> list[str]:
    queries: list[str] = []
    for profile in topic_profiles:
        queries.append({
            "geo": "AI search",
            "seo_update": "Google update SEO",
            "blackhat": "PBN SEO",
            "ai_tools": "AI agent",
            "social": "Threads algorithm",
        }.get(profile["kind"], profile["topic"]))
    return list(dict.fromkeys(queries))[:6]


def fetch_bluesky_topic_posts(topic_profiles: list[dict[str, str]]) -> list[dict[str, Any]]:
    since = (datetime.now(timezone.utc) - timedelta(days=7)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    urls = [
        "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?"
        + urllib.parse.urlencode({"q": query, "limit": 20, "sort": "top", "since": since})
        for query in bluesky_queries(topic_profiles)
    ]
    def safe_fetch(url: str) -> bytes | None:
        try:
            return fetch_public_feed(url)
        except (OSError, TimeoutError, ValueError):
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, len(urls)))) as executor:
        payloads = [payload for payload in executor.map(safe_fetch, urls) if payload]
    if not payloads:
        raise OSError("Bluesky 所有題材查詢目前都無法讀取")
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for payload in payloads:
        for item in parse_bluesky(payload, limit=20):
            if item["id"] not in seen_ids:
                seen_ids.add(item["id"])
                items.append(item)
    return items


def fetch_reddit_topic_posts(topic_profiles: list[dict[str, str]]) -> list[dict[str, Any]]:
    # Reddit rate-limits bursts of anonymous requests. One compound RSS query
    # is deliberately safer than fanning out six searches per panel refresh.
    terms = [f'"{query}"' for query in primary_topic_queries(topic_profiles)]
    url = (
        "https://www.reddit.com/search.rss?"
        + urllib.parse.urlencode({"q": " OR ".join(terms), "sort": "relevance", "t": "month"})
    )
    try:
        payload = fetch_public_feed(url)
    except (OSError, TimeoutError, ValueError) as exc:
        raise OSError("Reddit 公開搜尋目前無法讀取") from exc
    if not payload:
        raise OSError("Reddit 公開搜尋目前無法讀取")
    return parse_reddit(payload)


def fetch_bing_news_topics(topic_profiles: list[dict[str, str]]) -> list[dict[str, Any]]:
    # Bing News RSS does not interpret OR consistently, so query a few
    # complete concepts separately and merge them.
    queries = bluesky_queries(topic_profiles)[:5]
    urls = [
        "https://www.bing.com/news/search?"
        + urllib.parse.urlencode({
            "q": query,
            "format": "rss",
            "mkt": "zh-TW",
            "setlang": "zh-Hant",
        })
        for query in queries
    ]

    def safe_fetch(url: str) -> bytes | None:
        try:
            return fetch_public_feed(url)
        except (OSError, TimeoutError, ValueError):
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, max(1, len(urls)))) as executor:
        payloads = [payload for payload in executor.map(safe_fetch, urls) if payload]
    if not payloads:
        raise OSError("Bing News RSS 目前無法讀取")
    items: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for payload in payloads:
        for item in parse_news_rss(payload, "Bing News", limit=30):
            if item["url"] not in seen_urls:
                seen_urls.add(item["url"])
                items.append(item)
    return items


def fetch_hacker_news_topics(topic_profiles: list[dict[str, str]]) -> list[dict[str, Any]]:
    queries = bluesky_queries(topic_profiles)[:6]
    urls = [
        "https://hn.algolia.com/api/v1/search_by_date?"
        + urllib.parse.urlencode({
            "query": query,
            "tags": "story",
            "hitsPerPage": 30,
        })
        for query in queries
    ]

    def safe_fetch(url: str) -> bytes | None:
        try:
            return fetch_public_feed(url)
        except (OSError, TimeoutError, ValueError):
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, max(1, len(urls)))) as executor:
        payloads = [payload for payload in executor.map(safe_fetch, urls) if payload]
    if not payloads:
        raise OSError("Hacker News 題材搜尋目前無法讀取")
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for payload in payloads:
        for item in parse_hacker_news_search(payload):
            if item["id"] not in seen_ids:
                seen_ids.add(item["id"])
                items.append(item)
    return items


def topic_lock_profile(query: str) -> dict[str, Any]:
    raw_topics = [
        item.strip()
        for item in re.split(r"\s+(?:OR|or)\s+|[|｜,，、;；]+", query)
        if item.strip()
    ]
    if not raw_topics:
        raw_topics = ["AI與GEO", "SEO演算法與Google更新", "Threads演算法與經營"]
    combined = " ".join(raw_topics).casefold()
    match_terms: list[str] = []
    search_terms: list[str] = []
    for triggers, aliases in TOPIC_ALIAS_GROUPS:
        if any(trigger.casefold() in combined for trigger in triggers):
            match_terms.extend(aliases)
            search_terms.append(triggers[0])
    if not match_terms:
        for topic in raw_topics:
            normalized = topic.casefold().strip()
            if len(normalized) >= 2:
                match_terms.append(normalized)
                search_terms.append(topic)
    topic_profiles = [{"topic": topic, "kind": topic_kind(topic)} for topic in raw_topics[:8]]
    return {
        "topics": list(dict.fromkeys(raw_topics))[:8],
        "topic_profiles": topic_profiles,
        "match_terms": list(dict.fromkeys(term.casefold() for term in match_terms))[:40],
        "search_terms": list(dict.fromkeys(search_terms))[:10],
        "social_queries": bluesky_queries(topic_profiles),
    }


def matches_topic_lock(item: dict[str, Any], terms: list[str]) -> bool:
    haystack = " ".join(
        str(item.get(field) or "")
        for field in ("title", "description", "context")
    ).casefold()
    for term in terms:
        clean = term.casefold().strip()
        if not clean:
            continue
        if clean.isascii() and len(clean) <= 3:
            if re.search(rf"(?<![a-z0-9]){re.escape(clean)}(?![a-z0-9])", haystack):
                return True
        elif clean in haystack:
            return True
    return False


FIREHOSE_CONCEPT_TERMS = {
    "ak-ai-agent-concept-v1": {
        "core": (
            "ai agent", "ai agents", "agentic ai", "autonomous agent", "autonomous agents",
            "agent framework", "agent workflow", "multi-agent system", "tool calling",
            "function calling", "model context protocol", "mcp server", "computer use agent",
            "coding agent", "browser agent", "ai代理", "人工智慧代理", "代理式ai",
            "自主代理", "多代理系統", "工具調用", "模型上下文協議", "智能體",
        ),
        "mechanism": (
            "workflow", "framework", "orchestration", "tool", "task", "planning", "reasoning",
            "memory", "benchmark", "protocol", "deployment", "safety", "automation", "browser",
            "code", "human in the loop", "工作流", "框架", "編排", "工具", "任務", "規劃",
            "推理", "記憶", "評測", "協議", "部署", "安全", "自動化",
        ),
    },
    "ak-seo-concept-v1": {
        "core": (
            "search engine optimization", "seo", "technical seo", "local seo", "enterprise seo",
            "international seo", "seo audit", "seo strategy", "programmatic seo", "搜尋引擎優化",
            "搜尋引擎最佳化", "技術seo",
        ),
        "mechanism": (
            "ranking", "algorithm", "crawl", "index", "serp", "keyword", "backlink", "canonical",
            "schema", "googlebot", "robots.txt", "structured data", "internal linking", "link building",
            "organic traffic", "search intent", "crawl budget", "content pruning", "topical authority",
            "排名", "演算法", "爬取", "索引", "關鍵字", "反向連結", "結構化資料", "內部連結",
            "自然流量", "搜尋意圖", "主題權威",
        ),
    },
}


def _term_positions(text: str, terms: tuple[str, ...]) -> list[tuple[int, str]]:
    positions: list[tuple[int, str]] = []
    for term in terms:
        start = text.find(term)
        while start >= 0:
            if term == "seo" and (
                (start > 0 and text[start - 1].isalnum())
                or (start + 3 < len(text) and text[start + 3].isalnum())
            ):
                start = text.find(term, start + 1)
                continue
            positions.append((start, term))
            start = text.find(term, start + max(1, len(term)))
    return positions


def firehose_concept_evidence(tag: str, title: str, inserted: str, url: str = "") -> tuple[bool, str]:
    profile = FIREHOSE_CONCEPT_TERMS.get(tag)
    if not profile:
        return False, "未知概念規則"
    clean_inserted = " ".join(inserted.split()).casefold()
    clean_title = " ".join(title.split()).casefold()
    clean_url = url.casefold()
    if len(clean_inserted) < 80:
        return False, "正文命中片段過短，疑似模板或頁尾"
    if clean_inserted.count("http://") + clean_inserted.count("https://") >= 5:
        return False, "正文連結密度過高，疑似聚合或垃圾頁"
    if (
        "[remote]" in clean_title
        or re.search(r"\b(job|jobs|hiring|vacancy)\b", clean_title)
        or re.search(r"\/(jobs?|careers?|vacancies)\/", clean_url)
    ):
        return False, "職缺頁不納入題材訊號"
    sales_signals = sum(
        marker in clean_inserted
        for marker in (
            "book a free", "book your", "call us", "call (", "get a quote",
            " call ", "schedule a consultation", "contact us", "we provide",
            " provides ", "our services",
        )
    )
    if sales_signals >= 2:
        return False, "強銷售落地頁不納入題材訊號"
    combined = f"{clean_title}\n{clean_inserted}"
    cores = _term_positions(combined, profile["core"])
    mechanisms = _term_positions(combined, profile["mechanism"])
    if not cores or not mechanisms:
        return False, "缺少核心概念或機制證據"
    nearest = min(abs(core_at - mechanism_at) for core_at, _ in cores for mechanism_at, _ in mechanisms)
    if nearest > 600:
        return False, "核心概念與機制詞距離過遠"
    distinct = {term for _, term in cores + mechanisms}
    title_has_core = bool(_term_positions(clean_title, profile["core"]))
    if tag == "ak-seo-concept-v1" and not title_has_core and len(distinct) < 3:
        return False, "SEO只被順帶提及，主題中心性不足"
    core_term = min(cores, key=lambda item: item[0])[1]
    mechanism_term = min(mechanisms, key=lambda item: abs(item[0] - cores[0][0]))[1]
    return True, f"正文近距離共現：{core_term}＋{mechanism_term}"


class InspirationFeedManager:
    """Keep hotspot detection paused until the Firehose adapter is available."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self.management_key = os.environ.get("FIREHOSE_MGMT_KEY", "").strip()

    def _firehose_tap(self) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
        _, taps_payload = firehose_request_json("/v1/taps", self.management_key)
        taps = taps_payload.get("data") if isinstance(taps_payload, dict) else []
        tap = next((item for item in taps or [] if item.get("name") == FIREHOSE_TAP_NAME), None)
        if not tap:
            raise RuntimeError("找不到 AK Threads Topic Radar tap")
        if tap.get("status") != "active":
            raise RuntimeError("AK Threads Topic Radar tap 尚未啟用")
        token = str(tap.get("token") or "")
        if not token.startswith("fh_"):
            raise RuntimeError("Firehose tap token 無法使用")
        _, rules_payload = firehose_request_json("/v1/rules", token)
        rules = {
            str(rule.get("tag") or ""): rule
            for rule in (rules_payload.get("data") or [])
            if isinstance(rule, dict)
        }
        missing = sorted(set(FIREHOSE_RULES) - set(rules))
        if missing:
            raise RuntimeError(f"Firehose 缺少概念規則：{', '.join(missing)}")
        return tap, rules

    def status(self) -> dict[str, Any]:
        if not self.management_key.startswith("fhm_"):
            return {
                "status": "paused",
                "reason": "firehose_not_configured",
                "message": "題材雷達正在更新優化中",
                "provider": None,
                "topics": [],
            }
        try:
            tap, rules = self._firehose_tap()
        except (OSError, TimeoutError, RuntimeError, ValueError) as exc:
            return {
                "status": "degraded",
                "reason": "firehose_unavailable",
                "message": "Firehose 暫時無法使用",
                "detail": str(exc)[:180],
                "provider": "Firehose",
                "topics": ["AI Agent", "SEO"],
            }
        return {
            "status": "ready",
            "reason": "firehose_connected",
            "message": "Firehose 已連線",
            "provider": "Firehose",
            "tap": {
                "name": str(tap.get("name") or FIREHOSE_TAP_NAME),
                "status": str(tap.get("status") or "active"),
                "rules_count": len(rules),
            },
            "topics": ["AI Agent", "SEO"],
            "rules": [
                {"tag": tag, "scope": "正文概念匹配", "quality": bool(rules[tag].get("quality", True))}
                for tag in FIREHOSE_RULES
            ],
        }

    def get(self, query: str, refresh: bool = False) -> dict[str, Any]:
        clean_query = " ".join(query.split())[:300]
        availability = self.status()
        if availability["status"] == "paused":
            return {
                **availability,
                "detail": "尚未設定可用的 Firehose；免費來源不會在主來源缺席時冒充完整熱點雷達。",
                "query": clean_query,
                "fetched_at": utc_now(),
                "cached": False,
                "sources": [],
                "errors": [],
                "backup_policy": {
                    "activation": "firehose_configured_but_temporarily_unavailable",
                    "automatic_candidates": ["GDELT DOC 2.0", "Google News RSS", "Bing News RSS"],
                    "manual_candidate": "Talkwalker Alerts RSS",
                },
            }
        if availability["status"] == "degraded":
            fallback = self.get_keyless_research(clean_query or "AI Agent｜SEO", refresh)
            return {
                **fallback,
                "status": "degraded",
                "reason": "firehose_unavailable_fallback_active",
                "primary_error": availability.get("detail"),
                "boundary": "Firehose 已設定但暫時不可用；目前顯示免費降級來源，不代表完整即時網頁串流。",
            }

        cache_key = "firehose:ai-agent-seo"
        with self.lock:
            cached = self.cache.get(cache_key)
            if cached and not refresh and time.time() - cached[0] < INSPIRATION_CACHE_TTL:
                return {**cached[1], "cached": True}
        if not refresh:
            return {
                "status": "ready",
                "reason": "awaiting_user_refresh",
                "query": "AI Agent｜SEO",
                "topic_lock": ["AI Agent", "SEO"],
                "fetched_at": "",
                "cached": False,
                "sources": [],
                "errors": [],
                "boundary": "Firehose 已連線；按下刷新後才會開啟短串流並使用 match 額度。",
            }
        try:
            tap, rules = self._firehose_tap()
            payload = self._read_firehose_stream(tap, rules)
        except (OSError, TimeoutError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
            fallback = self.get_keyless_research(clean_query or "AI Agent｜SEO", refresh)
            return {
                **fallback,
                "status": "degraded",
                "reason": "firehose_stream_failed_fallback_active",
                "primary_error": str(exc)[:180],
                "boundary": "Firehose 串流暫時失敗；目前顯示免費降級來源，不代表完整即時網頁串流。",
            }
        with self.lock:
            self.cache[cache_key] = (time.time(), payload)
        return payload

    def _read_firehose_stream(
        self,
        tap: dict[str, Any],
        rules: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        token = str(tap.get("token") or "")
        url = "https://api.firehose.com/v1/stream?timeout=3&since=24h&limit=25"
        request = urllib.request.Request(
            url,
            headers={"Authorization": f"Bearer {token}", "Accept": "text/event-stream"},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read(INSPIRATION_MAX_BYTES + 1)
        if len(raw) > INSPIRATION_MAX_BYTES:
            raise ValueError("Firehose 串流回傳內容過大")

        tag_by_id = {str(rule.get("id")): tag for tag, rule in rules.items()}
        grouped: dict[str, list[dict[str, Any]]] = {tag: [] for tag in FIREHOSE_RULES}
        candidate_counts: dict[str, int] = {tag: 0 for tag in FIREHOSE_RULES}
        normalized = raw.decode("utf-8", errors="replace").replace("\r\n", "\n")
        for block in normalized.split("\n\n"):
            lines = block.splitlines()
            event = next((line[6:].strip() for line in lines if line.startswith("event:")), "")
            if event != "update":
                continue
            data = "\n".join(line[5:].lstrip() for line in lines if line.startswith("data:"))
            if not data:
                continue
            match = json.loads(data)
            document = match.get("document") if isinstance(match, dict) else {}
            if not isinstance(document, dict):
                continue
            matched_tags = [tag_by_id.get(str(rule_id), "") for rule_id in match.get("query_ids") or []]
            matched_tags = [tag for tag in matched_tags if tag in FIREHOSE_RULES]
            if not matched_tags:
                continue
            chunks = (document.get("diff") or {}).get("chunks") or []
            inserted = " ".join(
                str(chunk.get("text") or "").strip()
                for chunk in chunks
                if isinstance(chunk, dict) and chunk.get("typ") == "ins"
            ).strip()
            title = str(document.get("title") or "").strip() or inserted[:160]
            page_url = str(document.get("url") or "").strip()
            if not title or not page_url:
                continue
            accepted_tags: list[str] = []
            evidence_reasons: list[str] = []
            for tag in matched_tags:
                candidate_counts[tag] += 1
                accepted, evidence = firehose_concept_evidence(tag, title, inserted, page_url)
                if accepted:
                    accepted_tags.append(tag)
                    evidence_reasons.append(evidence)
            if not accepted_tags:
                continue
            topics = ["AI Agent" if tag == "ak-ai-agent-concept-v1" else "SEO" for tag in accepted_tags]
            item = {
                "id": f"firehose-{hashlib.sha1(page_url.encode('utf-8')).hexdigest()[:12]}",
                "source": "Firehose",
                "source_kind": "web",
                "title": title,
                "description": inserted[:360] or "Firehose 在新抓取的頁面正文中命中你的概念規則。",
                "signal": "新網頁命中",
                "published_at": str(document.get("publish_time") or match.get("matched_at") or ""),
                "url": page_url,
                "context": urllib.parse.urlparse(page_url).netloc or "Firehose 即時網頁",
                "relevance_score": 98,
                "matched_topics": list(dict.fromkeys(topics)),
                "relevance_reason": "；".join(evidence_reasons),
                "rank_score": 98,
            }
            for tag in accepted_tags:
                if len(grouped[tag]) < 12:
                    grouped[tag].append(item)

        sources = []
        for tag, items in grouped.items():
            unique = list({item["id"]: item for item in items}.values())
            label = "AI Agent" if tag == "ak-ai-agent-concept-v1" else "SEO"
            sources.append({
                "name": f"Firehose · {label}",
                "ok": True,
                "items": unique,
                "candidate_count": candidate_counts[tag],
                "filtered_out": max(0, candidate_counts[tag] - len(unique)),
                "accepted_count": len(unique),
            })
        return {
            "status": "ready",
            "reason": "firehose_connected",
            "query": "AI Agent｜SEO",
            "topic_lock": ["AI Agent", "SEO"],
            "fetched_at": utc_now(),
            "cache_ttl_seconds": INSPIRATION_CACHE_TTL,
            "cached": False,
            "sources": sources,
            "errors": [],
            "ranking": {"method": "firehose-concept-rules-v1", "minimum_relevance": 90},
            "boundary": "Firehose 依頁面新增正文匹配 AI Agent 與 SEO 概念規則；它代表新網頁訊號，不等同社群互動熱度。",
        }

    def get_keyless_research(self, query: str, refresh: bool = False) -> dict[str, Any]:
        """Retain legacy adapters for canaries and research, never product routing."""
        clean_query = " ".join(query.split())[:300] or "AI與GEO｜SEO演算法與Google更新｜Threads演算法與經營"
        topic_lock = topic_lock_profile(clean_query)
        cache_key = clean_query.casefold()
        with self.lock:
            cached = self.cache.get(cache_key)
            if cached and not refresh and time.time() - cached[0] < INSPIRATION_CACHE_TTL:
                return {**cached[1], "cached": True}

        sources: list[dict[str, Any]] = []
        errors: list[dict[str, str]] = []
        source_jobs = (
            (
                "Google Trends",
                lambda: parse_google_trends(
                    fetch_public_feed("https://trends.google.com/trending/rss?geo=TW"),
                    limit=30,
                ),
            ),
            (
                "Google News",
                lambda: parse_google_news(
                    fetch_public_feed(
                        "https://news.google.com/rss/search?"
                        + urllib.parse.urlencode({
                            "q": " OR ".join(topic_lock["social_queries"][:8]),
                            "hl": "zh-TW",
                            "gl": "TW",
                            "ceid": "TW:zh-Hant",
                        })
                    ),
                    limit=30,
                ),
            ),
            (
                "Bing News",
                lambda: fetch_bing_news_topics(topic_lock["topic_profiles"]),
            ),
            (
                "Reddit",
                lambda: fetch_reddit_topic_posts(topic_lock["topic_profiles"]),
            ),
            (
                "Hacker News",
                lambda: fetch_hacker_news_topics(topic_lock["topic_profiles"]),
            ),
            (
                "Bluesky（補充）",
                lambda: fetch_bluesky_topic_posts(topic_lock["topic_profiles"]),
            ),
            (
                "Mastodon（補充）",
                lambda: parse_mastodon(
                    fetch_public_feed("https://mastodon.social/api/v1/trends/statuses?limit=40"),
                    limit=40,
                ),
            ),
        )

        def load_source(source_job: tuple[str, Any]) -> dict[str, Any]:
            source_name, loader = source_job
            try:
                candidates = loader()
                items = rank_topic_candidates(
                    candidates,
                    topic_lock["topic_profiles"],
                    limit=8,
                )
                return {
                    "name": source_name,
                    "ok": True,
                    "items": items,
                    "candidate_count": len(candidates),
                    "filtered_out": len(candidates) - len(items),
                    "accepted_count": len(items),
                }
            except (OSError, TimeoutError, ValueError, ET.ParseError, json.JSONDecodeError) as exc:
                return {
                    "name": source_name,
                    "ok": False,
                    "items": [],
                    "candidate_count": 0,
                    "filtered_out": 0,
                    "accepted_count": 0,
                    "error": str(exc)[:180],
                }

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(source_jobs)) as executor:
            source_results = list(executor.map(load_source, source_jobs))
        for source in source_results:
            sources.append(source)
            if not source["ok"]:
                errors.append({"source": source["name"], "error": source.get("error") or "讀取失敗"})

        payload = {
            "query": clean_query,
            "topic_lock": topic_lock["topics"],
            "match_terms": topic_lock["match_terms"],
            "fetched_at": utc_now(),
            "cache_ttl_seconds": INSPIRATION_CACHE_TTL,
            "cached": False,
            "sources": sources,
            "errors": errors,
            "ranking": {
                "method": "strict-topic-v2",
                "minimum_relevance": 75,
                "dimensions": ["題材中心性", "專屬概念共現", "社群互動", "來源內排序"],
            },
            "boundary": "預設來源全部免金鑰、安裝即用；Threads 官方搜尋需使用者自己的 Meta 權限，只能作為選用加強來源。泛泛提到 AI、SEO 或 Meta 不會通過題材鎖定。",
        }
        with self.lock:
            self.cache[cache_key] = (time.time(), payload)
        return payload


class ThreadsSyncManager:
    """Validate and import official Threads data without persisting secrets."""

    def __init__(self, skill_root: Path, data_root: Path) -> None:
        self.skill_root = skill_root
        self.data_root = data_root
        self.lock = threading.Lock()
        self.job: dict[str, Any] = {
            "status": "idle",
            "summary": "尚未開始同步",
            "started_at": None,
            "finished_at": None,
            "log": "",
            "staged_path": "",
        }

    def public_status(self) -> dict[str, Any]:
        with self.lock:
            return dict(self.job)

    def validate_token(self, token: str) -> dict[str, str]:
        clean = token.strip()
        if not clean or len(clean) > 4096:
            raise ValueError("請貼上有效的 Threads API token")
        query = urllib.parse.urlencode({
            "fields": "id,username",
            "access_token": clean,
        })
        request = urllib.request.Request(
            f"{THREADS_API_BASE}/me?{query}",
            headers={"User-Agent": "AK-Threads-Booster/1.0"},
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise ValueError("Meta 驗證失敗；請檢查 token、Threads Tester 邀請與 threads_basic 權限") from exc
        user_id = str(payload.get("id") or "")
        if not user_id:
            raise ValueError("Meta 沒有回傳 Threads 使用者 ID")
        return {
            "id": user_id,
            "username": str(payload.get("username") or ""),
        }

    def start(self, token: str, app_secret: str = "") -> dict[str, Any]:
        profile = self.validate_token(token)
        with self.lock:
            if self.job.get("status") == "running":
                raise ValueError("Threads 同步已在執行中")
            job_id = uuid.uuid4().hex[:12]
            self.job = {
                "id": job_id,
                "status": "running",
                "summary": f"正在同步 @{profile['username'] or profile['id']}",
                "username": profile["username"],
                "started_at": utc_now(),
                "finished_at": None,
                "log": "",
                "staged_path": "",
            }
        worker = threading.Thread(
            target=self._run,
            args=(job_id, token, app_secret),
            daemon=True,
            name="ak-panel-threads-sync",
        )
        worker.start()
        return self.public_status()

    def _run(self, job_id: str, token: str, app_secret: str) -> None:
        imports_dir = self.data_root / ".ak-panel" / "imports"
        imports_dir.mkdir(parents=True, exist_ok=True)
        staged = imports_dir / f"threads-{job_id}.json"
        current = newest_file(self.data_root, ("threads_daily_tracker.json",))
        initial_hash = hashlib.sha256(current.read_bytes()).hexdigest() if current and current.exists() else ""
        env = os.environ.copy()
        env["THREADS_ACCESS_TOKEN"] = token
        if app_secret.strip():
            env["THREADS_APP_SECRET"] = app_secret.strip()
        command = [
            sys.executable,
            str(self.skill_root / "scripts" / "fetch_threads.py"),
            "--output",
            str(staged),
        ]
        try:
            completed = subprocess.run(
                command,
                cwd=str(self.skill_root),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=3600,
                check=False,
            )
            output = ((completed.stdout or "") + (completed.stderr or ""))[-120_000:]
            if completed.returncode != 0 or not staged.exists():
                self._finish(job_id, "failed", f"同步失敗（結束碼 {completed.returncode}）", output, staged)
                return
            target = current or (self.data_root / "threads_daily_tracker.json")
            latest_hash = hashlib.sha256(target.read_bytes()).hexdigest() if target.exists() else ""
            if latest_hash != initial_hash:
                self._finish(
                    job_id,
                    "needs_review",
                    "同步期間 tracker 已變動；新資料已保留，未覆蓋原檔",
                    output,
                    staged,
                )
                return
            if target.exists():
                backup = target.with_suffix(target.suffix + f".before-sync-{job_id}.bak")
                shutil.copy2(target, backup)
            staged.replace(target)
            self._finish(job_id, "completed", f"已同步到 {target.name}", output, target)
        except subprocess.TimeoutExpired:
            self._finish(job_id, "failed", "同步超過 60 分鐘，已停止", "", staged)
        except Exception as exc:  # pragma: no cover - OS/network boundary
            self._finish(job_id, "failed", f"同步失敗：{exc}", "", staged)
        finally:
            env.pop("THREADS_ACCESS_TOKEN", None)
            env.pop("THREADS_APP_SECRET", None)

    def _finish(
        self,
        job_id: str,
        status: str,
        summary: str,
        log: str,
        path: Path,
    ) -> None:
        with self.lock:
            if self.job.get("id") != job_id:
                return
            self.job.update({
                "status": status,
                "summary": summary,
                "finished_at": utc_now(),
                "log": log,
                "staged_path": str(path) if path.exists() else "",
            })


class TaskManager:
    """Single-worker queue for local agent jobs.

    Serial execution is intentional: multiple skills may update the same tracker
    and compiled files, so concurrent writers would violate the shared-state
    boundary.
    """

    def __init__(self, skill_root: Path, data_root: Path, default_provider: str = "auto") -> None:
        self.skill_root = skill_root
        self.data_root = data_root
        self.providers = detect_agent_providers()
        self._apply_provider_health()
        configured = str(load_panel_config(data_root).get("provider") or "auto")
        requested = configured if default_provider == "auto" else default_provider
        self.default_provider = self._pick_default_provider(requested)
        self.tasks_dir = data_root / ".ak-panel" / "tasks"
        self.tasks_dir.mkdir(parents=True, exist_ok=True)
        self.tasks: dict[str, dict[str, Any]] = {}
        self.pending: queue.Queue[str] = queue.Queue()
        self.lock = threading.Lock()
        self._load_existing_tasks()
        self._migrate_provider_health_from_tasks()
        if not self.providers.get(self.default_provider, {}).get("available"):
            self.default_provider = self._pick_default_provider("auto")
        self.worker = threading.Thread(target=self._work, daemon=True, name="ak-panel-task-worker")
        self.worker.start()

    def _pick_default_provider(self, requested: str) -> str:
        if requested in self.providers and self.providers[requested]["available"]:
            return requested
        for provider_id in ("codex", "claude"):
            if self.providers.get(provider_id, {}).get("available"):
                return provider_id
        return "codex"

    def _provider_version(self, provider: str) -> str:
        executable = str(self.providers.get(provider, {}).get("executable") or "")
        if not executable:
            return ""
        try:
            completed = subprocess.run(
                [executable, "--version"],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return (completed.stdout or completed.stderr or "").strip().splitlines()[0][:120]

    def _apply_provider_health(self) -> None:
        health = load_json_file(provider_health_path(self.data_root), {})
        codex_health = health.get("codex") if isinstance(health, dict) else None
        if not isinstance(codex_health, dict):
            return
        current_version = self._provider_version("codex")
        if current_version and codex_health.get("version") == current_version:
            if codex_health.get("status") == "runtime_incompatible":
                self.providers["codex"].update({
                    "available": False,
                    "status": "runtime_incompatible",
                    "description": "此版本曾被 Meta Agent canary 證實無法執行目前預設模型；更新 Codex 後會自動重新檢查。",
                })

    def _persist_provider_failure(self, provider: str, status: str) -> None:
        health = load_json_file(provider_health_path(self.data_root), {})
        if not isinstance(health, dict):
            health = {}
        health[provider] = {
            "status": status,
            "version": self._provider_version(provider),
            "observed_at": utc_now(),
        }
        atomic_write_json(provider_health_path(self.data_root), health)

    def _migrate_provider_health_from_tasks(self) -> None:
        health_path = provider_health_path(self.data_root)
        if health_path.exists():
            return
        observed = any(
            task.get("fallback_from") == "codex"
            and (
                "不相容" in str(task.get("provider_note") or "")
                or "requires a newer version of Codex" in str(task.get("log") or "")
            )
            for task in self.tasks.values()
        )
        if observed:
            self._persist_provider_failure("codex", "runtime_incompatible")
            self._apply_provider_health()

    def _load_existing_tasks(self) -> None:
        paths = sorted(
            self.tasks_dir.glob("*.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )[:200]
        for path in paths:
            loaded = load_json_file(path, {})
            if not isinstance(loaded, dict) or not loaded.get("id"):
                continue
            if loaded.get("status") in {"queued", "running"}:
                loaded.update({
                    "status": "failed",
                    "summary": "面板服務重啟，上一個執行已中斷",
                    "finished_at": utc_now(),
                    "exit_code": None,
                })
                atomic_write_json(path, loaded)
            elif loaded.get("status") == "completed" and loaded.get("provider") == "codex":
                reduced, total_tokens = reduce_legacy_codex_log(str(loaded.get("log") or ""))
                if reduced != loaded.get("log"):
                    loaded["log"] = reduced
                    loaded["usage"] = {
                        **(loaded.get("usage") if isinstance(loaded.get("usage"), dict) else {}),
                        "total_tokens": total_tokens,
                        "model": "codex",
                    }
                    atomic_write_json(path, loaded)
            loaded["process"] = None
            self.tasks[str(loaded["id"])] = loaded

    def capabilities(self) -> dict[str, Any]:
        active = self.providers.get(self.default_provider, {})
        return {
            "available": any(item["available"] for item in self.providers.values()),
            "cli": self.default_provider,
            "default_provider": self.default_provider,
            "providers": [
                {key: value for key, value in item.items() if key != "executable"}
                for item in self.providers.values()
            ],
            "actions": {
                key: value
                for key, value in ACTION_CATALOG.items()
                if not value.get("hidden")
            },
            "concurrency": 1,
            "reason": "" if active.get("available") else "找不到可安全自動執行的 Agent CLI",
        }

    def set_default_provider(self, provider: str) -> str:
        selected = self._pick_default_provider(provider)
        if provider != "auto" and selected != provider:
            raise ValueError("選擇的 CLI 目前不可安全執行")
        self.default_provider = selected
        return selected

    def refresh_providers(self) -> dict[str, Any]:
        requested = self.default_provider
        self.providers = detect_agent_providers()
        self._apply_provider_health()
        self.default_provider = self._pick_default_provider(requested)
        return self.capabilities()

    def create(
        self,
        action: str,
        user_input: str,
        provider: str | None = None,
        token_mode: str | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        spec = ACTION_CATALOG.get(action)
        if not spec:
            raise ValueError("不支援的任務類型")
        clean_input = user_input.strip()
        if spec["requires_input"] and not clean_input:
            raise ValueError("這個任務需要先提供內容")
        if len(clean_input) > 50_000:
            raise ValueError("輸入內容超過 50,000 字元")
        selected_token_mode = token_mode or str(load_panel_config(self.data_root).get("token_mode") or "low")
        if selected_token_mode not in {"low", "high"}:
            raise ValueError("token_mode 必須是 low 或 high")
        selected_provider = provider or self.default_provider
        provider_info = self.providers.get(selected_provider)
        if not provider_info or not provider_info["available"]:
            raise ValueError("選擇的 Agent 尚未通過安全非互動驗證")
        available_models = {
            str(item.get("id"))
            for item in provider_info.get("models", [])
            if isinstance(item, dict) and item.get("id")
        }
        selected_model = model or str(provider_info.get("default_model") or "")
        if selected_model not in available_models:
            raise ValueError("選擇的 AI 模型不在目前 CLI 的可用清單")
        task_id = uuid.uuid4().hex[:12]
        prompt = self._build_prompt(action, clean_input, selected_token_mode)
        task = {
            "id": task_id,
            "action": action,
            "label": spec["label"],
            "provider": selected_provider,
            "provider_label": provider_info["label"],
            "model": selected_model,
            "token_mode": selected_token_mode,
            "status": "queued",
            "writes_data": spec["writes_data"],
            "created_at": utc_now(),
            "started_at": None,
            "finished_at": None,
            "exit_code": None,
            "summary": "等待前一個任務完成",
            "log": "",
            "prompt": prompt,
            "process": None,
        }
        if action == "audience":
            tracker = newest_file(self.data_root, ("threads_daily_tracker.json",))
            audience = load_or_build_audience_lenses(tracker, self.data_root)
            task.update({
                "input_hash": hashlib.sha256(clean_input.encode("utf-8")).hexdigest(),
                "input_preview": clean_input.replace("\n", " ")[:180],
                "source_tracker_hash": audience.get("source_tracker_hash", ""),
                "audience_snapshot": [
                    {
                        "response_type": lens.get("response_type"),
                        "name": lens.get("name"),
                        "priority": lens.get("priority"),
                        "source_count": lens.get("source_count"),
                        "confidence": lens.get("confidence"),
                    }
                    for lens in (audience.get("lenses") or [])
                    if lens.get("enabled")
                ],
            })
        with self.lock:
            self.tasks[task_id] = task
            self._persist(task)
        self.pending.put(task_id)
        return public_task(task)

    def create_follow_up(self, parent_task_id: str, question: str) -> dict[str, Any]:
        clean_question = question.strip()
        if not clean_question:
            raise ValueError("請先輸入想接續討論的問題")
        if len(clean_question) > 20_000:
            raise ValueError("接續討論內容超過 20,000 字元")
        with self.lock:
            parent = self.tasks.get(parent_task_id)
            if not parent:
                raise ValueError("找不到要接續的任務")
            if parent.get("status") != "completed" or not str(parent.get("log") or "").strip():
                raise ValueError("任務完成並產生結果後才能接續討論")
            parent_snapshot = dict(parent)
            root_id = str(parent.get("conversation_root_id") or parent_task_id)
            root = dict(self.tasks.get(root_id) or parent)
            max_turns = 3 if parent.get("token_mode") == "low" else 6
            chain: list[dict[str, Any]] = []
            cursor: dict[str, Any] | None = parent
            seen: set[str] = set()
            while cursor and len(chain) < max_turns:
                cursor_id = str(cursor.get("id") or "")
                if not cursor_id or cursor_id in seen:
                    break
                seen.add(cursor_id)
                chain.append(dict(cursor))
                ancestor_id = str(cursor.get("parent_task_id") or "")
                cursor = self.tasks.get(ancestor_id) if ancestor_id else None
        provider = str(parent_snapshot.get("provider") or "")
        provider_info = self.providers.get(provider)
        if not provider_info or not provider_info.get("available"):
            raise ValueError("原任務使用的 Agent 目前不可用")
        model = str(parent_snapshot.get("model") or provider_info.get("default_model") or "")
        available_models = {
            str(item.get("id"))
            for item in provider_info.get("models", [])
            if isinstance(item, dict) and item.get("id")
        }
        if model not in available_models:
            model = str(provider_info.get("default_model") or "")
        token_mode = str(parent_snapshot.get("token_mode") or "low")
        per_result_limit = 6_000 if token_mode == "low" else 12_000
        root_prompt_limit = 8_000 if token_mode == "low" else 16_000

        def bounded(value: Any, limit: int) -> str:
            text = str(value or "")
            if len(text) <= limit:
                return text
            head = max(800, limit // 3)
            return f"{text[:head]}\n\n[…中間內容已依 Token 模式縮減…]\n\n{text[-(limit - head):]}"

        transcript: list[str] = []
        for item in reversed(chain):
            if item.get("follow_up_question"):
                transcript.append(f"使用者追問：\n{bounded(item['follow_up_question'], 3_000)}")
            transcript.append(f"Agent 回覆：\n{bounded(item.get('log'), per_result_limit)}")
        transcript_text = "\n\n".join(transcript)
        prompt = (
            "你正在接續 AK Threads OS 面板中的既有任務討論。"
            "\n直接回答最新追問，不要從頭重跑整份分析，也不要要求使用者重新貼上已存在的內容。"
            "\n沿用原任務的證據邊界；若新問題需要尚未提供的資料，明確指出缺口。"
            "\n這仍是唯讀任務：不要修改 tracker、compiled 或工作區檔案。"
            f"\n本次模式：{'低 token' if token_mode == 'low' else '高 token'}；"
            f"已保留最近 {len(chain)} 輪對話上下文。"
            f"\n\n原始任務上下文：\n{bounded(root.get('prompt'), root_prompt_limit)}"
            f"\n\n最近對話：\n{transcript_text}"
            f"\n\n最新追問：\n{clean_question}"
            "\n\n請用繁體中文直接續答。"
        )
        task_id = uuid.uuid4().hex[:12]
        task = {
            "id": task_id,
            "action": "follow_up",
            "label": f"接續討論 · {root.get('label') or parent_snapshot.get('label') or 'Agent 任務'}",
            "provider": provider,
            "provider_label": provider_info["label"],
            "model": model,
            "token_mode": token_mode,
            "status": "queued",
            "writes_data": False,
            "created_at": utc_now(),
            "started_at": None,
            "finished_at": None,
            "exit_code": None,
            "summary": "等待前一個任務完成",
            "log": "",
            "prompt": prompt,
            "process": None,
            "parent_task_id": parent_task_id,
            "conversation_root_id": root_id,
            "conversation_root_action": str(root.get("action") or parent_snapshot.get("conversation_root_action") or ""),
            "conversation_depth": int(parent_snapshot.get("conversation_depth") or 0) + 1,
            "follow_up_question": clean_question,
            "input_preview": clean_question.replace("\n", " ")[:180],
        }
        with self.lock:
            self.tasks[task_id] = task
            self._persist(task)
        self.pending.put(task_id)
        return public_task(task)

    def list(self, action: str | None = None, limit: int = MAX_TASKS_RETURNED) -> list[dict[str, Any]]:
        with self.lock:
            tasks = sorted(self.tasks.values(), key=lambda item: item["created_at"], reverse=True)
            if action:
                tasks = [task for task in tasks if task.get("action") == action]
            return [public_task(item) for item in tasks[:max(1, min(limit, 200))]]

    def get(self, task_id: str) -> dict[str, Any] | None:
        with self.lock:
            task = self.tasks.get(task_id)
            return public_task(task) if task else None

    def cancel(self, task_id: str) -> dict[str, Any] | None:
        process: subprocess.Popen[Any] | None = None
        with self.lock:
            task = self.tasks.get(task_id)
            if not task:
                return None
            if task["status"] == "queued":
                task["status"] = "cancelled"
                task["summary"] = "已取消"
                task["finished_at"] = utc_now()
            elif task["status"] == "running":
                process = task.get("process")
                task["status"] = "cancelled"
                task["summary"] = "已取消"
                task["finished_at"] = utc_now()
                task["cancel_requested_at"] = utc_now()
            self._persist(task)
            result = public_task(task)
        if process:
            threading.Thread(
                target=self._finish_cancel,
                args=(task_id, process),
                daemon=True,
                name=f"ak-panel-cancel-{task_id}",
            ).start()
        return result

    def _finish_cancel(self, task_id: str, process: subprocess.Popen[Any]) -> None:
        terminated = terminate_process_tree(process)
        with self.lock:
            task = self.tasks.get(task_id)
            if not task:
                return
            task["cancel_cleanup"] = {
                "tree_terminated": terminated,
                "process_id": process.pid,
                "checked_at": utc_now(),
            }
            if task.get("process") is process:
                task["process"] = None
            self._persist(task)

    def _build_prompt(self, action: str, user_input: str, token_mode: str | None = None) -> str:
        if action == "translate":
            return (
                "你是 AK Threads OS 的批次翻譯器。"
                "\n把輸入 JSON 陣列中每個 title 忠實翻成自然、精簡的台灣繁體中文。"
                "\n品牌名、產品名、模型名、SEO、GEO、AI、Threads 等專有名詞保持正確。"
                "\n不要改寫成新標題、不要補充事實、不要刪除原意、不要使用簡體中文。"
                "\n只輸出合法 JSON，不要 Markdown、解釋或程式碼圍欄。"
                '\n格式必須是：{"translations":[{"id":"原 id","title_zh":"繁中翻譯"}]}'
                "\n每個輸入 id 必須剛好回傳一次，順序保持一致。"
                f"\n\n輸入 JSON：\n{user_input}"
            )
        route = ACTION_CATALOG[action]["route"]
        selected_token_mode = token_mode or str(load_panel_config(self.data_root).get("token_mode") or "low")
        if selected_token_mode not in {"low", "high"}:
            raise ValueError("token_mode 必須是 low 或 high")
        token_label = "低 token 版" if selected_token_mode == "low" else "高 token 版"
        token_contract = (
            "\n低 token 契約：compiled-first；最多 3 個歷史比較；輸出 brief；"
            "只有資料歧義、演算法紅線或 compiled 過期時才讀最小必要原始資料。"
            if selected_token_mode == "low"
            else
            "\n高 token 契約：不要依賴 compiled 快取作為主要證據；直接讀取完整相關知識與較深歷史；"
            "輸出 full；重要結論需回到 tracker 或原始檔驗證。"
        )
        data_note = (
            f"使用 AK-Threads-Booster 的 {route} 流程完成這個面板任務。"
            f"\n使用者資料根目錄：{self.data_root}"
            f"\n本次執行模式：{token_label}。這是面板已代替使用者選定的模式，不要再次詢問。"
            f"{token_contract}"
            "\n遵守 AGENTS.md、對應 sub-skill 與 tracker source-of-truth 邊界。"
            "\n這是從本機 SaaS 面板明確送出的單一任務；直接執行到可交付狀態。"
            "\n本階段是唯讀 Agent 任務：不要修改 tracker、compiled 或任何工作區檔案，只把結果輸出到最終回覆。"
            "\n最後用繁體中文輸出：結果、證據、仍需使用者處理的事項。"
        )
        if user_input:
            data_note += f"\n\n使用者輸入：\n{user_input}"
        audience = load_or_build_audience_lenses(
            newest_file(self.data_root, ("threads_daily_tracker.json",)),
            self.data_root,
        )
        enabled_lenses = [
            {
                "response_type": item.get("response_type"),
                "name": item.get("name"),
                "description": item.get("description"),
                "priority": item.get("priority"),
                "source_count": item.get("source_count"),
                "confidence": item.get("confidence"),
            }
            for item in (audience.get("lenses") or [])
            if item.get("enabled")
        ]
        if enabled_lenses and action in {"topics", "draft", "analyze", "predict", "audience"}:
            data_note += (
                "\n\n面板啟用的 Audience Evidence 視角（來自真實留言分類，可由使用者改名與調整優先度；"
                "不是虛構人物，不可生成假留言或病毒保證）：\n"
                + json.dumps(enabled_lenses, ensure_ascii=False)
            )
        if action == "audience":
            data_note += (
                "\n\n這是 Audience Lab 的獨立發文前驗證。請固定用以下順序輸出："
                "\n1. 一句話結論（可發／修改後可發／先不要發）"
                "\n2. STOP：陌生讀者是否會停下，引用可觀察的內容原因"
                "\n3. KEEP：是否有繼續讀的推進力與斷點"
                "\n4. TRUST：證據、限制與可信度缺口"
                "\n5. PASS-ON：分享／轉述動機"
                "\n6. 各啟用群眾視角的反應摘要（只描述反應傾向，不可捏造人物或留言引號）"
                "\n7. 最高價值的一個修改。不要整篇改寫，除非使用者明確要求。"
            )
        return data_note

    def _command(self, provider: str | None = None, model: str | None = None) -> list[str]:
        provider_id = provider or self.default_provider
        info = self.providers.get(provider_id) or {}
        executable = str(info.get("executable") or provider_id)
        if provider_id not in {"codex", "claude"}:
            raise ValueError(f"{provider_id} 尚未有通過唯讀驗證的 CLI adapter")
        selected_model = model or str(info.get("default_model") or "")
        available_models = {
            str(item.get("id"))
            for item in info.get("models", [])
            if isinstance(item, dict) and item.get("id")
        }
        if selected_model not in available_models:
            raise ValueError("選擇的 AI 模型不在目前 CLI 的可用清單")
        if provider_id == "claude":
            command = [
                executable,
                "--print",
                "--input-format",
                "text",
                "--output-format",
                "json",
                "--model",
                selected_model,
                "--permission-mode",
                "dontAsk",
                "--no-session-persistence",
                "--tools",
                "Read,Glob,Grep",
            ]
            if self.data_root != self.skill_root:
                command.extend(["--add-dir", str(self.data_root)])
            return command
        command = [
            executable,
            "--ask-for-approval",
            "never",
            "exec",
        ]
        if selected_model != "auto":
            command.extend(["--model", selected_model])
        command.extend([
            "-C",
            str(self.skill_root),
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--ephemeral",
            "--color",
            "never",
            "--json",
            "-",
        ])
        if self.data_root != self.skill_root:
            sandbox_index = command.index("--sandbox")
            command[sandbox_index:sandbox_index] = ["--add-dir", str(self.data_root)]
        return command

    def _work(self) -> None:
        while True:
            task_id = self.pending.get()
            with self.lock:
                task = self.tasks.get(task_id)
                if not task or task["status"] == "cancelled":
                    self.pending.task_done()
                    continue
                provider_info = self.providers.get(str(task.get("provider") or ""))
                if not provider_info or not provider_info["available"]:
                    task["status"] = "failed"
                    task["summary"] = "選擇的 Agent 不可用"
                    task["finished_at"] = utc_now()
                    self._persist(task)
                    self.pending.task_done()
                    continue
                task["status"] = "running"
                task["summary"] = "Agent 正在處理"
                task["started_at"] = utc_now()
                self._persist(task)
            try:
                exit_code = self._run_provider(task, str(task["provider"]))
                incompatible_codex = (
                    exit_code != 0
                    and task.get("provider") == "codex"
                    and task.get("status") != "cancelled"
                    and "requires a newer version of Codex"
                    in (task.get("provider_diagnostics", "") + task.get("log", ""))
                    and self.providers.get("claude", {}).get("available")
                )
                if incompatible_codex and task.get("summary") != "正在停止":
                    self._persist_provider_failure("codex", "runtime_incompatible")
                    with self.lock:
                        self.providers["codex"].update({
                            "available": False,
                            "status": "runtime_incompatible",
                            "description": "已安裝，但目前 CLI 版本無法執行設定的預設模型；本次已改由 Claude Code 接手。",
                        })
                        if self.default_provider == "codex":
                            self.default_provider = "claude"
                        task["fallback_from"] = "codex"
                        task["provider"] = "claude"
                        task["provider_label"] = self.providers["claude"]["label"]
                        task["model"] = self.providers["claude"]["default_model"]
                        task["provider_note"] = "Codex CLI 與預設模型不相容，已由 Claude Code 自動接手"
                        task["summary"] = "Codex 版本與預設模型不相容，已自動切換 Claude Code"
                        task["log"] = (
                            task["log"]
                            + "\n\n--- AUTO FALLBACK: Codex → Claude Code ---\n"
                        )[-120_000:]
                        self._persist(task)
                    exit_code = self._run_provider(task, "claude")
                with self.lock:
                    task["exit_code"] = exit_code
                    task["finished_at"] = utc_now()
                    if task["status"] == "cancelled":
                        task["summary"] = "已取消"
                    elif exit_code == 0:
                        task["status"] = "completed"
                        task["summary"] = "任務已完成"
                    else:
                        task["status"] = "failed"
                        task["summary"] = f"CLI 結束碼 {exit_code}"
                    task["process"] = None
                    self._persist(task)
            except Exception as exc:  # pragma: no cover - OS/process boundary
                with self.lock:
                    if task.get("status") == "cancelled":
                        task["summary"] = "已取消"
                    else:
                        task["status"] = "failed"
                        task["summary"] = str(exc)
                    task["finished_at"] = utc_now()
                    task["process"] = None
                    self._persist(task)
            finally:
                self.pending.task_done()

    def _run_provider(self, task: dict[str, Any], provider: str) -> int:
        with self.lock:
            output_start = len(task.get("log", ""))
        process = subprocess.Popen(
            self._command(provider, str(task.get("model") or "")),
            cwd=str(self.skill_root),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0,
            start_new_session=os.name != "nt",
        )
        with self.lock:
            task["process"] = process
            cancelled_before_start = task.get("status") == "cancelled"
        if cancelled_before_start:
            terminate_process_tree(process)
            return process.returncode if process.returncode is not None else -1
        assert process.stdin and process.stdout
        process.stdin.write(task["prompt"])
        process.stdin.close()
        diagnostics: list[str] = []
        for line in process.stdout:
            with self.lock:
                if provider == "codex":
                    diagnostics.append(line)
                    if sum(map(len, diagnostics)) > 120_000:
                        diagnostics = ["".join(diagnostics)[-120_000:]]
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        event = {}
                    item = event.get("item") if isinstance(event, dict) else None
                    if (
                        event.get("type") == "item.completed"
                        and isinstance(item, dict)
                        and item.get("type") == "agent_message"
                        and isinstance(item.get("text"), str)
                    ):
                        task["log"] = item["text"].strip()
                        self._persist(task)
                    usage = event.get("usage") if isinstance(event, dict) else None
                    if event.get("type") == "turn.completed" and isinstance(usage, dict):
                        task["usage"] = {
                            "input_tokens": usage.get("input_tokens"),
                            "cached_input_tokens": usage.get("cached_input_tokens"),
                            "output_tokens": usage.get("output_tokens"),
                            "reasoning_output_tokens": usage.get("reasoning_output_tokens"),
                            "model": task.get("model") or "codex",
                        }
                        self._persist(task)
                else:
                    task["log"] = (task["log"] + line)[-120_000:]
                    self._persist(task)
        exit_code = process.wait()
        process.stdout.close()
        if provider == "codex":
            with self.lock:
                raw_output = "".join(diagnostics)[-120_000:]
                task["provider_diagnostics"] = raw_output
                if not task.get("log"):
                    task["log"] = raw_output.strip()
                self._persist(task)
        if provider == "claude" and exit_code == 0:
            with self.lock:
                raw_output = task.get("log", "")[output_start:].strip()
                try:
                    payload = json.loads(raw_output)
                except json.JSONDecodeError:
                    payload = {}
                result = payload.get("result") if isinstance(payload, dict) else None
                if isinstance(result, str) and result.strip():
                    task["log"] = result.strip()
                    task["usage"] = {
                        "cost_usd": payload.get("total_cost_usd"),
                        "duration_ms": payload.get("duration_ms"),
                        "model": next(iter((payload.get("modelUsage") or {}).keys()), "sonnet"),
                    }
                    self._persist(task)
        return exit_code

    def _persist(self, task: dict[str, Any]) -> None:
        clean = public_task(task)
        path = self.tasks_dir / f"{task['id']}.json"
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)


class ThreadingHTTPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


class PanelRequestHandler(http.server.SimpleHTTPRequestHandler):
    data_files: dict[str, Path] = {}
    data_root: Path | None = None
    skill_root: Path | None = None
    task_manager: TaskManager | None = None
    threads_sync_manager: ThreadsSyncManager | None = None
    inspiration_feed_manager: InspirationFeedManager | None = None

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        super().end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/panel/index.html":
            self.send_response(302)
            self.send_header("Location", "/index.html")
            self.end_headers()
        elif parsed.path == "/__data/manifest.json":
            self.send_manifest()
        elif parsed.path == "/__data/tracker.json":
            self.send_data_file("tracker", "application/json; charset=utf-8")
        elif parsed.path.startswith("/__data/text/"):
            self.send_data_file(
                urllib.parse.unquote(parsed.path.removeprefix("/__data/text/")),
                "text/plain; charset=utf-8",
            )
        elif parsed.path == "/__agent/capabilities":
            self.send_json(200, self.task_manager.capabilities() if self.task_manager else {})
        elif parsed.path == "/__agent/tasks":
            query = urllib.parse.parse_qs(parsed.query)
            action = str((query.get("action") or [""])[0]).strip() or None
            try:
                limit = int((query.get("limit") or [MAX_TASKS_RETURNED])[0])
            except (TypeError, ValueError):
                limit = MAX_TASKS_RETURNED
            self.send_json(
                200,
                {"tasks": self.task_manager.list(action=action, limit=limit) if self.task_manager else []},
            )
        elif parsed.path == "/__onboarding/status":
            self.send_onboarding_status()
        elif parsed.path == "/__audience/lenses":
            tracker = self.data_files.get("tracker")
            payload = load_or_build_audience_lenses(tracker, self.data_root or self.skill_root or Path.cwd())
            self.send_json(200, payload)
        elif parsed.path == "/__threads/sync":
            sync_status = self.threads_sync_manager.public_status() if self.threads_sync_manager else {}
            if sync_status.get("status") == "completed" and self.data_root:
                self.data_files.update(resolve_data_files(self.data_root))
            self.send_json(
                200,
                sync_status,
            )
        elif parsed.path == "/__inspiration/status":
            payload = self.inspiration_feed_manager.status() if self.inspiration_feed_manager else {
                "status": "paused",
                "reason": "firehose_not_configured",
            }
            self.send_json(200, payload)
        elif parsed.path == "/__inspiration/live":
            query = urllib.parse.parse_qs(parsed.query)
            keyword = str((query.get("query") or ["AI OR SEO OR Threads"])[0])
            refresh = str((query.get("refresh") or ["0"])[0]) == "1"
            payload = self.inspiration_feed_manager.get(keyword, refresh) if self.inspiration_feed_manager else {}
            self.send_json(200, payload)
        elif parsed.path.startswith("/__agent/tasks/"):
            task_id = parsed.path.removeprefix("/__agent/tasks/").split("/")[0]
            task = self.task_manager.get(task_id) if self.task_manager else None
            self.send_json(200, task) if task else self.send_json(404, {"error": "找不到任務"})
        else:
            super().do_GET()

    def do_POST(self) -> None:
        if not self.trusted_origin():
            self.send_json(403, {"error": "拒絕非本機來源的操作"})
            return
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/__action/rebuild-compiled":
            self.rebuild_compiled()
        elif parsed.path == "/__agent/tasks":
            body = self.read_json_body()
            if body is None:
                return
            try:
                task = self.task_manager.create(
                    str(body.get("action", "")),
                    str(body.get("input", "")),
                    str(body.get("provider") or "") or None,
                    str(body.get("token_mode") or "") or None,
                    str(body.get("model") or "") or None,
                )
                self.send_json(202, task)
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
        elif parsed.path.startswith("/__agent/tasks/") and parsed.path.endswith("/follow-up"):
            body = self.read_json_body()
            if body is None:
                return
            task_id = parsed.path.removeprefix("/__agent/tasks/").removesuffix("/follow-up").strip("/")
            try:
                task = self.task_manager.create_follow_up(task_id, str(body.get("question") or ""))
                self.send_json(202, task)
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
        elif parsed.path == "/__agent/provider":
            body = self.read_json_body()
            if body is None:
                return
            try:
                provider = str(body.get("provider") or "auto")
                if provider not in {"auto", "codex", "claude"}:
                    raise ValueError("目前只接受已驗證的 Agent provider")
                root = self.data_root or self.skill_root or Path.cwd()
                current = load_panel_config(root)
                selected = self.task_manager.set_default_provider(provider)
                updated = {**current, "provider": provider, "updated_at": utc_now()}
                atomic_write_json(panel_config_path(root), updated)
                self.send_json(200, {
                    "provider": provider,
                    "selected_provider": selected,
                    "config": updated,
                    "capabilities": self.task_manager.capabilities(),
                })
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
        elif parsed.path == "/__agent/refresh":
            self.send_json(200, self.task_manager.refresh_providers())
        elif parsed.path == "/__onboarding/config":
            body = self.read_json_body()
            if body is None:
                return
            try:
                self.save_onboarding_config(body)
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
        elif parsed.path == "/__threads/validate":
            body = self.read_json_body()
            if body is None:
                return
            try:
                profile = self.threads_sync_manager.validate_token(str(body.get("token") or ""))
                self.send_json(200, {"ok": True, "profile": profile})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
        elif parsed.path == "/__threads/sync":
            body = self.read_json_body()
            if body is None:
                return
            try:
                job = self.threads_sync_manager.start(
                    str(body.get("token") or ""),
                    str(body.get("app_secret") or ""),
                )
                self.send_json(202, job)
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
        elif parsed.path == "/__audience/lenses":
            body = self.read_json_body()
            if body is None:
                return
            root = self.data_root or self.skill_root or Path.cwd()
            current = load_or_build_audience_lenses(self.data_files.get("tracker"), root)
            try:
                validated = validate_audience_lenses(body, current)
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
                return
            atomic_write_json(audience_lenses_path(root), validated)
            self.send_json(200, validated)
        elif parsed.path == "/__audience/rebuild":
            root = self.data_root or self.skill_root or Path.cwd()
            tracker = self.data_files.get("tracker")
            if not tracker:
                self.send_json(404, {"error": "找不到 tracker"})
                return
            self.send_json(200, load_or_build_audience_lenses(tracker, root, force=True))
        elif parsed.path.startswith("/__agent/tasks/") and parsed.path.endswith("/cancel"):
            task_id = parsed.path.removeprefix("/__agent/tasks/").removesuffix("/cancel").strip("/")
            task = self.task_manager.cancel(task_id) if self.task_manager else None
            self.send_json(200, task) if task else self.send_json(404, {"error": "找不到任務"})
        else:
            self.send_error(404, "Action not found")

    def trusted_origin(self) -> bool:
        host = self.headers.get("Host", "")
        hostname = host.rsplit(":", 1)[0].strip("[]").lower()
        if hostname not in {"127.0.0.1", "localhost", "::1"}:
            return False
        origin = self.headers.get("Origin")
        return not origin or origin in {f"http://{host}", f"https://{host}"}

    def send_onboarding_status(self) -> None:
        root = self.data_root or self.skill_root or Path.cwd()
        config = load_panel_config(root)
        capabilities = self.task_manager.capabilities() if self.task_manager else {}
        tracker = self.data_files.get("tracker")
        audience = load_or_build_audience_lenses(tracker, root)
        self.send_json(200, {
            "config": config,
            "tracker_found": bool(tracker and tracker.exists()),
            "tracker_posts": audience.get("posts_count"),
            "audience_ready": bool(audience.get("lenses")),
            "audience_confidence": audience.get("confidence_level", "Directional"),
            "agent": capabilities,
            "recommended_data_path": "official_api",
            "steps": {
                "agent": bool(capabilities.get("available")),
                "data": bool(tracker and tracker.exists()),
                "audience": bool(audience.get("lenses")),
                "complete": bool(config.get("onboarding_completed")),
            },
        })

    def save_onboarding_config(self, body: dict[str, Any]) -> None:
        root = self.data_root or self.skill_root or Path.cwd()
        current = load_panel_config(root)
        allowed = {
            "onboarding_completed",
            "provider",
            "data_mode",
            "token_mode",
            "account_handle",
        }
        unknown = set(body) - allowed
        if unknown:
            raise ValueError(f"不支援的設定欄位：{', '.join(sorted(unknown))}")
        provider = str(body.get("provider", current["provider"]))
        if provider not in {"auto", "codex", "claude"}:
            raise ValueError("目前只接受已驗證的 Agent provider")
        data_mode = str(body.get("data_mode", current["data_mode"]))
        if data_mode not in {"auto", "official_api", "meta_export", "file_import", "browser"}:
            raise ValueError("不支援的資料連接方式")
        token_mode = str(body.get("token_mode", current["token_mode"]))
        if token_mode not in {"low", "high"}:
            raise ValueError("token_mode 必須是 low 或 high")
        handle = str(body.get("account_handle", current["account_handle"])).strip()
        if len(handle) > 80:
            raise ValueError("Threads 帳號名稱過長")
        updated = {
            **current,
            "onboarding_completed": bool(body.get("onboarding_completed", current["onboarding_completed"])),
            "provider": provider,
            "data_mode": data_mode,
            "token_mode": token_mode,
            "account_handle": handle,
            "updated_at": utc_now(),
        }
        atomic_write_json(panel_config_path(root), updated)
        if self.task_manager:
            self.task_manager.set_default_provider(provider)
        self.send_json(200, updated)

    def read_json_body(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "無效的 Content-Length"})
            return None
        if length <= 0 or length > MAX_REQUEST_BYTES:
            self.send_json(413, {"error": "請求內容過大或為空"})
            return None
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"error": "JSON 格式錯誤"})
            return None
        if not isinstance(payload, dict):
            self.send_json(400, {"error": "JSON 必須是物件"})
            return None
        return payload

    def send_data_file(self, key: str, content_type: str) -> None:
        path = self.data_files.get(key)
        if not path or not path.exists():
            self.send_error(404, "Data file not found")
            return
        payload = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def send_json(self, status: int, data: Any) -> None:
        payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def rebuild_compiled(self) -> None:
        tracker = self.data_files.get("tracker")
        if not tracker or not tracker.exists() or not self.skill_root:
            self.send_json(404, {"ok": False, "error": "找不到 tracker 或 skill root"})
            return
        script = self.skill_root / "scripts" / "build_compiled_memory.py"
        output_dir = tracker.parent / "compiled"
        try:
            completed = subprocess.run(
                [sys.executable, str(script), "--tracker", str(tracker), "--output-dir", str(output_dir)],
                cwd=str(self.skill_root),
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        except subprocess.TimeoutExpired:
            self.send_json(504, {"ok": False, "error": "重建超過 120 秒"})
            return
        if completed.returncode != 0:
            self.send_json(500, {"ok": False, "error": completed.stderr or completed.stdout})
            return
        if self.data_root:
            self.data_files.update(resolve_data_files(self.data_root))
        self.send_json(200, {"ok": True, "output_dir": str(output_dir), "stdout": completed.stdout})

    def send_manifest(self) -> None:
        required = [
            "tracker",
            "brand_voice.md",
            "style_guide.md",
            "posts_by_date.md",
            "posts_by_topic.md",
            "comments.md",
            "next_move_queue.md",
            "account_state.md",
        ]
        files = {}
        for key in required:
            path = self.data_files.get(key)
            files[key] = {
                "found": bool(path and path.exists()),
                "path": str(path) if path else "",
                "bytes": path.stat().st_size if path and path.exists() else 0,
                "updated_at": datetime.fromtimestamp(path.stat().st_mtime).isoformat()
                if path and path.exists()
                else "",
            }
        self.send_json(
            200,
            {
                "data_root": str(self.data_root or ""),
                "files": files,
                "found_count": sum(1 for item in files.values() if item["found"]),
                "required_count": len(required),
                "server_time": utc_now(),
            },
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the AK Threads Booster SaaS panel.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host. Default: 127.0.0.1")
    parser.add_argument("--port", type=int, default=8765, help="Preferred port. Default: 8765")
    parser.add_argument("--root", help="Workspace root containing panel/index.html")
    parser.add_argument("--data-root", help="User data root containing tracker and companion files")
    parser.add_argument("--agent-cli", default="auto", choices=("auto", "codex", "claude"), help="Default Agent CLI")
    parser.add_argument("--open", action="store_true", help="Open the panel in the default browser")
    args = parser.parse_args()
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Agent task dispatch is local-only. Bind to 127.0.0.1, localhost, or ::1.")

    root = find_root(args.root)
    data_root = pick_data_root(root, args.data_root)
    data_files = resolve_data_files(data_root)
    port = find_port(args.host, args.port)
    task_manager = TaskManager(root, data_root, args.agent_cli)
    threads_sync_manager = ThreadsSyncManager(root, data_root)
    inspiration_feed_manager = InspirationFeedManager()
    handler_class = type(
        "BoundPanelRequestHandler",
        (PanelRequestHandler,),
        {
            "data_files": data_files,
            "data_root": data_root,
            "skill_root": root,
            "task_manager": task_manager,
            "threads_sync_manager": threads_sync_manager,
            "inspiration_feed_manager": inspiration_feed_manager,
        },
    )
    handler = functools.partial(handler_class, directory=str(root / "panel"))

    with ThreadingHTTPServer((args.host, port), handler) as server:
        url = f"http://{args.host}:{port}/index.html"
        print(f"AK Threads Booster panel: {url}", flush=True)
        print(f"Data root: {data_root}", flush=True)
        active_provider = task_manager.providers.get(task_manager.default_provider, {})
        print(
            f"Agent CLI: {task_manager.default_provider} "
            f"({active_provider.get('executable') or 'not found'})",
            flush=True,
        )
        print("Press Ctrl+C to stop.", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
