#!/usr/bin/env python3
"""AK-Threads-Booster voice CLI: build / packet / check / log-draft / learn / eval / profile / never /
holdout / pairs / rules / mind / agent-pack / seed / patrol / judge.

Examples:
    python scripts/voice.py build
    python scripts/voice.py packet --brief "SEO 演算法更新的看法" --format single
    python scripts/voice.py check --draft-file draft.txt
    python scripts/voice.py learn
    python scripts/voice.py agent-pack --out voice-bundle.md
    python scripts/voice.py seed set --file seed.json
    python scripts/voice.py patrol --text-file target.txt
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _atomic import configure_utf8_stdout  # noqa: E402
from voice_engine import api  # noqa: E402

TRACKER_NAME = "threads_daily_tracker.json"


def find_tracker(explicit):
    if explicit:
        return Path(explicit).resolve()
    env = os.environ.get("AKB_TRACKER")
    if env:
        return Path(env).resolve()
    cwd = Path.cwd()
    direct = cwd / TRACKER_NAME
    if direct.exists():
        return direct
    for pattern in (f"*/{TRACKER_NAME}", f"*/*/{TRACKER_NAME}"):
        found = sorted(cwd.glob(pattern))
        if found:
            return found[0]
    return direct  # missing: the API degrades to confidence "none"


def _read_text_arg(path, inline=None):
    if inline is not None:
        return inline
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _dump(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_build(a, tracker, kw):
    out = api.build(tracker, **kw)
    if a.json:
        return _dump(out)
    h = out["corpus_hygiene"]
    print(f"voice built: {out['posts_count']} usable / {h['total_posts']} posts, confidence={out['confidence']}")
    print(f"excluded: {h['excluded']}  authorship: {h['authorship']}")
    if out.get("eval"):
        print(f"checker AUC: {out['eval']['auc']['overall']}  (by family: {out['eval']['auc']['by_family']})")
    print("habit phrases: " + "、".join(out["habit_phrases"]))
    print(f"written to {out['voice_dir']}")


def cmd_packet(a, tracker, kw):
    out = api.packet(tracker, a.brief, fmt=a.format, length=a.length, k=a.k, max_chars=a.max_chars, **kw)
    _dump(out) if a.json else print(out["markdown"])


def cmd_check(a, tracker, kw):
    text = _read_text_arg(a.draft_file, a.text)
    plan = None
    if a.plan_file:
        raw = json.loads(Path(a.plan_file).read_text(encoding="utf-8"))
        plan = [m["id"] if isinstance(m, dict) else str(m) for m in (raw.get("plan", raw) if isinstance(raw, dict) else raw)]
    out = api.check(tracker, text, fmt=a.format, plan=plan, exemplar_id=a.exemplar_id, **kw)
    if a.json:
        return _dump(out)
    pct = out["percentile"]
    print(f"verdict: {out['verdict']}  score: {out['score']}  percentile: {pct}  confidence: {out['confidence']}")
    print(f"copy-leak: {out['copy_leak']['max_ratio']:.0%} ({out['copy_leak']['post_id']})")
    for f in out["flags"]:
        span = f["span"]
        frag = f" 「{text[span[0]:span[1]]}」" if span else ""
        print(f"- [{f['severity']}] {f['kind']}: {f['message']}{frag}")
    mv = out.get("moves") or {}
    if mv.get("planned"):
        print("planned moves present: " + "、".join(m["name"] for m in mv["planned"] if m["id"] not in {x["id"] for x in mv["missing"]}))
        print("planned moves MISSING: " + ("、".join(m["name"] for m in mv["missing"]) or "none"))
    if mv.get("unusual"):
        print("moves you rarely use: " + "、".join(f"{m['name']}({int(m['rate'] * 100)}%)" for m in mv["unusual"]))


def cmd_log_draft(a, tracker, kw):
    text = _read_text_arg(a.draft_file, a.text)
    root = Path(kw["data_root"]) if kw.get("data_root") else Path(tracker).parent
    ids = [x for x in (a.exemplar_ids or "").split(",") if x]
    did = api.log_draft(root, {"brief": a.brief or "", "format": a.format, "text": text, "exemplar_ids": ids,
                               "source": a.source})
    print(did)


def cmd_learn(a, tracker, kw):
    root = Path(kw["data_root"]) if kw.get("data_root") else Path(tracker).parent
    draft = _read_text_arg(a.draft_file) if a.draft_file else None
    final = _read_text_arg(a.final_file) if a.final_file else None
    if (draft is None) != (final is None):
        raise SystemExit("learn: pass both --draft-file and --final-file, or neither")
    out = api.learn(tracker, root, draft, final)
    if a.json:
        return _dump(out)
    print(f"new edits: {out['new_edits']}  unmatched drafts: {out['unmatched_drafts']}")
    for line in out["learned"]:
        print(line)


def cmd_eval(a, tracker, kw):
    pairs = json.loads(Path(a.pairs).read_text(encoding="utf-8")) if a.pairs else None
    imps = None
    if a.impostors_file:
        imps = [t for t in Path(a.impostors_file).read_text(encoding="utf-8").split("\n=====\n") if t.strip()]
    out = api.evaluate(tracker, impostors=imps, pairs=pairs, **kw)
    _dump(out)


def cmd_profile(a, tracker, kw):
    out = api.profile(tracker, **kw)
    if a.json:
        return _dump(out)
    print(f"confidence={out['confidence']} posts={out['posts_count']}")
    print("habit phrases: " + "、".join(h["phrase"] for h in out["habit_phrases"][:20]))
    print(json.dumps(out["card"], ensure_ascii=False, indent=2))


def cmd_never(a, tracker, kw):
    root = Path(kw["data_root"]) if kw.get("data_root") else Path(tracker).parent
    if a.set is not None:
        _dump(api.write_never(root, a.set))
    else:
        _dump({"never": api.read_voice_file(root)["never"]})


def _root(tracker, kw):
    return Path(kw["data_root"]) if kw.get("data_root") else Path(tracker).parent


def _load_json_file(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def cmd_holdout(a, tracker, kw):
    kw = {k: v for k, v in kw.items() if k == "data_root"}
    if a.action == "init":
        out = api.holdout_init(tracker, fraction=a.fraction, seed=a.seed, force=a.force, **kw)
    elif a.action == "status":
        out = api.holdout_status(tracker, **kw)
    else:
        out = api.holdout_todo(tracker, limit=a.limit, **kw)
    _dump(out)
    return 0 if out.get("ok", True) else 1


def cmd_pairs(a, tracker, kw):
    if a.action == "todo":
        out = api.pairs_todo(tracker, limit=a.limit, **kw)
        if a.json:
            return _dump(out)
        print(f"{out['remaining']} posts lack a neutral version; showing {out['shown']}")
        for it in out["items"]:
            print(f"--- {it['post_id']} (target ~{it['target_chars']} chars)\n{it['text']}")
        return 0
    if a.action == "add":
        out = api.pairs_add(tracker, _load_json_file(a.file), **kw)
    else:
        out = api.pairs_status(tracker, **kw)
    _dump(out)
    return 0


def cmd_rules(a, tracker, kw):
    root = _root(tracker, kw)
    out = api.rules_set(tracker, _load_json_file(a.file), **kw) if a.action == "set" else api.rules_show(root)
    _dump(out)


def cmd_mind(a, tracker, kw):
    root = _root(tracker, kw)
    out = api.mind_set(tracker, _load_json_file(a.file), **kw) if a.action == "set" else api.mind_show(root)
    _dump(out)


def cmd_seed(a, tracker, kw):
    root = _root(tracker, kw)
    if a.action == "set":
        out = api.seed_set(root, _load_json_file(a.file))
        _dump(out)
        return 0 if out["ok"] else 1
    _dump(api.seed_show(root))
    return 0


def cmd_agent_pack(a, tracker, kw):
    out = api.agent_pack(tracker, max_chars=a.max_chars, **kw)
    if out.get("error"):
        print(out["error"], file=sys.stderr)
        return 1
    body = out["markdown"] if a.format == "md" else json.dumps({k: v for k, v in out.items() if k != "markdown"},
                                                              ensure_ascii=False, indent=2)
    if a.out:
        Path(a.out).write_text(body, encoding="utf-8", newline="\n")
        print(f"agent pack written: {a.out} ({len(body)} chars, basis={out['basis']}, posts={out['posts_count']})")
    else:
        print(body)
    return 0


def cmd_patrol(a, tracker, kw):
    _dump(api.patrol(tracker, _read_text_arg(a.text_file, a.text), **kw))
    return 0


def cmd_judge(a, tracker, kw):
    if a.action == "score":
        out = api.judge_score(_load_json_file(a.key), _load_json_file(a.answers))
        # Keep the latest result beside the user's data for later review.
        try:
            from voice_engine import _io
            from datetime import datetime, timezone
            _io.atomic_write_json(_root(tracker, kw) / "voice_judge.json",
                                  dict(out, scored_at=datetime.now(timezone.utc).isoformat(timespec="seconds")), backup=False)
        except Exception as exc:  # the score itself must still be printed
            print(f"note: could not store voice_judge.json ({exc})", file=sys.stderr)
        _dump(out)
        return 0
    out = api.judge_make(tracker, _load_json_file(a.pairs), a.out, k=a.k, seed=a.seed, validate=a.validate, **kw)
    _dump(out)
    return 1 if out.get("error") else 0


def main(argv=None):
    configure_utf8_stdout()
    p = argparse.ArgumentParser(prog="voice.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tracker", help=f"path to {TRACKER_NAME} (default: search the working directory)")
    p.add_argument("--out-dir", help="compiled directory (default: <tracker dir>/compiled)")
    p.add_argument("--data-root", help="directory with brand_voice.md and logs (default: tracker dir)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("build"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_build)
    s = sub.add_parser("packet")
    s.add_argument("--brief", required=True); s.add_argument("--format", choices=["single", "thread"])
    s.add_argument("--length"); s.add_argument("--k", type=int, default=4)
    s.add_argument("--max-chars", type=int, default=6000); s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_packet)
    s = sub.add_parser("check")
    s.add_argument("--draft-file", default="-"); s.add_argument("--text"); s.add_argument("--format", choices=["single", "thread"])
    s.add_argument("--plan-file", help="JSON list of move ids the draft should use")
    s.add_argument("--exemplar-id", help="derive the move plan from this corpus post")
    s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("log-draft")
    s.add_argument("--draft-file", default="-"); s.add_argument("--text"); s.add_argument("--brief")
    s.add_argument("--format"); s.add_argument("--exemplar-ids"); s.add_argument("--source", default="draft")
    s.set_defaults(fn=cmd_log_draft)
    s = sub.add_parser("learn")
    s.add_argument("--draft-file"); s.add_argument("--final-file"); s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_learn)
    s = sub.add_parser("eval")
    s.add_argument("--pairs", help="JSON list of {original, generated}")
    s.add_argument("--impostors-file", help="texts separated by a line containing only =====")
    s.set_defaults(fn=cmd_eval)
    s = sub.add_parser("profile"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_profile)
    s = sub.add_parser("never")
    s.add_argument("--set", nargs="*", help="replace the never-list with these items; omit to list")
    s.set_defaults(fn=cmd_never)

    s = sub.add_parser("holdout", help="fixed holdout of posts kept out of every learning step")
    hs = s.add_subparsers(dest="action", required=True)
    h = hs.add_parser("init"); h.add_argument("--fraction", type=float, default=0.2); h.add_argument("--seed", type=int, default=13)
    h.add_argument("--force", action="store_true")
    hs.add_parser("status")
    h = hs.add_parser("todo"); h.add_argument("--limit", type=int)
    s.set_defaults(fn=cmd_holdout)
    s = sub.add_parser("pairs", help="neutral paraphrases of the author's posts")
    ps = s.add_subparsers(dest="action", required=True)
    h = ps.add_parser("todo"); h.add_argument("--limit", type=int); h.add_argument("--json", action="store_true")
    h = ps.add_parser("add"); h.add_argument("--file", required=True)
    ps.add_parser("status")
    s.set_defaults(fn=cmd_pairs)
    for name, fn in (("rules", cmd_rules), ("mind", cmd_mind)):
        s = sub.add_parser(name)
        ss = s.add_subparsers(dest="action", required=True)
        h = ss.add_parser("set"); h.add_argument("--file", required=True)
        ss.add_parser("show")
        s.set_defaults(fn=fn)
    s = sub.add_parser("agent-pack", help="one-file Owner Voice Bundle for a personal AI agent")
    s.add_argument("--format", choices=["md", "json"], default="md"); s.add_argument("--out")
    s.add_argument("--max-chars", type=int, default=12000); s.set_defaults(fn=cmd_agent_pack)
    s = sub.add_parser("seed", help="voice seed for accounts with fewer than 10 posts")
    ss = s.add_subparsers(dest="action", required=True)
    h = ss.add_parser("set"); h.add_argument("--file", required=True)
    ss.add_parser("show")
    s.set_defaults(fn=cmd_seed)
    s = sub.add_parser("patrol", help="is a target post in your circle, and what real material backs a reply")
    s.add_argument("--text-file", default="-"); s.add_argument("--text"); s.set_defaults(fn=cmd_patrol)
    s = sub.add_parser("judge", help="blind A/B judge test (no LLM calls here)")
    js = s.add_subparsers(dest="action", required=True)
    h = js.add_parser("make"); h.add_argument("--pairs", required=True); h.add_argument("--out", required=True)
    h.add_argument("--k", type=int, default=5); h.add_argument("--seed", type=int, default=13)
    h.add_argument("--validate", action="store_true", help="real holdout post vs its neutral paraphrase")
    h = js.add_parser("score"); h.add_argument("--key", required=True); h.add_argument("--answers", required=True)
    s.set_defaults(fn=cmd_judge)

    a = p.parse_args(argv)
    kw = {}
    if a.out_dir:
        kw["out_dir"] = a.out_dir
    if a.data_root:
        kw["data_root"] = a.data_root
    tracker = find_tracker(a.tracker)
    if a.cmd in ("log-draft", "learn", "never"):
        kw2 = {k: v for k, v in kw.items() if k == "data_root"}
    else:
        kw2 = kw
    rc = a.fn(a, tracker, kw2)
    return rc if isinstance(rc, int) else 0


if __name__ == "__main__":
    raise SystemExit(main())
