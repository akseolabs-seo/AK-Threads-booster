import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import post_checks as pc  # noqa: E402
import _voice_fixture as fx  # noqa: E402


class CountTests(unittest.TestCase):
    def test_plain_and_cjk_count_one_each(self):
        self.assertEqual(pc.threads_length("abc你好"), 5)
        self.assertEqual(pc.threads_length("a\r\nb"), 3)  # CRLF normalised to one character

    def test_emoji_count_as_utf8_bytes(self):
        self.assertEqual(pc.threads_length("😀"), 4)
        self.assertEqual(pc.threads_length("a😀"), 5)

    def test_limit_flag_and_suggested_split(self):
        text = "。".join(["這是一句話" * 6] * 30) + "。"
        res = pc.run_checks(text)
        self.assertTrue(res["counts"]["over"])
        self.assertTrue(any(f["kind"] == "length" and f["severity"] == "error" for f in res["flags"]))
        self.assertGreater(len(res["split"]), 1)
        self.assertTrue(all(pc.threads_length(p) <= 500 for p in res["split"]))

    def test_at_limit_has_no_length_flag(self):
        res = pc.run_checks("好" * 500)
        self.assertFalse(res["counts"]["over"])
        self.assertFalse(any(f["kind"] == "length" for f in res["flags"]))


class LinkAndTagTests(unittest.TestCase):
    def test_unique_links_counted_and_over_five_is_an_error(self):
        urls = " ".join(f"https://example{i}.com/a" for i in range(6))
        res = pc.run_checks("看這裡 " + urls + " https://example0.com/a")
        self.assertEqual(res["counts"]["links"], 6)  # the repeat is not counted twice
        self.assertTrue(any(f["kind"] == "links" and f["severity"] == "error" for f in res["flags"]))
        five = pc.run_checks(" ".join(f"https://example{i}.com" for i in range(5)))
        self.assertFalse(any(f["kind"] == "links" for f in five["flags"]))

    def test_topic_tag_rules(self):
        self.assertTrue(pc.check_tags("hello #SEO.tips"))
        self.assertTrue(pc.check_tags("hello #A&B"))
        self.assertTrue(pc.check_tags("hello #" + "x" * 51))
        self.assertFalse(pc.check_tags("hello #搜尋引擎 and #seo"))
        self.assertFalse(pc.check_tags("no tags here, issue #"))

    def test_span_points_at_the_tag(self):
        text = "前面 #bad.tag 後面"
        flag = pc.check_tags(text)[0]
        self.assertEqual(text[flag["span"][0]:flag["span"][1]], "#bad.tag")


class RedLineTests(unittest.TestCase):
    def test_candidates_are_labelled_judgment_never_verdict(self):
        res = pc.run_checks("留言+1 就送你，點讚追蹤")
        cands = [f for f in res["flags"] if f["kind"] == "redline_candidate"]
        self.assertTrue(cands)
        for f in cands:
            self.assertEqual(f["severity"], "judgment")
            self.assertTrue(f["needs_judgment"])
            self.assertIn("需要你判斷", f["message"])
            self.assertTrue(f["rule"].startswith("R"))

    def test_clean_text_has_no_candidates(self):
        res = pc.run_checks("今天整理了一年的紀錄，發現最有用的是當時寫下的原因。")
        self.assertEqual([f for f in res["flags"] if f["kind"] == "redline_candidate"], [])

    def test_shortener_is_an_r6_candidate(self):
        res = pc.run_checks("看這個 https://bit.ly/xyz")
        self.assertTrue(any(f.get("rule") == "R6" for f in res["flags"]))

    def test_spans_are_code_point_indices(self):
        text = "😀😀 留言+1"
        f = [x for x in pc.run_checks(text)["flags"] if x["kind"] == "redline_candidate"][0]
        self.assertEqual(text[f["span"][0]:f["span"][1]], "留言+1")


class FoldParityTests(unittest.TestCase):
    SAMPLES = [
        "短短一行",
        "一二三四五六七八九十" * 40,
        "line\n" * 12,
        "abc " * 200,
        "第一行\n\n第二行\n\n第三行\n\n第四行\n\n第五行\n\n第六行很長" + "好" * 30,
        "😀" * 120 + "\n" + "x" * 300,
        "tail\n\n\n\n\n\n   ",
    ]

    @unittest.skipUnless(shutil.which("node"), "node not available")
    def test_fold_identical_to_engine_js(self):
        js = ("const E=require(process.argv[1]);const s=JSON.parse(process.argv[2]);"
              "console.log(JSON.stringify(s.map(t=>E.foldIndex(t))));")
        r = subprocess.run(["node", "-e", js, str(ROOT / "panel" / "engine.js"), json.dumps(self.SAMPLES)],
                           capture_output=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(r.stdout), [pc.fold_index(t) for t in self.SAMPLES])


class VoiceIntegrationTests(unittest.TestCase):
    def test_voice_is_null_without_tracker_or_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = pc.run_checks("說真的，這件事我不想再解釋了。", data_root=tmp)
            self.assertIsNone(res["voice"])
            self.assertEqual(res["counts"]["chars"], 15)
            fx.write_tracker(tmp, fx.make_posts(30), "dict")
            res = pc.run_checks("說真的，這件事我不想再解釋了。", data_root=tmp)
            self.assertIsNone(res["voice"])  # tracker present, voice not built: no auto-build
            self.assertFalse(res["voice_state"]["built"])

    def test_voice_present_after_build_and_null_when_stale(self):
        from voice_engine import api
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, fx.make_posts(30), "dict")
            api.build(tp)
            res = pc.run_checks("說真的，搜尋這件事被講得太複雜了。\n\n我自己的做法很簡單。", tracker_path=tp)
            self.assertIsNotNone(res["voice"])
            self.assertIn(res["voice"]["verdict"], ("like", "mixed", "unlike"))
            self.assertIn("max_ratio", res["voice"]["copy_leak"])
            # tracker changes -> the profile is stale -> voice null again, counts still there
            body = json.loads(tp.read_text(encoding="utf-8"))
            body["extra"] = 1
            tp.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
            res2 = pc.run_checks("說真的，搜尋這件事被講得太複雜了。", tracker_path=tp)
            self.assertIsNone(res2["voice"])
            self.assertTrue(res2["voice_state"]["stale"])

    def test_cli_json_output_is_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "d.txt"
            f.write_text("留言+1 你好 https://a.com", encoding="utf-8")
            env = dict(os.environ, PYTHONIOENCODING="cp950")
            env.pop("PYTHONUTF8", None)
            r = subprocess.run([sys.executable, str(SCRIPTS_DIR / "post_checks.py"), "--draft-file", str(f), "--json", "--data-root", tmp],
                               capture_output=True, env=env, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            data = json.loads(r.stdout.decode("utf-8"))
            self.assertEqual(data["counts"]["links"], 1)
            r2 = subprocess.run([sys.executable, str(SCRIPTS_DIR / "post_checks.py"), "--draft-file", str(f), "--data-root", tmp],
                                capture_output=True, env=env, timeout=60)
            self.assertEqual(r2.returncode, 0)
            self.assertIn("可能涉及", r2.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
