import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("panel_server", ROOT / "scripts" / "panel_server.py")
panel_server = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(panel_server)


class PanelUiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "panel" / "index.html").read_text(encoding="utf-8")
        cls.js = (ROOT / "panel" / "app.js").read_text(encoding="utf-8")

    def test_studio_exposes_both_token_modes_and_low_cache_refresh(self):
        self.assertIn('data-token-mode="low"', self.html)
        self.assertIn('data-token-mode="high"', self.html)
        self.assertIn('id="refreshTokenCache"', self.html)
        self.assertIn("async function refreshTokenCache()", self.js)
        self.assertIn('fetchJson("/__action/rebuild-compiled"', self.js)

    def test_all_user_facing_agent_submissions_freeze_token_mode(self):
        self.assertGreaterEqual(self.js.count("token_mode: state.tokenMode"), 3)
        self.assertIn('onboarding.config?.token_mode === "high"', self.js)

    def test_agent_results_use_escaped_markdown_renderer(self):
        self.assertIn("function renderMarkdown(value)", self.js)
        self.assertIn("let safe = escapeHtml(value)", self.js)
        self.assertIn('class="task-log markdown-output"', self.js)
        self.assertIn("audienceResultCopy.innerHTML = renderMarkdown", self.js)
        self.assertNotIn('<pre class="task-log">', self.js)

    def test_task_polling_preserves_result_scroll_position(self):
        self.assertIn('el.taskDetail.dataset.taskSignature === taskSignature', self.js)
        self.assertIn('previousLog.scrollHeight - previousLog.clientHeight - previousLog.scrollTop <= 24', self.js)
        self.assertIn('nextLog.scrollTop = wasFollowingLatest ? nextLog.scrollHeight : previousScrollTop', self.js)

    def test_studio_exposes_provider_models_and_sends_selected_model(self):
        self.assertIn('id="modelSelect"', self.html)
        self.assertIn('id="audienceModelSelect"', self.html)
        self.assertGreaterEqual(self.js.count("model: state."), 3)
        self.assertIn("provider.default_model || models[0].id", self.js)

    def test_completed_results_expose_continuation_composer(self):
        self.assertIn('id="followUpInput"', self.js)
        self.assertIn('async function submitFollowUp(parentTaskId, surface = "task")', self.js)
        self.assertIn("/follow-up`,", self.js)
        self.assertIn("接續討論這個結果", self.js)

    def test_audience_results_expose_continuation_and_small_quality_of_life_controls(self):
        for marker in (
            'id="audienceFollowUp"',
            'id="audienceFollowUpInput"',
            'id="copyAudienceResult"',
            'id="audienceUsage"',
        ):
            self.assertIn(marker, self.html)
        self.assertIn('submitFollowUp(state.audienceTaskId, "audience")', self.js)
        self.assertIn("followUpDraftKey", self.js)
        self.assertIn("copyTaskResult", self.js)
        self.assertIn("taskUsageHtml", self.js)
        self.assertIn("event.ctrlKey || event.metaKey", self.js)

    def test_greeting_uses_config_then_tracker_then_creator_fallback(self):
        self.assertIn('id="greetingName">創作者</span>', self.html)
        self.assertIn('id="accountHandle"', self.html)
        self.assertIn("function preferredAccountName()", self.js)
        configured_index = self.js.index("state.onboarding?.config?.account_handle")
        tracker_index = self.js.index("state.tracker?.account?.handle", configured_index)
        fallback_index = self.js.index('return trackerHandle || "創作者"', tracker_index)
        self.assertLess(configured_index, tracker_index)
        self.assertLess(tracker_index, fallback_index)
        self.assertIn("account_handle: accountHandle", self.js)

    def test_every_workspace_ends_with_author_seo_promo(self):
        self.assertTrue((ROOT / "panel" / "assets" / "akseo-labs-logo.svg").exists())
        self.assertEqual(self.html.count('class="author-promo"'), 1)
        self.assertIn('data-official-attribution="akseo-labs-v1"', self.html)
        self.assertIn('src="./assets/akseo-labs-logo.svg"', self.html)
        self.assertIn("AK THREADS OS · OFFICIAL CREATOR", self.html)
        self.assertIn("這套工具由 AK 製作", self.html)
        self.assertIn('href="https://akseolabs.com/services"', self.html)
        self.assertIn('href="https://akseolabs.com/about"', self.html)
        self.assertLess(self.html.index('id="settings"'), self.html.index('class="author-promo"'))
        self.assertLess(self.html.index('class="author-promo"'), self.html.index("</main>"))
        self.assertIn("function verifyOfficialAttribution()", self.js)
        self.assertIn("非官方修改版。核心功能仍可正常使用", self.js)


