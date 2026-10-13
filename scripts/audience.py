#!/usr/bin/env python3
"""AK-Threads-Booster virtual audience CLI.

Scripts count, store, validate and score; an LLM agent does the language work and
hands JSON to the validators here.  Nothing in this CLI calls a model.

    audience.py coverage
    audience.py labels todo [--limit N] [--json]
    audience.py labels add --file F
    audience.py labels status
    audience.py agents todo [--json]
    audience.py agents set --file F
    audience.py agents show
    audience.py brief --draft-file F [--json] [--as-of ISO] [--exclude-id ID] [--topics a,b]
    audience.py record --draft-file F --result R [--as-of ISO] [--exclude-id ID]
    audience.py review
    audience.py loo make --n N --out DIR [--seed S] [--min-history H] [--key-out K]
    audience.py loo score --key K --answers A

Global options: --tracker PATH (default: search the working directory, or $AKB_TRACKER),
--data-root DIR (default: the tracker's directory).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _atomic import configure_utf8_stdout  # noqa: E402
from audience_engine import api  # noqa: E402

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
    return direct  # missing: the API degrades to empty coverage


def dump(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def read_json_file(path):
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except ValueError as exc:
        raise SystemExit(f"{path}: not valid JSON ({exc})")


def read_text_file(path):
    return sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")


def topics_arg(a):
    return [t.strip() for t in (getattr(a, "topics", None) or "").split(",") if t.strip()]


def cmd_coverage(a, t, kw):
    dump(api.coverage(t, **kw))


def cmd_labels(a, t, kw):
    if a.sub == "todo":
        out = api.labels_todo(t, limit=a.limit, **kw)
        if a.json:
            return dump(out)
        print(f"{out['pending']} comments to label ({out['labelled']}/{out['total']} done)")
        for it in out["items"]:
            print(f"- {it['utterance_id']} [{it['handle'] or '?'}] {it['text'][:100]!r}")
        print(out["instructions"])
    elif a.sub == "add":
        out = api.labels_add(t, read_json_file(a.file), **kw)
        dump(out)
        return 1 if out["rejected"] and not out["accepted"] else 0
    else:
        out = api.labels_status(t, **kw)
        if a.json:
            return dump(out)
        print(f"labelled {out['labelled']}/{out['total']} reader comments (pending {out['pending']}, "
              f"stale {out['stale_or_orphaned']}); confidence {out['coverage']['confidence']}")
        print("counts: " + ", ".join(f"{k}={v}" for k, v in out["counts"].items()))
        c = out["coverage"]
        print(f"coverage: {c['reader_comments']} comments, {c['handles']} handles, "
              f"{c['posts_with_reader_text']}/{c['posts_total']} posts, author-own excluded {c['author_own_excluded']}")
        if c.get("bias_note"):
            print("bias: " + c["bias_note"])


def cmd_agents(a, t, kw):
    if a.sub == "todo":
        return dump(api.agents_todo(t, **kw))
    if a.sub == "set":
        out = api.agents_set(t, read_json_file(a.file), **kw)
        dump(out)
        return 0 if out["ok"] else 1
    dump(api.agents_show(t, **kw))


def cmd_brief(a, t, kw):
    out = api.brief(t, read_text_file(a.draft_file), as_of=a.as_of, exclude_id=a.exclude_id, topics=topics_arg(a), **kw)
    if a.json or "error" in out:
        dump(out)
        return 1 if "error" in out else 0
    b = out["baseline_call"]
    print(f"hook: {out['draft']['hook']['first_60']!r}")
    print(f"baseline call: {b['tier']} (n={b['n']}, median rel views {b['median_rel_views']}); "
          f"account median views {out['baseline']['median_views']} over n={out['baseline']['n']}")
    print(f"confidence: {out['confidence']['tier']} ({'; '.join(out['confidence']['reasons'])})")
    for name in ("nearest_neighbors", "top_quartile_analogs"):
        print(f"{name}:")
        for n in out[name]:
            print(f"  - {n['id']} sim={n['similarity']} rel_views={n['rel_views']} tier={n['rel_tier']} {n['excerpt']!r}")
    f = out["recent_fatigue_set"]
    print(f"recent fatigue: max text cosine {f['max_text_cosine']} ({f['n_similar']} of {len(f['posts'])} similar)")
    for c in out["caps"]:
        print(f"cap: {c['dimension']} <= {c['max']} [{c['rule']}] {c['reason']}")


def cmd_record(a, t, kw):
    out = api.record(t, read_text_file(a.draft_file), read_json_file(a.result), as_of=a.as_of,
                     exclude_id=a.exclude_id, topics=topics_arg(a), **kw)
    dump(out)
    return 0 if out.get("ok") else 1


def cmd_review(a, t, kw):
    out = api.review(t, **kw)
    if a.json:
        return dump(out)
    ta, ba = out["tercile_accuracy"], out["baseline_accuracy"]
    print(f"runs {out['runs']}, paired {out['paired']}, scored {out['scored']}")
    if ta["n"]:
        print(f"agents {ta['k']}/{ta['n']} [{ta['lo']}-{ta['hi']}]  baseline {ba['k']}/{ba['n']} [{ba['lo']}-{ba['hi']}]")
        print("errors: " + ", ".join(f"{k}={v}" for k, v in out["error_types"].items()))
    print(out["note"])


def cmd_loo(a, t, kw):
    if a.sub == "make":
        out = api.loo_make(t, a.n, a.out, seed=a.seed, min_history=a.min_history, key_out=a.key_out, **kw)
        return dump(out)
    out = api.loo_score(Path(a.key), Path(a.answers))
    # Keep the latest backtest beside the user's data so the panel can show it.
    try:
        from audience_engine import _util
        from datetime import datetime, timezone
        root = Path(kw["data_root"]) if kw.get("data_root") else Path(t).parent
        _util.atomic_write_json(root / "audience_loo.json",
                                dict(out, scored_at=datetime.now(timezone.utc).isoformat(timespec="seconds")), backup=False)
    except Exception as exc:  # the score itself must still be printed
        print(f"note: could not store audience_loo.json ({exc})", file=sys.stderr)
    if a.json:
        return dump(out)
    if not out["ok"]:
        dump(out)
        return 1
    print(f"n={out['n']}")
    for name, w in out["tercile_accuracy"].items():
        print(f"tercile {name}: {w['k']}/{w['n']} = {w['p']:.0%} [{w['lo']:.0%}-{w['hi']:.0%}]")
    for name, w in out["pairwise_ranking_accuracy"].items():
        if w["n"]:
            print(f"pairwise {name}: {w['p']:.0%} [{w['lo']:.0%}-{w['hi']:.0%}] over {w['n']} pairs")
    md = out["comment_mix_distance"]
    if md["n"]:
        print(f"comment-mix distance (lower is better): {md['mean_total_variation']} over {md['n']} items")
    for p in out["problems"]:
        print("problem: " + p)
    print(out["conclusion"])


def main(argv=None):
    configure_utf8_stdout()
    p = argparse.ArgumentParser(prog="audience.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tracker")
    p.add_argument("--data-root")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("coverage"); s.set_defaults(fn=cmd_coverage)

    s = sub.add_parser("labels"); ls = s.add_subparsers(dest="sub", required=True); s.set_defaults(fn=cmd_labels)
    x = ls.add_parser("todo"); x.add_argument("--limit", type=int); x.add_argument("--json", action="store_true")
    x = ls.add_parser("add"); x.add_argument("--file", required=True)
    x = ls.add_parser("status"); x.add_argument("--json", action="store_true")

    s = sub.add_parser("agents"); ags = s.add_subparsers(dest="sub", required=True); s.set_defaults(fn=cmd_agents)
    x = ags.add_parser("todo"); x.add_argument("--json", action="store_true")
    x = ags.add_parser("set"); x.add_argument("--file", required=True)
    ags.add_parser("show")

    s = sub.add_parser("brief"); s.add_argument("--draft-file", required=True); s.add_argument("--json", action="store_true")
    s.add_argument("--as-of"); s.add_argument("--exclude-id"); s.add_argument("--topics"); s.set_defaults(fn=cmd_brief)
    s = sub.add_parser("record"); s.add_argument("--draft-file", required=True); s.add_argument("--result", required=True)
    s.add_argument("--as-of"); s.add_argument("--exclude-id"); s.add_argument("--topics"); s.set_defaults(fn=cmd_record)
    s = sub.add_parser("review"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_review)

    s = sub.add_parser("loo"); lo = s.add_subparsers(dest="sub", required=True); s.set_defaults(fn=cmd_loo)
    x = lo.add_parser("make"); x.add_argument("--n", type=int, required=True); x.add_argument("--out", required=True)
    x.add_argument("--seed", type=int, default=0); x.add_argument("--min-history", type=int, default=8); x.add_argument("--key-out")
    x = lo.add_parser("score"); x.add_argument("--key", required=True); x.add_argument("--answers", required=True)
    x.add_argument("--json", action="store_true")

    a = p.parse_args(argv)
    kw = {"data_root": a.data_root} if a.data_root else {}
    tracker = find_tracker(a.tracker)
    rc = a.fn(a, tracker, kw if a.cmd != "loo" or a.sub == "make" else {})
    return int(rc or 0)


if __name__ == "__main__":
    raise SystemExit(main())
