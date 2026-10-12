"""Synthetic trackers for the audience engine tests (no real account text)."""

import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

READERS = [
    ("@reader_a", "How do I set this up, step by step please?"),
    ("@reader_b", "This is wrong, show me proof for the second claim"),
    ("@reader_c", "Same here, exactly my experience last month"),
    ("@reader_d", "Thanks for sharing this"),
    ("@reader_e", "Counter case: it failed for my team twice"),
    ("@reader_f", "Which tool did you use for the export?"),
]


def day(i):
    return (date(2026, 1, 1) + timedelta(days=i)).isoformat() + "T09:00:00+08:00"


def make_tracker(n=24, views=None, zero_first=3):
    """n posts, one per day. Posts 0..zero_first-1 carry all-zero (unknown) metrics.

    Posts 12-14 share the rare tokens zebra/quokka/narwhal and (by default) get 3x views."""
    posts = []
    for i in range(n):
        v = 1000
        if views is not None:
            v = views[i]
        elif i in (12, 13, 14):
            v = 3000
        rare = " zebra quokka narwhal" if i in (12, 13, 14) else ""
        post = {
            "id": f"p{i:02d}",
            "text": f"filler{i} alpha beta gamma{i % 3} note about topic{i % 2}{rare}",
            "created_at": day(i),
            "topics": ["alpha_topic" if i % 2 == 0 else "beta_topic"],
            "content_type": "opinion",
            "is_reply_post": False,
            "metrics": ({"views": 0, "likes": 0, "replies": 0, "reposts": 0, "shares": 0} if i < zero_first else
                        {"views": v, "likes": v // 20, "replies": 3 + (i % 4), "reposts": 1 + (i % 3), "shares": i % 2}),
        }
        posts.append(post)
    # my_replies convention (reader text in `context`)
    for k, idx in enumerate(i for i in (5, 6, 7, 8) if i < n):
        posts[idx]["my_replies"] = [
            {"reply_to": READERS[(2 * k) % 6][0], "context": READERS[(2 * k) % 6][1], "my_reply": "answer one", "time": day(idx)},
            {"reply_to": READERS[(2 * k + 1) % 6][0], "context": READERS[(2 * k + 1) % 6][1], "my_reply": "answer two", "time": day(idx)},
        ]
    if n > 11:
        posts[9]["my_replies"] = True  # boolean on some posts
    # comments[] convention: author-own (no user), account handle, real reader with handle
    if n > 11:
        posts[10]["comments"] = [
            {"user": None, "text": "author continuing own thread"},
            {"user": "@acct", "text": "author with handle"},
            {"id": "c1", "user": "@api_reader", "text": "API style comment from a real reader", "created_at": day(10)},
        ]
        posts[11]["comments"] = [{"user": None, "text": "only author-own here"}]
    return {"account": {"handle": "@acct"}, "posts": posts}


class Workspace:
    """Temp data root holding a tracker file."""

    def __init__(self, tracker=None, **kw):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.tracker = tracker if tracker is not None else make_tracker(**kw)
        self.path = self.root / "threads_daily_tracker.json"
        self.write()

    def write(self):
        self.path.write_text(json.dumps(self.tracker, ensure_ascii=False), encoding="utf-8")

    def cleanup(self):
        self._tmp.cleanup()


def label_all(api, ws, mapping=None):
    """Label every reader comment using a simple verbatim-quote rule of the test's own."""
    todo = api.labels_todo(ws.path)["items"]
    mapping = mapping or {}
    entries = []
    for it in todo:
        text = it["text"]
        label = "other"
        for needle, lab in mapping.items():
            if needle in text:
                label = lab
                break
        entries.append({"utterance_id": it["utterance_id"], "label": label, "quote": text.split()[0]})
    return api.labels_add(ws.path, entries)


DEFAULT_MAPPING = {"How do I": "teach_me", "Which tool": "teach_me", "wrong": "skepticism", "Same here": "agreement",
                   "Thanks": "thanks", "Counter": "counterexample"}


def make_agents(api, ws):
    """Label comments and store a small roster; returns the agents_set response."""
    label_all(api, ws, DEFAULT_MAPPING)
    todo = api.agents_todo(ws.path)
    ex = todo["label_examples"]
    tm = ex["teach_me"]["examples"][0]
    sk = ex["skepticism"]["examples"][0]
    raw = [
        {"id": "builder", "name": "Builder", "who": "Wants steps.", "stop_triggers": ["a method"], "comment_triggers": ["unclear step"],
         "save_forward_triggers": ["checklist"], "scroll_triggers": ["no steps"], "evidence_bar": "needs a worked example",
         "typical_comments": [{"utterance_id": tm["utterance_id"], "text": tm["text"]}],
         "evidence": {"labels": ["teach_me"]}, "basis": "data"},
        {"id": "doubter", "name": "Doubter", "who": "Wants proof.", "stop_triggers": ["bold claim"], "comment_triggers": ["no source"],
         "save_forward_triggers": [], "scroll_triggers": ["hype"], "evidence_bar": "needs evidence",
         "typical_comments": [{"utterance_id": sk["utterance_id"], "text": sk["text"]}],
         "evidence": {"labels": ["skepticism"]}, "basis": "data"},
    ]
    return api.agents_set(ws.path, raw), raw


def valid_result(ids=("builder", "doubter", "cold_start_stranger", "silent_saver")):
    def agent(aid, stop, rt, cm, sf):
        return {"agent_id": aid, "stop": stop, "read_through": rt, "comment": cm, "save_forward": sf,
                "first_reaction": "Reads the first line and keeps going.", "positive": "Clear promise early.",
                "negative": "The middle repeats the opener.", "change": "Move the result into the first line."}
    return {
        "hook_gate": [{"agent_id": "cold_start_stranger", "stop": "yes", "reason": "Concrete number up front.", "friction": "None big"}],
        "agents": [agent("builder", "yes", "yes", "maybe", "no"), agent("doubter", "maybe", "no", "yes", "no"),
                   agent("cold_start_stranger", "yes", "maybe", "no", "no"), agent("silent_saver", "no", "yes", "no", "yes")],
        "discourse": {"type": "求教", "why": "The post invites how-to questions."},
        "tiers": {"stop": "mid", "depth": "mid", "discourse": "mid", "spread": "low", "fatigue_risk": "low", "ai_slop_risk": "low"},
        "verdict": "安全文",
        "counterfactuals": [
            {"intervention": "Put the result first", "moves_tiers": {"stop": "high"}, "wins_agents": ["cold_start_stranger"]},
            {"intervention": "Add a checklist", "moves_tiers": {"spread": "mid"}, "wins_agents": ["silent_saver"]},
            {"intervention": "Name one limit", "moves_tiers": {"discourse": "high"}, "wins_agents": ["doubter"]},
        ],
        "best_fix": "Result first.", "three_edits": ["a", "b", "c"], "confidence": "Weak",
        "inference_notes": "Hook reaction is inferred from the roster, not observed.",
    }
