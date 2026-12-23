#!/usr/bin/env python3
"""Where Claude Code usage goes, read from the local session logs. Offline, read-only, standard library only.

  usage_report.py [--root DIR ...] [--match TEXT] [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--json FILE]
  usage_report.py --selftest

Amounts are API list prices (PRICES below), not a bill. Run it for two periods to compare before and after a change.
Input that had to be sent again in full is attributed to its cause: compaction, model switch, idle time, or other.
The logs may be deleted by Claude Code after a while, so save a baseline with --json.
"""
import argparse
import collections
import datetime
import glob
import json
import os
import statistics
import sys
import tempfile

# USD per million tokens: input, cache read, output. Cache writes cost 1.25x (5 min) or 2x (1 h) the input price.
PRICES = {"fable": (8, .2, 40), "opus": (4, .2, 20), "sonnet": (2, .1, 10), "haiku": (.1, .01, .5)}
LABELS = {"read": "重读上下文", "append": "正常新增内容", "output": "模型输出", "first": "会话首次加载", "compact": "压缩后重建",
          "idle": "闲置超过 1 小时后重建", "switch": "换模型后重建", "other": "其他整段重发"}
REBUILD_MIN = 30000  # tokens sent again before a call counts as a rebuild


def default_roots():
    home = os.path.expanduser("~")
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    return [os.path.join(d, "projects") for d in ([cfg] if cfg else []) + [os.path.join(home, ".claude")]]


def log_files(roots, match):
    seen = {}
    for r in roots:
        for f in glob.glob(os.path.join(r, "**", "*.jsonl"), recursive=True):
            if match.lower() in f.lower():
                seen.setdefault(os.path.realpath(f), f)
    return sorted(seen.values())


def stamp(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def collect(files, since="", until="9999"):
    usd, n, ctx, done = collections.Counter(), collections.Counter(), [], set()
    for f in files:
        prev = model = last = None
        compact = False
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(o, dict):
                    continue
                if o.get("subtype") == "compact_boundary":
                    compact = True
                m, ts = o.get("message"), o.get("timestamp") or ""
                if o.get("type") != "assistant" or not isinstance(m, dict) or not ts:
                    continue
                price = next((p for k, p in PRICES.items() if k in str(m.get("model"))), None)
                if price is None or m.get("id") in done:  # one call is logged once per content block
                    continue
                done.add(m.get("id"))
                u = m.get("usage") or {}
                rd, wr, raw, out = (u.get(k) or 0 for k in ("cache_read_input_tokens", "cache_creation_input_tokens", "input_tokens", "output_tokens"))
                hour = (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
                now = stamp(ts)
                if prev is None:
                    why = "first"
                elif wr + raw > REBUILD_MIN and rd < 0.6 * prev:
                    why = "compact" if compact else "switch" if model != m.get("model") else "idle" if now - last > 3600 else "other"
                else:
                    why = "append"
                prev, model, last, compact = rd + wr + raw, m.get("model"), now, False
                if not since <= ts[:10] <= until:
                    continue
                n["calls"] += 1
                n[why] += 1
                ctx.append(prev)
                usd[why] += (hour * 2 + (wr - hour) * 1.25 + raw) * price[0] / 1e6
                usd["read"] += rd * price[1] / 1e6
                usd["output"] += out * price[2] / 1e6
    return {"calls": n["calls"], "median_context": int(statistics.median(ctx)) if ctx else 0, "usd_total": round(sum(usd.values()), 2),
            "usd": {k: round(usd[k], 2) for k in LABELS}, "events": {k: n[k] for k in LABELS if k not in ("read", "output")}}


def show(r):
    print("调用 %d 次；每次上下文中位数 %d token；按标价合计 $%.2f（不是账单）" % (r["calls"], r["median_context"], r["usd_total"]))
    for k, v in sorted(r["usd"].items(), key=lambda x: -x[1]):
        print("  %-14s $%9.2f  %5.1f%%%s" % (LABELS[k], v, 100 * v / (r["usd_total"] or 1), "  （%d 次）" % r["events"][k] if k in r["events"] else ""))


def selftest():
    def call(i, minute, model="claude-opus-x", rd=0, wr=0, out=0):
        return json.dumps({"type": "assistant", "timestamp": "2026-01-01T%02d:%02d:00Z" % divmod(minute, 60), "message": {
            "id": i, "model": model, "usage": {"cache_read_input_tokens": rd, "cache_creation_input_tokens": wr, "output_tokens": out}}})
    rows = [call("a", 0, wr=100000, out=1000), call("a", 0, wr=100000, out=1000), call("b", 1, rd=100000, wr=1000),
            call("c", 90, wr=101000), call("d", 91, "claude-sonnet-x", wr=101000), json.dumps({"type": "system", "subtype": "compact_boundary"}),
            call("e", 92, "claude-sonnet-x", rd=10000, wr=40000), "not json"]
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "s.jsonl"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(rows))
        r = collect(log_files([d], ""))
        assert r["calls"] == 5, r
        assert r["events"] == {"append": 1, "first": 1, "compact": 1, "idle": 1, "switch": 1, "other": 0}, r
        assert r["usd"]["first"] == 0.5 and r["usd"]["output"] == 0.02 and r["usd"]["read"] == 0.02, r
        assert collect(log_files([d], ""), since="2026-01-02")["calls"] == 0
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", action="append", help="log folder (default: the projects folder of the current Claude Code profile)")
    ap.add_argument("--match", default="", help="only logs whose path contains this text, such as a project name")
    ap.add_argument("--since", default="")
    ap.add_argument("--until", default="9999")
    ap.add_argument("--json", help="also save the numbers to this file")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    r = collect(log_files(a.root or default_roots(), a.match), a.since, a.until)
    show(r)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(dict(r, since=a.since, until=a.until, match=a.match), fh, ensure_ascii=False, indent=2)
        print("已保存：" + a.json)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