class PanelTaskManagerTests(unittest.TestCase):
    def make_manager(self):
        temp = tempfile.TemporaryDirectory()
        data_root = Path(temp.name)
        with mock.patch.object(panel_server.shutil, "which", return_value=r"C:\tools\codex.cmd"):
            manager = panel_server.TaskManager(ROOT, data_root, "codex")
        self.addCleanup(temp.cleanup)
        return manager

    def test_action_catalog_is_allowlisted_and_read_only(self):
        self.assertEqual(set(panel_server.ACTION_CATALOG), {"translate", "topics", "draft", "analyze", "predict", "audience", "review"})
        self.assertTrue(all(not item["writes_data"] for item in panel_server.ACTION_CATALOG.values()))
        self.assertNotIn("translate", self.make_manager().capabilities()["actions"])

    def test_command_uses_stdin_and_read_only_sandbox(self):
        manager = self.make_manager()
        command = manager._command()
        self.assertEqual(command[0], r"C:\tools\codex.cmd")
        self.assertIn("read-only", command)
        self.assertEqual(command[command.index("--ask-for-approval") + 1], "never")
        self.assertEqual(command[-1], "-")
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", command)
        self.assertEqual(command[command.index("-C") + 1], str(ROOT))
        self.assertEqual(command[command.index("--add-dir") + 1], str(manager.data_root))
        self.assertIn("--json", command)

    def test_user_input_is_not_in_process_arguments(self):
        manager = self.make_manager()
        secret_like_input = "hello && Remove-Item important.txt"
        prompt = manager._build_prompt("analyze", secret_like_input)
        self.assertIn(secret_like_input, prompt)
        self.assertNotIn(secret_like_input, manager._command())
        self.assertIn("不要修改", prompt)

    def test_token_mode_is_fixed_per_task_and_changes_prompt_contract(self):
        manager = self.make_manager()
        manager.pending.put = mock.Mock()
        low = manager.create("topics", "", token_mode="low")
        high = manager.create("topics", "", token_mode="high")
        self.assertEqual(low["token_mode"], "low")
        self.assertEqual(high["token_mode"], "high")
        self.assertIn("compiled-first", manager.tasks[low["id"]]["prompt"])
        self.assertIn("輸出 brief", manager.tasks[low["id"]]["prompt"])
        self.assertIn("不要依賴 compiled 快取", manager.tasks[high["id"]]["prompt"])
        self.assertIn("輸出 full", manager.tasks[high["id"]]["prompt"])

    def test_unknown_token_mode_is_rejected(self):
        manager = self.make_manager()
        with self.assertRaisesRegex(ValueError, "low 或 high"):
            manager.create("topics", "", token_mode="turbo")

    def test_model_is_fixed_per_task_and_passed_as_cli_argument(self):
        manager = self.make_manager()
        manager.pending.put = mock.Mock()
        model = manager.providers["codex"]["default_model"]
        task = manager.create("topics", "", provider="codex", model=model)
        self.assertEqual(task["model"], model)
        command = manager._command("codex", model)
        self.assertEqual(command[command.index("--model") + 1], model)

    def test_unknown_model_is_rejected(self):
        manager = self.make_manager()
        with self.assertRaisesRegex(ValueError, "可用清單"):
            manager.create("topics", "", provider="codex", model="unlimited-expensive-model")

    def test_codex_model_catalog_prefers_affordable_local_model(self):
        payload = {"models": [
            {"slug": "frontier", "display_name": "Frontier", "description": "Latest frontier model", "visibility": "list"},
            {"slug": "daily-luna", "display_name": "Daily", "description": "Fast and affordable", "visibility": "list"},
        ]}
        with mock.patch.object(panel_server, "load_json_file", return_value=payload):
            models, default_model = panel_server.agent_model_catalog("codex")
        self.assertEqual(default_model, "daily-luna")
        self.assertEqual(models[1]["tier"], "economy")

    def test_follow_up_inherits_runtime_and_keeps_conversation_context(self):
        manager = self.make_manager()
        manager.pending.put = mock.Mock()
        parent = manager.create("analyze", "原始貼文", provider="codex", token_mode="low")
        manager.tasks[parent["id"]].update({"status": "completed", "log": "上一輪分析結果"})
        follow_up = manager.create_follow_up(parent["id"], "那最重要的一段要怎麼改？")
        stored = manager.tasks[follow_up["id"]]
        self.assertEqual(stored["parent_task_id"], parent["id"])
        self.assertEqual(stored["conversation_root_id"], parent["id"])
        self.assertEqual(stored["provider"], parent["provider"])
        self.assertEqual(stored["model"], parent["model"])
        self.assertEqual(stored["token_mode"], "low")
        self.assertIn("上一輪分析結果", stored["prompt"])
        self.assertIn("那最重要的一段要怎麼改", stored["prompt"])
        self.assertIn("不要從頭重跑", stored["prompt"])

    def test_follow_up_requires_a_completed_result(self):
        manager = self.make_manager()
        manager.pending.put = mock.Mock()
        parent = manager.create("topics", "")
        with self.assertRaisesRegex(ValueError, "任務完成"):
            manager.create_follow_up(parent["id"], "繼續說明")

    def test_audience_prompt_has_real_validation_contract(self):
        manager = self.make_manager()
        prompt = manager._build_prompt("audience", "草稿內容")
        for marker in ("STOP", "KEEP", "TRUST", "PASS-ON", "不可捏造人物或留言"):
            self.assertIn(marker, prompt)

    def test_translation_prompt_requires_strict_traditional_chinese_json(self):
        manager = self.make_manager()
        prompt = manager._build_prompt("translate", '[{"id":"x","title":"AI search is changing"}]')
        self.assertIn("台灣繁體中文", prompt)
        self.assertIn("只輸出合法 JSON", prompt)
        self.assertIn('"title_zh"', prompt)
        self.assertNotIn("AK-Threads-Booster 的 /translate 流程", prompt)

    def test_global_provider_switch_applies_immediately(self):
        manager = self.make_manager()
        selected = manager.set_default_provider("claude")
        self.assertEqual(selected, "claude")
        self.assertEqual(manager.capabilities()["default_provider"], "claude")

    def test_unsafe_provider_has_no_generic_codex_adapter(self):
        manager = self.make_manager()
        with self.assertRaisesRegex(ValueError, "尚未有通過唯讀驗證"):
            manager._command("opencode")

    def test_audience_task_keeps_history_evidence(self):
        manager = self.make_manager()
        manager.pending.put = mock.Mock()
        task = manager.create("audience", "這是一篇待驗證草稿")
        stored = manager.get(task["id"])
        self.assertEqual(stored["action"], "audience")
        self.assertTrue(stored["input_hash"])
        self.assertIn("待驗證草稿", stored["input_preview"])
        self.assertEqual(manager.list(action="audience")[0]["id"], task["id"])

    def test_claude_adapter_uses_read_only_tool_allowlist(self):
        manager = self.make_manager()
        command = manager._command("claude")
        self.assertIn("--print", command)
        self.assertIn("--tools", command)
        self.assertEqual(command[command.index("--tools") + 1], "Read,Glob,Grep")
        self.assertNotIn("Bash", command)
        self.assertNotIn("Write", command)
        self.assertNotIn("Edit", command)
        self.assertEqual(command[command.index("--model") + 1], "haiku")

    def test_claude_json_is_reduced_to_user_result(self):
        manager = self.make_manager()
        payload = json.dumps({
            "result": "精簡結果",
            "total_cost_usd": 0.01,
            "duration_ms": 123,
            "modelUsage": {"claude-sonnet": {}},
        }, ensure_ascii=False)
        manager._command = lambda provider=None, model=None: [
            sys.executable,
            "-c",
            f"print({payload!r})",
        ]
        task = {"log": "", "prompt": "test", "id": "parse-result"}
        exit_code = manager._run_provider(task, "claude")
        self.assertEqual(exit_code, 0)
        self.assertEqual(task["log"], "精簡結果")
        self.assertEqual(task["usage"]["model"], "claude-sonnet")

    def test_codex_jsonl_is_reduced_to_final_result_and_usage(self):
        manager = self.make_manager()
        events = [
            {"type": "thread.started", "thread_id": "test"},
            {
                "type": "item.completed",
                "item": {"type": "agent_message", "text": "乾淨的使用者結果"},
            },
            {
                "type": "turn.completed",
                "usage": {
                    "input_tokens": 120,
                    "cached_input_tokens": 20,
                    "output_tokens": 30,
                    "reasoning_output_tokens": 10,
                },
            },
        ]
        script = ";".join(f"print({json.dumps(event, ensure_ascii=False)!r})" for event in events)
        manager._command = lambda provider=None, model=None: [sys.executable, "-c", script]
        task = {"log": "", "prompt": "test", "id": "parse-codex-result"}
        exit_code = manager._run_provider(task, "codex")
        self.assertEqual(exit_code, 0)
        self.assertEqual(task["log"], "乾淨的使用者結果")
        self.assertEqual(task["usage"]["input_tokens"], 120)
        self.assertNotIn("provider_diagnostics", panel_server.public_task(task))

    def test_legacy_codex_log_is_reduced_to_repeated_final_answer(self):
        raw = "diagnostics\ncodex\nfirst copy\n\ntokens used\n99,936\n乾淨結果\n第二行\n"
        result, tokens = panel_server.reduce_legacy_codex_log(raw)
        self.assertEqual(result, "乾淨結果\n第二行")
        self.assertEqual(tokens, 99936)

    def test_required_input_and_unknown_action_are_rejected(self):
        manager = self.make_manager()
        with self.assertRaisesRegex(ValueError, "需要先提供內容"):
            manager.create("draft", "")
        with self.assertRaisesRegex(ValueError, "不支援"):
            manager.create("shell", "dir")

    def test_public_task_hides_prompt_and_process(self):
        task = {
            "id": "1",
            "prompt": "private",
            "process": object(),
            "provider_diagnostics": "internal",
            "status": "queued",
        }
        clean = panel_server.public_task(task)
        self.assertEqual(clean, {"id": "1", "status": "queued"})

    def test_task_lifecycle_completes_and_persists_log(self):
        manager = self.make_manager()
        manager._command = lambda provider=None, model=None: [sys.executable, "-c", "print('fake agent result')"]
        task = manager.create("topics", "")
        deadline = time.time() + 3
        current = manager.get(task["id"])
        while current["status"] in {"queued", "running"} and time.time() < deadline:
            time.sleep(0.02)
            current = manager.get(task["id"])
        self.assertEqual(current["status"], "completed")
        self.assertEqual(current["exit_code"], 0)
        self.assertIn("fake agent result", current["log"])
        self.assertTrue((manager.tasks_dir / f"{task['id']}.json").exists())

    def test_running_task_cancels_immediately_and_preserves_cancelled_state(self):
        manager = self.make_manager()
        manager._command = lambda provider=None, model=None: [
            sys.executable,
            "-c",
            "import time; time.sleep(30)",
        ]
        task = manager.create("topics", "")
        deadline = time.time() + 3
        while time.time() < deadline:
            with manager.lock:
                process = manager.tasks[task["id"]].get("process")
            if process is not None:
                break
            time.sleep(0.02)
        self.assertIsNotNone(process)

        started = time.perf_counter()
        cancelled = manager.cancel(task["id"])
        elapsed = time.perf_counter() - started
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertLess(elapsed, 0.5)

        deadline = time.time() + 5
        while time.time() < deadline:
            current = manager.get(task["id"])
            if current.get("cancel_cleanup"):
                break
            time.sleep(0.02)
        self.assertEqual(current["status"], "cancelled")
        self.assertTrue(current["cancel_cleanup"]["tree_terminated"])
        self.assertIsNotNone(process.poll())

    def test_incompatible_codex_falls_back_to_claude(self):
        manager = self.make_manager()
        calls = []

        def fake_run(task, provider):
            calls.append(provider)
            if provider == "codex":
                task["log"] = "The 'model' model requires a newer version of Codex"
                return 1
            task["log"] += "\nclaude result"
            return 0

        manager._run_provider = fake_run
        task = manager.create("topics", "")
        deadline = time.time() + 3
        current = manager.get(task["id"])
        while current["status"] in {"queued", "running"} and time.time() < deadline:
            time.sleep(0.02)
            current = manager.get(task["id"])
        self.assertEqual(calls, ["codex", "claude"])
        self.assertEqual(current["status"], "completed")
        self.assertEqual(current["provider"], "claude")
        self.assertEqual(current["fallback_from"], "codex")

    def test_restart_restores_history_and_marks_interrupted_task(self):
        with tempfile.TemporaryDirectory() as temp_name:
            data_root = Path(temp_name)
            tasks_dir = data_root / ".ak-panel" / "tasks"
            tasks_dir.mkdir(parents=True)
            (tasks_dir / "old-task.json").write_text(json.dumps({
                "id": "old-task",
                "status": "running",
                "created_at": "2026-07-30T00:00:00+00:00",
                "summary": "Agent 正在處理",
            }), encoding="utf-8")
            with mock.patch.object(panel_server.shutil, "which", return_value=r"C:\tools\codex.cmd"):
                manager = panel_server.TaskManager(ROOT, data_root, "codex")
            restored = manager.get("old-task")
            self.assertEqual(restored["status"], "failed")
            self.assertIn("重啟", restored["summary"])

    def test_matching_cli_version_restores_unhealthy_provider_state(self):
        with tempfile.TemporaryDirectory() as temp_name:
            data_root = Path(temp_name)
            health_path = data_root / ".ak-panel" / "provider_health.json"
            health_path.parent.mkdir(parents=True)
            health_path.write_text(json.dumps({
                "codex": {"status": "runtime_incompatible", "version": "codex-cli 0.133.0"},
            }), encoding="utf-8")
            version_result = mock.Mock(stdout="codex-cli 0.133.0\n", stderr="", returncode=0)
            with (
                mock.patch.object(panel_server.shutil, "which", return_value=r"C:\tools\agent.cmd"),
                mock.patch.object(panel_server.subprocess, "run", return_value=version_result),
            ):
                manager = panel_server.TaskManager(ROOT, data_root, "auto")
            self.assertFalse(manager.providers["codex"]["available"])
            self.assertEqual(manager.default_provider, "claude")


