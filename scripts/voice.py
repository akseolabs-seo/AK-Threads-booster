#!/usr/bin/env python3
"""AK-Threads-Booster voice CLI: build / packet / check / log-draft / learn / eval / profile / never.

Examples:
    python scripts/voice.py build
    python scripts/voice.py packet --brief "SEO 演算法更新的看法" --format single
    python scripts/voice.py check --draft-file draft.txt
    python scripts/voice.py learn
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
    out = api.check(tracker, text, fmt=a.format, **kw)
    if a.json:
        return _dump(out)
    pct = out["percentile"]
    print(f"verdict: {out['verdict']}  score: {out['score']}  percentile: {pct}  confidence: {out['confidence']}")
    print(f"copy-leak: {out['copy_leak']['max_ratio']:.0%} ({out['copy_leak']['post_id']})")
    for f in out["flags"]:
        span = f["span"]
        frag = f" 「{text[span[0]:span[1]]}」" if span else ""
        print(f"- [{f['severity']}] {f['kind']}: {f['message']}{frag}")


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
    a.fn(a, tracker, kw2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
