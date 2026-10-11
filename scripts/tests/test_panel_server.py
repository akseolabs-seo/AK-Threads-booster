import http.client
import json
import os
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from panel_app import server as S  # noqa: E402
from panel_app.data import DataStore, normalize_post  # noqa: E402
from panel_app.sync import merge_trackers  # noqa: E402
import _voice_fixture as fx  # noqa: E402

SECRET = "TKN-9f3a1c77-do-not-persist-0001"

FAKE_AGENT = textwrap.dedent('''
    import sys
    prompt = sys.stdin.buffer.read().decode("utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("草稿：說真的，這件事我不想再解釋了。")
''')

FAKE_FETCH = textwrap.dedent('''
    import argparse, json, os, sys
    p = argparse.ArgumentParser(); p.add_argument("--output"); a = p.parse_args()
    tok = os.environ.get("THREADS_ACCESS_TOKEN", "")
    print("token seen by child:", tok)            # the server must scrub this from anything it keeps
    if os.environ.get("FAKE_FETCH_FAIL"):
        print("boom " + tok); sys.exit(1)
    posts = [{"id": "syn000", "text": "refreshed text", "created_at": "2026-01-01T00:00:00+00:00",
              "metrics": {"views": 9999, "likes": 77}},
             {"id": "brandnew1", "text": "a brand new post", "created_at": "2026-10-01T00:00:00+00:00",
              "metrics": {"views": 10, "likes": 1}}]
    json.dump({"account": {"handle": "@syn"}, "posts": posts}, open(a.output, "w", encoding="utf-8"))
''')


class Srv:
    """A real server on an ephemeral loopback port with its own temp data root."""

    def __init__(self, with_tracker=True, shape="dict", **kw):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        if with_tracker:
            self.tracker = fx.write_tracker(self.root, fx.make_posts(30), shape)
        (self.root / "fake_agent.py").write_text(FAKE_AGENT, encoding="utf-8")
        (self.root / "fake_fetch.py").write_text(FAKE_FETCH, encoding="utf-8")
        self.server, self.port = S.make_server(self.root, 0, fetch_script=self.root / "fake_fetch.py", **kw)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def req(self, method, path, body=None, headers=None, raw_headers=False, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        h = {} if raw_headers else {"x-akb-panel": "1", "content-type": "application/json"}
        h.update(headers or {})
        if host is not None:
            h["Host"] = host
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode("utf-8"))
        conn.request(method, path, body=data, headers=h)
        r = conn.getresponse()
        raw = r.read()
        conn.close()
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = raw
        return r.status, payload, r

    def get(self, path):
        return self.req("GET", path)

    def close(self):
        self.server.shutdown()
        self.server.app.close()
        self.server.server_close()
        time.sleep(0.2)
        try:
            self.tmp.cleanup()
        except OSError:
            pass


class SecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Srv()

    @classmethod
    def tearDownClass(cls):
        cls.s.close()

    def test_binds_loopback_only(self):
        self.assertEqual(self.s.server.server_address[0], "127.0.0.1")
        with self.assertRaises(SystemExit):
            S.make_server(self.s.root, 0, host="0.0.0.0")

    def test_write_without_header_is_rejected(self):
        st, body, _ = self.s.req("POST", "/api/check", {"text": "x"}, raw_headers=True, headers={"content-type": "application/json"})
        self.assertEqual(st, 403)
        self.assertEqual(body["error"]["code"], "missing_header")
        st, _, _ = self.s.req("PUT", "/api/workspace", {"revision": 0, "ideas": [], "drafts": [], "queue": []}, raw_headers=True)
        self.assertEqual(st, 403)

    def test_foreign_origin_and_host_are_rejected(self):
        st, body, _ = self.s.req("POST", "/api/check", {"text": "x"}, headers={"Origin": "https://evil.example"})
        self.assertEqual((st, body["error"]["code"]), (403, "bad_origin"))
        st, _, _ = self.s.req("POST", "/api/check", {"text": "x"}, headers={"Origin": "null"})
        self.assertEqual(st, 403)
        st, body, _ = self.s.req("GET", "/api/status", host="evil.example")  # DNS-rebinding style
        self.assertEqual((st, body["error"]["code"]), (403, "bad_host"))
        st, _, _ = self.s.req("POST", "/api/check", {"text": "x"}, headers={"Origin": f"http://127.0.0.1:{self.s.port}"})
        self.assertEqual(st, 200)
        st, _, _ = self.s.req("POST", "/api/check", {"text": "x"}, headers={"Origin": f"http://localhost:{self.s.port}"})
        self.assertEqual(st, 200)

    def test_oversized_body_is_rejected_before_reading(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=30)
        conn.putrequest("POST", "/api/check")
        conn.putheader("x-akb-panel", "1")
        conn.putheader("content-type", "application/json")
        conn.putheader("Content-Length", str(512 * 1024 + 1))
        conn.endheaders()
        r = conn.getresponse()
        body = json.loads(r.read())
        self.assertEqual(r.status, 413)
        self.assertEqual(body["error"]["code"], "body_too_large")
        conn.close()

    def test_body_at_cap_is_accepted(self):
        text = "好" * 100
        st, _, _ = self.s.req("POST", "/api/check", {"text": text})
        self.assertEqual(st, 200)

    def test_invalid_json_and_non_object_bodies(self):
        st, body, _ = self.s.req("POST", "/api/check", b"{not json")
        self.assertEqual((st, body["error"]["code"]), (400, "bad_json"))
        st, _, _ = self.s.req("POST", "/api/check", b"[1,2]")
        self.assertEqual(st, 400)

    def test_path_traversal_never_leaves_the_panel_dir(self):
        secret_marker = b"PANEL_ENTRY_POINT_MARKER"
        for path in ("/../scripts/panel_server.py", "/%2e%2e/scripts/panel_server.py", "/..%5cscripts%5cpanel_server.py",
                     "/%2e%2e%2f%2e%2e%2fscripts/panel_server.py", "//../scripts/panel_server.py", "/views/../../scripts/post_checks.py",
                     "/..\\scripts\\post_checks.py", "/%00.js", "/C:/Windows/win.ini", "/....//scripts/post_checks.py"):
            st, payload, _ = self.s.get(path)
            self.assertIn(st, (400, 404), path)
            if isinstance(payload, bytes):
                self.assertNotIn(b"def main", payload, path)
                self.assertNotIn(secret_marker, payload, path)

    def test_static_files_and_headers(self):
        st, payload, r = self.s.get("/")
        self.assertEqual(st, 200)
        self.assertIn(b"<html", payload)
        self.assertIn("text/html", r.getheader("Content-Type"))
        csp = r.getheader("Content-Security-Policy")
        self.assertTrue(csp.startswith("default-src 'self'"))
        self.assertNotIn("unsafe-inline", csp)
        self.assertNotIn("unsafe-eval", csp)
        self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
        self.assertEqual(r.getheader("Cache-Control"), "no-store")
        self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
        st, _, r = self.s.get("/core.js")
        self.assertEqual(st, 200)
        self.assertIn("javascript", r.getheader("Content-Type"))
        # api responses carry the same headers
        st, _, r = self.s.get("/api/status")
        self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
        self.assertEqual(r.getheader("Cache-Control"), "no-store")

    def test_unknown_api_is_json_404_and_wrong_method_405(self):
        st, body, r = self.s.get("/api/nope")
        self.assertEqual(st, 404)
        self.assertEqual(set(body["error"]), {"code", "message", "hint"})
        self.assertIn("application/json", r.getheader("Content-Type"))
        st, body, _ = self.s.req("POST", "/api/status", {})
        self.assertEqual(st, 405)
        st, _, _ = self.s.req("DELETE", "/api/status")
        self.assertEqual(st, 405)

    def test_only_get_is_served_outside_api(self):
        st, _, _ = self.s.req("POST", "/index.html", {})
        self.assertEqual(st, 405)

    def test_port_scan_moves_upward_when_busy(self):
        server2, port2 = S.make_server(self.s.root, self.s.port, scan=5)
        try:
            self.assertGreater(port2, self.s.port)
        finally:
            server2.app.close()
            server2.server_close()


