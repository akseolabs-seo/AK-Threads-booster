import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

from evaluate_voice_fidelity import evaluate  # noqa: E402


class CrossTopicAuthorRankingTest(unittest.TestCase):
    def test_same_author_cross_topic_beats_same_topic_impostor(self):
        profile = [
            "其實這個 SEO 問題不難啦。\n先看資料，再決定。",
            "其實 API 串接不用想太多啦。\n先跑一次，再修。",
            "我覺得工具只是工具啦。\n問題是你有沒有真的用。",
        ]
        positive = "其實寫 Threads 沒那麼難啦。\n先發一版，再看結果。"
        impostor = "然而 SEO 排名優化需要審慎評估，因此應建立完整流程。"
        positive_score = evaluate(profile, positive)
        impostor_score = evaluate(profile, impostor)
        self.assertGreater(positive_score["balanced_similarity"], impostor_score["balanced_similarity"])
        self.assertGreaterEqual(positive_score["families_supporting"], 4)

    def test_copy_leakage_is_reported_separately(self):
        profile = ["其實這個問題不難啦，先跑一次再說。"]
        copied = evaluate(profile, "其實這個問題不難啦，先跑一次再說。")
        self.assertTrue(copied["copy_leak_warning"])


if __name__ == "__main__":
    unittest.main()
