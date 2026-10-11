import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _voice_fixture as fx  # noqa: E402

CLI = SCRIPTS_DIR / "voice.py"


def run(args, **kw):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "cp950"  # worst case console: the CLI must reconfigure stdout itself
    env.pop("PYTHONUTF8", None)
    return subprocess.run([sys.executable, str(CLI)] + args, capture_output=True, env=env, timeout=240, **kw)


class CliSmokeTest(unittest.TestCase):
    def test_build_packet_check_log_learn_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            tp = fx.write_tracker(tmp, fx.make_posts(30), "dict")
            base = ["--tracker", str(tp)]
            r = run(base + ["build"])
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            self.assertIn("voice built", r.stdout.decode("utf-8"))
            r = run(base + ["packet", "--brief", "咖啡 通勤", "--k", "2", "--json"])
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            pkt = json.loads(r.stdout.decode("utf-8"))
            self.assertEqual(len(pkt["exemplars"]), 2)
            self.assertIn("\n", pkt["exemplars"][0]["text"])
            draft = Path(tmp) / "draft.txt"
            draft.write_text("說真的，這是不是流量問題，而是賦能的問題。", encoding="utf-8")
            r = run(base + ["check", "--draft-file", str(draft), "--json"])
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            res = json.loads(r.stdout.decode("utf-8"))
            self.assertIn(res["verdict"], ("like", "mixed", "unlike"))
            self.assertTrue(any(f["kind"] == "ai_tell" for f in res["flags"]))
            r = run(base + ["check", "--draft-file", str(draft)])  # human output with CJK on a cp950 console
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            self.assertIn("verdict:", r.stdout.decode("utf-8"))
            r = run(base + ["log-draft", "--draft-file", str(draft), "--brief", "測試"])
            self.assertEqual(r.returncode, 0)
            self.assertTrue(r.stdout.decode("utf-8").strip().startswith("d"))
            final = Path(tmp) / "final.txt"
            final.write_text("說真的，這是流量問題啦。", encoding="utf-8")
            r = run(base + ["learn", "--draft-file", str(draft), "--final-file", str(final), "--json"])
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            self.assertEqual(json.loads(r.stdout.decode("utf-8"))["new_edits"], 1)
            self.assertTrue((Path(tmp) / "brand_voice.md").exists())
            r = run(base + ["profile", "--json"])
            self.assertEqual(json.loads(r.stdout.decode("utf-8"))["confidence"], "ok")
            r = run(base + ["never", "--set", "賦能"])
            self.assertEqual(json.loads(r.stdout.decode("utf-8"))["never"], ["賦能"])

    def test_missing_tracker_degrades_instead_of_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = run(["--tracker", str(Path(tmp) / "none.json"), "profile", "--json"])
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            self.assertEqual(json.loads(r.stdout.decode("utf-8"))["confidence"], "none")


if __name__ == "__main__":
    unittest.main()