class TrackerNormalisationTests(unittest.TestCase):
    def _store(self, shape):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        fx.write_tracker(tmp.name, fx.make_posts(12), shape)
        return DataStore(tmp.name)

    def test_dict_keyed_and_list_shapes_normalise_identically(self):
        a = self._store("dict").tracker()
        b = self._store("list").tracker()
        self.assertEqual(len(a["posts"]), 12)
        self.assertEqual([p["id"] for p in a["posts"]], [p["id"] for p in b["posts"]])
        for key in ("id", "text", "created_at", "permalink", "format", "parts", "content_type", "topics", "metrics", "comments_count", "snapshots"):
            self.assertIn(key, a["posts"][0])
        self.assertEqual(set(a["posts"][0]["metrics"]), {"views", "likes", "replies", "reposts", "quotes", "shares"})
        self.assertEqual(a["account"]["handle"], "@syn")

    def test_threads_missing_metrics_and_snapshots(self):
        p = normalize_post({"id": "DapO-nKk50u", "text": " hi ", "content_type": "串文（7則）", "thread_parts": ["a", "b"],
                            "created_at": "2026-07-11T10:00:00+08:00", "metrics": {"views": 5, "quotes": None},
                            "snapshots": [{"captured_at": "2026-07-12T00:00:00+08:00", "views": 3},
                                          {"hours_since_publish": 6, "views": 4}, "junk"]}, 0, "@me")
        self.assertEqual(p["format"], "thread")
        self.assertEqual(p["parts"], 7)
        self.assertEqual(p["text"], "hi")
        self.assertEqual(p["metrics"]["views"], 5)
        self.assertIsNone(p["metrics"]["likes"])
        self.assertIsNone(p["metrics"]["quotes"])
        self.assertEqual(len(p["snapshots"]), 2)
        self.assertTrue(p["permalink"].startswith("https://www.threads.net/@me/post/"))
        bare = normalize_post({"caption": "c"}, 3)
        self.assertEqual((bare["id"], bare["text"], bare["format"], bare["parts"]), ("idx3", "c", "single", 1))
        self.assertIsNone(bare["metrics"]["views"])

    def test_legacy_zero_views_mean_not_captured(self):
        p = normalize_post({"id": "a", "text": "t", "metrics": {"views": 0, "likes": 0, "replies": 0}}, 0)
        self.assertTrue(all(v is None for v in p["metrics"].values()))
        q = normalize_post({"id": "b", "text": "t", "metrics": {"views": 0, "likes": 4}}, 0)
        self.assertIsNone(q["metrics"]["views"])
        self.assertEqual(q["metrics"]["likes"], 4)
        self.assertEqual(normalize_post({"id": "c", "text": "t", "metrics": {"views": 7}}, 0)["metrics"]["views"], 7)

    def test_thread_parts_list_alone_means_a_thread(self):
        self.assertEqual(normalize_post({"id": "x", "text": "t", "thread_parts": ["1", "2", "3"]}, 0)["parts"], 3)

    def test_tracker_is_found_one_level_down_and_cached_by_mtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "mydata"
            sub.mkdir()
            tp = fx.write_tracker(sub, fx.make_posts(8), "dict")
            (Path(tmp) / "compiled").mkdir()
            store = DataStore(tmp)
            self.assertEqual(store.tracker_path(), tp)
            first = store.tracker()
            self.assertIs(store.tracker(), first)            # cached: same object, no re-parse
            h1 = store.tracker_hash()
            body = json.loads(tp.read_text(encoding="utf-8"))
            body["posts"].pop("0")
            tp.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(len(store.tracker()["posts"]), 7)  # stat key changed: reloaded
            self.assertNotEqual(store.tracker_hash(), h1)

    def test_missing_tracker_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = DataStore(tmp)
            self.assertFalse(store.tracker_status()["found"])
            self.assertEqual(store.tracker()["posts"], [])