class InspirationFeedTests(unittest.TestCase):
    def test_firehose_concept_filter_rejects_template_and_incidental_mentions(self):
        self.assertFalse(panel_server.firehose_concept_evidence(
            "ak-ai-agent-concept-v1",
            "Animal Rescue Google Ads Management in Henrietta, TX",
            "AI Agent",
        )[0])
        self.assertFalse(panel_server.firehose_concept_evidence(
            "ak-seo-concept-v1",
            "Fabio DeMelo: Who He Is",
            "I run products spanning SEO and search visibility, workforce tracking, and commodities.",
        )[0])
        self.assertFalse(panel_server.firehose_concept_evidence(
            "ak-seo-concept-v1",
            "高雄大寮貓披衣菌疫苗推薦",
            "高熱度搜尋排名",
        )[0])
        self.assertFalse(panel_server.firehose_concept_evidence(
            "ak-ai-agent-concept-v1",
            "[Remote] Senior Software Engineer - Agentic AI Framework",
            "Build agentic AI code, tool workflows, orchestration, memory, and production deployment for enterprise customers.",
            "https://example.com/jobs/123",
        )[0])
        self.assertFalse(panel_server.firehose_concept_evidence(
            "ak-seo-concept-v1",
            "Criminal Defense Lawyer SEO Services",
            "Lesser Media provides technical SEO, keyword ranking and organic traffic services. Book a free strategy call at our contact page or call [(352) 555-0123].",
        )[0])

    def test_firehose_concept_filter_accepts_substantive_ai_agent_and_seo(self):
        self.assertTrue(panel_server.firehose_concept_evidence(
            "ak-ai-agent-concept-v1",
            "Building reliable AI agents",
            "This AI agent framework uses tool calling, planning, memory, and human in the loop safety checks before deployment.",
        )[0])
        self.assertTrue(panel_server.firehose_concept_evidence(
            "ak-seo-concept-v1",
            "Technical SEO after a core update",
            "A technical SEO audit should inspect Googlebot crawling, canonical tags, indexing, internal linking, and structured data before ranking changes are attributed to content.",
        )[0])

    def test_google_trends_parser_keeps_search_and_news_context(self):
        payload = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss xmlns:ht="https://trends.google.com/trending/rss"><channel><item>
        <title>AI tools</title><ht:approx_traffic>10K+</ht:approx_traffic>
        <pubDate>Thu, 30 Jul 2026 10:20:00 -0700</pubDate>
        <ht:news_item><ht:news_item_title>AI story</ht:news_item_title>
        <ht:news_item_url>https://example.com/story</ht:news_item_url>
        <ht:news_item_source>Example</ht:news_item_source></ht:news_item>
        </item></channel></rss>"""
        items = panel_server.parse_google_trends(payload)
        self.assertEqual(items[0]["title"], "AI tools")
        self.assertEqual(items[0]["signal"], "10K+")
        self.assertEqual(items[0]["url"], "https://example.com/story")

    def test_google_news_parser_keeps_source(self):
        payload = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss><channel><item><title>SEO update - Example</title>
        <link>https://news.google.com/story</link><pubDate>Thu</pubDate>
        <source>Example News</source></item></channel></rss>"""
        items = panel_server.parse_google_news(payload)
        self.assertEqual(items[0]["context"], "Example News")
        self.assertEqual(items[0]["source_kind"], "news")

    def test_bing_news_parser_uses_distinct_source_label(self):
        payload = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss><channel><item><title>Threads creator update</title>
        <link>https://example.com/threads</link><pubDate>Thu</pubDate></item></channel></rss>"""
        items = panel_server.parse_news_rss(payload, "Bing News")
        self.assertEqual(items[0]["source"], "Bing News")
        self.assertEqual(items[0]["context"], "Bing News")

    def test_reddit_parser_keeps_public_discussion_context(self):
        payload = b"""<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <title>Threads algorithm changes creator reach</title>
        <link href="https://www.reddit.com/r/socialmedia/comments/abc/topic/" />
        <published>2026-07-31T01:00:00Z</published>
        <author><name>/u/maker</name></author></entry></feed>"""
        items = panel_server.parse_reddit(payload)
        self.assertEqual(items[0]["source"], "Reddit")
        self.assertEqual(items[0]["source_kind"], "social")
        self.assertEqual(items[0]["context"], "/u/maker")

    def test_reddit_fetch_uses_one_compound_request(self):
        payload = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <title>Threads algorithm changes creator reach</title>
        <link href="https://reddit.com/r/socialmedia/1" /></entry></feed>"""
        profiles = [
            {"topic": "SEO演算法與Google更新", "kind": "seo_update"},
            {"topic": "Threads演算法與經營", "kind": "social"},
        ]
        with mock.patch.object(panel_server, "fetch_public_feed", return_value=payload) as fetch:
            items = panel_server.fetch_reddit_topic_posts(profiles)
        self.assertEqual(fetch.call_count, 1)
        self.assertIn("%22Google+update+SEO%22", fetch.call_args.args[0])
        self.assertEqual(len(items), 1)

    def test_hacker_news_search_parser_keeps_engagement(self):
        payload = json.dumps({"hits": [{
            "objectID": "42",
            "title": "Open source AI agent workflow",
            "points": 88,
            "num_comments": 31,
            "created_at": "2026-07-31T01:00:00Z",
            "url": "https://example.com/agent",
        }]}).encode()
        items = panel_server.parse_hacker_news_search(payload)
        self.assertEqual(items[0]["signal"], "88 分 · 31 回覆")
        self.assertEqual(items[0]["engagement_total"], 150)

    def test_hacker_news_parser_uses_allowlisted_item_fetches(self):
        def fake_fetch(url):
            self.assertTrue(url.startswith("https://hacker-news.firebaseio.com/v0/item/"))
            return json.dumps({
                "id": 42,
                "type": "story",
                "title": "Open source agent",
                "score": 88,
                "descendants": 31,
                "time": 123,
                "url": "https://example.com/agent",
            }).encode()

        items = panel_server.parse_hacker_news(b"[42]", fetcher=fake_fetch)
        self.assertEqual(items[0]["signal"], "88 分 · 31 回覆")
        self.assertEqual(items[0]["source_kind"], "community")

    def test_social_parsers_keep_engagement_and_clean_html(self):
        bluesky = json.dumps({
            "posts": [{
                "uri": "at://did:plc:test/app.bsky.feed.post/abc",
                "record": {"text": "GPT model workflow", "createdAt": "2026-07-30T10:00:00Z"},
                "author": {"handle": "maker.bsky.social"},
                "likeCount": 8,
                "repostCount": 3,
                "replyCount": 2,
            }]
        }).encode()
        mastodon = json.dumps([{
            "url": "https://mastodon.social/@maker/1",
            "content": "<p>Claude <strong>AI tool</strong> workflow</p>",
            "account": {"acct": "maker"},
            "favourites_count": 9,
            "reblogs_count": 4,
            "replies_count": 3,
            "created_at": "2026-07-30T11:00:00Z",
        }]).encode()
        bluesky_items = panel_server.parse_bluesky(bluesky)
        mastodon_items = panel_server.parse_mastodon(mastodon)
        self.assertEqual(bluesky_items[0]["engagement_total"], 18)
        self.assertEqual(bluesky_items[0]["source_kind"], "social")
        self.assertEqual(mastodon_items[0]["title"], "Claude AI tool workflow")
        self.assertEqual(mastodon_items[0]["engagement_total"], 23)

    def test_strict_topic_relevance_rejects_generic_ai_and_meta_mentions(self):
        profiles = [
            {"topic": "AI工具與模型", "kind": "ai_tools"},
            {"topic": "Threads演算法與經營", "kind": "social"},
        ]
        self.assertEqual(
            panel_server.topic_relevance({"title": "AI investment reaches a new high"}, profiles)["score"],
            0,
        )
        self.assertEqual(
            panel_server.topic_relevance({"title": "Meta quarterly earnings beat forecasts"}, profiles)["score"],
            0,
        )
        self.assertEqual(
            panel_server.topic_relevance({"title": "OpenAI executives ask governments for new regulation"}, profiles)["score"],
            0,
        )
        self.assertEqual(
            panel_server.topic_relevance({"title": "Opened Threads after dark"}, profiles)["score"],
            0,
        )
        self.assertEqual(
            panel_server.topic_relevance({"title": "I asked this same question on Threads"}, profiles)["score"],
            0,
        )
        self.assertEqual(
            panel_server.topic_relevance({"title": "Political allies control mainstream media and social media algorithms"}, profiles)["score"],
            0,
        )
        self.assertEqual(
            panel_server.topic_relevance({
                "title": "Ronaldo likes an Instagram video as Argentina reach the final",
            }, profiles)["score"],
            0,
        )
        self.assertEqual(
            panel_server.topic_relevance({
                "title": "Mythos attack on a cryptographic algorithm candidate",
                "description": "國際科技社群正在討論",
                "context": "Hacker News 題材搜尋",
            }, [{"topic": "SEO演算法與Google更新", "kind": "seo_update"}])["score"],
            0,
        )
        self.assertGreaterEqual(
            panel_server.topic_relevance({"title": "Claude launches a new AI agent workflow"}, profiles)["score"],
            90,
        )
        self.assertGreaterEqual(
            panel_server.topic_relevance({"title": "Threads algorithm changes creator reach"}, profiles)["score"],
            90,
        )

    def test_rank_topic_candidates_deduplicates_near_identical_titles(self):
        profiles = [{"topic": "AI工具與模型", "kind": "ai_tools"}]
        items = [
            {"id": "a", "title": "OpenAI launches GPT model for agents", "engagement_total": 5},
            {"id": "b", "title": "OpenAI launches GPT model for agents today", "engagement_total": 50},
        ]
        ranked = panel_server.rank_topic_candidates(items, profiles)
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0]["matched_topics"], ["AI工具與模型"])

    def test_bluesky_topic_fetch_keeps_partial_success(self):
        payload = json.dumps({"posts": [{
            "uri": "at://did:plc:test/app.bsky.feed.post/abc",
            "record": {"text": "Threads algorithm changes creator reach"},
            "author": {"handle": "maker.bsky.social"},
        }]}).encode()

        def partial_fetch(url, timeout=15):
            if "Instagram" in url:
                raise OSError("temporary source rejection")
            return payload

        profiles = [{"topic": "Threads演算法與經營", "kind": "social"}]
        with mock.patch.object(panel_server, "fetch_public_feed", side_effect=partial_fetch):
            items = panel_server.fetch_bluesky_topic_posts(profiles)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "Bluesky")

    def test_topic_lock_expands_account_domains_and_rejects_irrelevant_items(self):
        profile = panel_server.topic_lock_profile(
            "AI與GEO｜SEO演算法與Google更新｜黑帽SEO與灰帽策略｜Threads演算法與經營"
        )
        self.assertIn("gpt", profile["match_terms"])
        self.assertIn("pbn", profile["match_terms"])
        self.assertIn("threads", profile["match_terms"])
        self.assertTrue(panel_server.matches_topic_lock(
            {"title": "OpenAI launches a new GPT model"},
            profile["match_terms"],
        ))
        self.assertFalse(panel_server.matches_topic_lock(
            {"title": "台灣東部地震速報", "description": "規模 5.2"},
            profile["match_terms"],
        ))

    def test_live_feed_cache_avoids_repeated_network_fetches(self):
        trends = b"""<rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
        <item><title>GPT AI Tool Trend</title><ht:approx_traffic>1K+</ht:approx_traffic></item>
        </channel></rss>"""
        news = b"""<rss><channel><item><title>Claude AI Tool News</title><link>https://example.com</link></item></channel></rss>"""
        reddit = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <title>GPT AI agent workflow</title><link href="https://reddit.com/r/ai/1" />
        </entry></feed>"""
        hn_search = json.dumps({"hits": [{
            "objectID": "42", "title": "GPT AI tool on HN", "points": 2,
        }]}).encode()
        bluesky = json.dumps({"posts": [{
            "uri": "at://did:plc:test/app.bsky.feed.post/abc",
            "record": {"text": "GPT AI agent workflow"},
            "author": {"handle": "maker.bsky.social"},
            "likeCount": 2,
        }]}).encode()
        mastodon = json.dumps([{
            "url": "https://mastodon.social/@maker/1",
            "content": "<p>Claude AI tool workflow</p>",
            "account": {"acct": "maker"},
            "favourites_count": 2,
        }]).encode()
        calls = []

        def fake_public_feed(url, timeout=15):
            calls.append(url)
            if "trends.google.com" in url:
                return trends
            if "news.google.com" in url:
                return news
            if "bing.com" in url:
                return news
            if "reddit.com" in url:
                return reddit
            if "hn.algolia.com" in url:
                return hn_search
            if "api.bsky.app" in url:
                return bluesky
            if "mastodon.social" in url:
                return mastodon
            raise AssertionError(f"unexpected URL: {url}")

        manager = panel_server.InspirationFeedManager()
        with mock.patch.object(panel_server, "fetch_public_feed", side_effect=fake_public_feed):
            first = manager.get_keyless_research("AI工具與模型")
            first_call_count = len(calls)
            second = manager.get_keyless_research("AI工具與模型")
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(len(calls), first_call_count)
        self.assertEqual(len(first["sources"]), 7)
        self.assertEqual(sum(len(source["items"]) for source in first["sources"]), 7)

    def test_live_feed_is_paused_without_firehose(self):
        with mock.patch.dict(os.environ, {"FIREHOSE_MGMT_KEY": ""}):
            manager = panel_server.InspirationFeedManager()
            with mock.patch.object(panel_server, "fetch_public_feed") as fetch:
                payload = manager.get("AI與SEO")
        self.assertEqual(payload["status"], "paused")
        self.assertEqual(payload["reason"], "firehose_not_configured")
        self.assertEqual(payload["sources"], [])
        fetch.assert_not_called()

    def test_ready_firehose_does_not_open_stream_without_user_refresh(self):
        manager = panel_server.InspirationFeedManager()
        ready = {"status": "ready", "reason": "firehose_connected"}
        with mock.patch.object(manager, "status", return_value=ready), \
             mock.patch.object(manager, "_read_firehose_stream") as stream:
            payload = manager.get("AI Agent｜SEO", refresh=False)
        self.assertEqual(payload["reason"], "awaiting_user_refresh")
        self.assertEqual(payload["sources"], [])
        stream.assert_not_called()


if __name__ == "__main__":
    unittest.main()