class ApiFlowTests(unittest.TestCase):
    def setUp(self):
        self.s = Srv()
        self.addCleanup(self.s.close)

    def test_status_shape(self):
        st, body, _ = self.s.get("/api/status")
        self.assertEqual(st, 200)
        self.assertTrue(body["tracker"]["found"])
        self.assertEqual(body["tracker"]["posts"], 30)
        self.assertEqual(body["tracker"]["handle"], "@syn")
        self.assertFalse(body["voice"]["built"])
        self.assertEqual(body["sync"]["state"], "idle")
        self.assertEqual([a["id"] for a in body["agents"]][:5], ["claude", "codex", "pi", "grok", "gemini"])
        for a in body["agents"]:
            self.assertIn("detected", a)
            self.assertIn("verified", a)

    def test_workspace_revision_conflict(self):
        st, ws, _ = self.s.get("/api/workspace")
        self.assertEqual((st, ws["revision"], ws["ideas"]), (200, 0, []))
        idea = {"id": "i1", "text": "想法", "created_at": "2026-10-12T00:00:00Z", "status": "open"}
        st, w1, _ = self.s.req("PUT", "/api/workspace", {"revision": 0, "ideas": [idea], "drafts": [], "queue": []})
        self.assertEqual((st, w1["revision"]), (200, 1))
        st, body, _ = self.s.req("PUT", "/api/workspace", {"revision": 0, "ideas": [], "drafts": [], "queue": []})
        self.assertEqual((st, body["error"]["code"]), (409, "stale_revision"))
        st, w2, _ = self.s.req("PUT", "/api/workspace", {"revision": 1, "ideas": [idea], "drafts": [{"id": "d1", "text": "t", "brief": "b", "idea_id": "i1", "updated_at": "x"}], "queue": [{"id": "q1", "slot": "2026-10-13T12:00:00Z", "note": "n"}]})
        self.assertEqual((st, w2["revision"]), (200, 2))
        self.assertEqual(self.s.get("/api/workspace")[1]["drafts"][0]["id"], "d1")
        on_disk = json.loads((self.s.root / "threads_workspace.json").read_text(encoding="utf-8"))  # beside the tracker
        self.assertEqual(on_disk["revision"], 2)
        st, _, _ = self.s.req("PUT", "/api/workspace", {"revision": 2, "ideas": "nope", "drafts": [], "queue": []})
        self.assertEqual(st, 400)

    def test_workspace_preserves_unknown_keys_from_chat_skills(self):
        (self.s.root / "threads_workspace.json").write_text(json.dumps({"revision": 4, "ideas": [], "drafts": [], "queue": [], "skill_note": "keep"}), encoding="utf-8")
        st, w, _ = self.s.req("PUT", "/api/workspace", {"revision": 4, "ideas": [], "drafts": [], "queue": []})
        self.assertEqual(w["revision"], 5)
        self.assertEqual(json.loads((self.s.root / "threads_workspace.json").read_text(encoding="utf-8"))["skill_note"], "keep")

    def test_check_without_voice_then_with_voice(self):
        text = "說真的，搜尋這件事被講得太複雜了。\n\n留言+1 告訴我。"
        st, res, _ = self.s.req("POST", "/api/check", {"text": text})
        self.assertEqual(st, 200)
        self.assertIsNone(res["voice"])
        self.assertTrue(any(f["kind"] == "redline_candidate" for f in res["flags"]))
        self.assertIn("fold", res["counts"])
        st, m, _ = self.s.req("POST", "/api/voice/build", {})
        self.assertEqual((st, m["confidence"] in ("ok", "low", "good")), (200, True))
        st, res, _ = self.s.req("POST", "/api/check", {"text": text})
        self.assertIsNotNone(res["voice"])
        self.assertEqual({"score", "percentile", "verdict", "flags", "copy_leak"} - set(res["voice"]), set())
        status = self.s.get("/api/status")[1]
        self.assertTrue(status["voice"]["built"])
        self.assertFalse(status["voice"]["stale"])
        # stale after the tracker changes: status says so and check degrades to voice: null
        body = json.loads(self.s.tracker.read_text(encoding="utf-8"))
        body["touched"] = True
        self.s.tracker.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
        self.assertTrue(self.s.get("/api/status")[1]["voice"]["stale"])
        self.assertIsNone(self.s.req("POST", "/api/check", {"text": text})[1]["voice"])

    def test_voice_endpoints(self):
        st, v, _ = self.s.get("/api/voice")
        self.assertFalse(v["built"])
        self.s.req("POST", "/api/voice/build", {})
        st, v, _ = self.s.get("/api/voice")
        self.assertTrue(v["built"])
        for key in ("card", "registers", "habit_phrases", "never", "learned", "edits", "eval"):
            self.assertIn(key, v)
        self.assertIsInstance(v["registers"], list)
        self.assertIn("summary", v["card"])
        st, p, _ = self.s.req("POST", "/api/voice/packet", {"brief": "搜尋 排名", "k": 3})
        self.assertEqual(st, 200)
        self.assertLessEqual(len(p["exemplars"]), 3)
        self.assertTrue(p["markdown"])
        self.assertEqual(self.s.req("POST", "/api/voice/packet", {"brief": "  "})[0], 400)
        st, n, _ = self.s.req("PUT", "/api/voice/never", {"items": ["總之", "綜上所述"]})
        self.assertEqual(n["never"], ["總之", "綜上所述"])
        self.assertEqual(self.s.get("/api/voice")[1]["never"], ["總之", "綜上所述"])
        self.assertEqual(self.s.req("PUT", "/api/voice/never", {"items": "x"})[0], 400)
        st, rec, _ = self.s.req("POST", "/api/voice/learn", {"draft": "總之這件事我覺得非常重要，大家要注意。", "final": "這件事我覺得很重要，大家要注意。"})
        self.assertEqual(st, 200)
        self.assertIn("similarity", rec)
        self.assertEqual(len(self.s.get("/api/voice")[1]["edits"]), 1)

    def test_voice_without_tracker_gives_a_clean_error(self):
        s = Srv(with_tracker=False)
        self.addCleanup(s.close)
        st, body, _ = s.req("POST", "/api/voice/build", {})
        self.assertEqual((st, body["error"]["code"]), (404, "no_tracker"))
        self.assertFalse(s.get("/api/status")[1]["tracker"]["found"])
        self.assertEqual(s.get("/api/tracker")[1]["posts"], [])
        st, res, _ = s.req("POST", "/api/check", {"text": "hello"})
        self.assertEqual((st, res["voice"]), (200, None))

    def test_import_tracker_backs_up_and_rebuilds(self):
        new = json.loads(self.s.tracker.read_text(encoding="utf-8"))
        new["posts"] = {k: v for k, v in list(new["posts"].items())[:25]}
        st, res, _ = self.s.req("POST", "/api/import/tracker", new)
        self.assertEqual((st, res["posts"]), (200, 25))
        self.assertEqual(self.s.get("/api/status")[1]["tracker"]["posts"], 25)
        self.assertTrue(list(self.s.root.glob("threads_daily_tracker.json.bak-*")))
        self.assertTrue(self.s.get("/api/status")[1]["voice"]["built"])
        self.assertEqual(self.s.req("POST", "/api/import/tracker", {"nothing": 1})[0], 400)

    def test_agents_roundtrip_and_test_endpoint(self):
        agent = {"id": "fakey", "label": "Fakey", "argv": [sys.executable, str(self.s.root / "fake_agent.py")], "prompt_via": "stdin"}
        st, listing, _ = self.s.req("PUT", "/api/agents", {"agents": [agent], "default_agent": "fakey"})
        self.assertEqual(st, 200)
        self.assertEqual(listing["default_agent"], "fakey")
        fakey = next(a for a in listing["agents"] if a["id"] == "fakey")
        self.assertTrue(fakey["detected"])
        self.assertFalse(fakey["builtin"])
        self.assertEqual(fakey["sandbox"], "none")
        st, t, _ = self.s.req("POST", "/api/agents/test", {"id": "fakey"})
        self.assertEqual(st, 200)
        self.assertTrue(t["ok"])
        self.assertIn("草稿", t["output"])
        self.assertIn("ms", t)
        self.assertEqual(self.s.req("PUT", "/api/agents", {"agents": [{**agent, "id": "pi"}], "default_agent": None})[0], 400)
        self.assertEqual(self.s.req("POST", "/api/agents/test", {"id": "ghost"})[0], 404)
        st, listing, _ = self.s.req("POST", "/api/agents/detect", {})
        self.assertEqual(st, 200)
        self.assertEqual((self.s.root / ".ak-panel" / "agents.json").exists(), True)

    def test_task_over_http_and_draft_is_logged_for_learning(self):
        agent = {"id": "fakey", "label": "Fakey", "argv": [sys.executable, str(self.s.root / "fake_agent.py")], "prompt_via": "stdin"}
        self.s.req("PUT", "/api/agents", {"agents": [agent], "default_agent": "fakey"})
        st, t, _ = self.s.req("POST", "/api/tasks", {"action": "draft", "input": "搜尋這件事", "agent": "fakey"})
        self.assertEqual(st, 200)
        self.assertIn(t["status"], ("queued", "running"))
        final = self._wait(t["id"])
        self.assertEqual(final["status"], "done", final)
        self.assertIn("草稿", final["output"])
        end = time.time() + 10
        while time.time() < end and not final.get("logged_draft_id"):
            time.sleep(0.2)
            final = self.s.get(f"/api/tasks/{t['id']}")[1]
        self.assertTrue(final.get("logged_draft_id"))
        logged = (self.s.root / "voice_drafts.jsonl").read_text(encoding="utf-8")
        self.assertIn("說真的，這件事我不想再解釋了", logged)
        st, lst, _ = self.s.get("/api/tasks?limit=5")
        self.assertEqual(st, 200)
        self.assertNotIn("output", lst["tasks"][0])
        self.assertEqual(self.s.get(f"/api/tasks?since={final['updated_at']}")[1]["tasks"], [])
        self.assertEqual(self.s.get("/api/tasks/doesnotexist")[0], 404)
        self.assertEqual(self.s.req("POST", "/api/tasks", {"action": "bogus", "input": "x"})[0], 400)
        st, c, _ = self.s.req("POST", f"/api/tasks/{t['id']}/cancel", {})
        self.assertEqual(st, 200)

    def _wait(self, tid, timeout=90):
        end = time.time() + timeout
        while time.time() < end:
            j = self.s.get(f"/api/tasks/{tid}")[1]
            if j["status"] not in ("queued", "running"):
                return j
            time.sleep(0.3)
        raise AssertionError("task still running")


class SyncAndSecretTests(unittest.TestCase):
    def _wait_sync(self, s, timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            st = s.get("/api/threads/sync")[1]
            if st["state"] != "running":
                return st
            time.sleep(0.3)
        raise AssertionError("sync still running")

    def _scan_for(self, root, needle):
        hits = []
        for p in Path(root).rglob("*"):
            if p.is_file():
                try:
                    if needle.encode("utf-8") in p.read_bytes():
                        hits.append(str(p))
                except OSError:
                    pass
        return hits

    def test_sync_merges_backs_up_rebuilds_and_never_persists_the_token(self):
        s = Srv()
        self.addCleanup(s.close)
        before = json.loads(s.tracker.read_text(encoding="utf-8"))
        topics_before = next(p for p in before["posts"].values() if p["id"] == "syn000")["topics"]
        st, body, _ = s.req("POST", "/api/threads/sync", {"access_token": SECRET})
        self.assertEqual(st, 200)
        self.assertEqual(body["state"], "running")
        self.assertEqual(s.req("POST", "/api/threads/sync", {"access_token": SECRET})[0] in (200, 409), True)
        done = self._wait_sync(s)
        self.assertEqual(done["state"], "idle", done)
        self.assertNotIn(SECRET, json.dumps(done))
        self.assertIn("1 new", done["message"])
        after = json.loads(s.tracker.read_text(encoding="utf-8"))
        posts = {p["id"]: p for p in after["posts"].values()}
        self.assertIn("brandnew1", posts)
        self.assertEqual(posts["syn000"]["metrics"]["views"], 9999)
        self.assertEqual(posts["syn000"]["topics"], topics_before)   # curated fields survive the merge
        self.assertEqual(len(posts), 31)
        self.assertTrue(isinstance(after["posts"], dict))                # shape preserved
        self.assertTrue(list(s.root.glob("threads_daily_tracker.json.bak-*")))
        self.assertTrue(s.get("/api/status")[1]["voice"]["built"])    # rebuilt after sync
        self.assertEqual(self._scan_for(s.root, SECRET), [])
        self.assertEqual(list((s.root / ".ak-panel" / "imports").glob("*")), [])  # staged file removed

    def test_failed_sync_reports_without_leaking_the_token_or_touching_the_tracker(self):
        s = Srv()
        self.addCleanup(s.close)
        original = s.tracker.read_bytes()
        os.environ["FAKE_FETCH_FAIL"] = "1"
        self.addCleanup(os.environ.pop, "FAKE_FETCH_FAIL", None)
        s.req("POST", "/api/threads/sync", {"access_token": SECRET})
        done = self._wait_sync(s)
        self.assertEqual(done["state"], "error")
        self.assertNotIn(SECRET, json.dumps(done))
        self.assertEqual(s.tracker.read_bytes(), original)
        self.assertEqual(self._scan_for(s.root, SECRET), [])

    def test_token_comes_from_environment_when_body_is_empty_and_missing_is_a_clean_error(self):
        s = Srv()
        self.addCleanup(s.close)
        old = os.environ.pop("THREADS_ACCESS_TOKEN", None)
        try:
            st, body, _ = s.req("POST", "/api/threads/sync", {})
            self.assertEqual((st, body["error"]["code"]), (400, "no_token"))
            st, v, _ = s.req("POST", "/api/threads/validate", {})
            self.assertEqual(st, 200)
            self.assertFalse(v["ok"])
            os.environ["THREADS_ACCESS_TOKEN"] = SECRET
            st, body, _ = s.req("POST", "/api/threads/sync", {})
            self.assertEqual(st, 200)
            self._wait_sync(s)
            self.assertEqual(self._scan_for(s.root, SECRET), [])
        finally:
            os.environ.pop("THREADS_ACCESS_TOKEN", None)
            if old is not None:
                os.environ["THREADS_ACCESS_TOKEN"] = old

    def test_merge_keeps_list_shape_and_curated_fields(self):
        existing = {"account": {"handle": "@a"}, "posts": [{"id": "1", "text": "old", "topics": ["t"], "metrics": {"views": 1, "likes": 2},
                                                             "created_at": "2026-01-01T00:00:00+00:00", "snapshots": []}]}
        fetched = {"posts": [{"id": "1", "text": "new text", "metrics": {"views": 5, "likes": 2}}, {"id": "2", "text": "n", "metrics": {"views": 1}}]}
        merged, stats = merge_trackers(existing, fetched)
        self.assertEqual(stats, {"added": 1, "updated": 1, "total": 2})
        self.assertIsInstance(merged["posts"], list)
        first = merged["posts"][0]
        self.assertEqual((first["text"], first["topics"], first["metrics"]["views"]), ("old", ["t"], 5))
        self.assertEqual(len(first["snapshots"]), 1)
        self.assertEqual(existing["posts"][0]["metrics"]["views"], 1)  # input not mutated


class EntryPointTests(unittest.TestCase):
    def test_panel_server_py_is_a_thin_entry_point(self):
        text = (SCRIPTS_DIR / "panel_server.py").read_text(encoding="utf-8")
        self.assertLess(len(text.splitlines()), 30)
        self.assertIn("panel_app.server", text)
        self.assertFalse((SCRIPTS_DIR / "setup_firehose.py").exists())

    def test_frontend_calls_only_routes_the_server_implements(self):
        import re
        local = (ROOT / "panel" / "local.js").read_text(encoding="utf-8")
        views = "".join(p.read_text(encoding="utf-8") for p in [ROOT / "panel" / "core.js", *(ROOT / "panel" / "views").glob("*.js")])
        called = set(re.findall(r'"(/api/[a-z/_-]+)', local + views))
        s = Srv(with_tracker=False)
        try:
            for path in sorted(called):
                st, body, _ = s.req("GET", path)
                if st == 404:
                    self.assertNotEqual(body["error"]["code"], "not_found", f"route missing on server: {path}")
        finally:
            s.close()


if __name__ == "__main__":
    unittest.main()
