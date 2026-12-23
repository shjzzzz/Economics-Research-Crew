#!/usr/bin/env python3
"""Blind comparison of two ways of producing the same text, such as the full workflow and a plain prompt. Offline, no model calls.

  blind_eval.py add DIR --case ID --arm full=FILE --arm plain=FILE [--cost full=1.8 --cost plain=1.3]
  blind_eval.py report DIR [--min-cases 5]
  blind_eval.py --selftest

add     copies the two files to DIR/<ID>/X.* and Y.* in random order and appends an empty row to DIR/scores.csv.
        Which file is which goes to DIR/_key.json: do not open it before scoring.
scores  better: X, Y or tie. id_errors_*: identification or inference errors. cite_errors_*: wrong or unsupported citations.
        edit_minutes_*: minutes you needed to make the text usable.
report  unblinds the scored rows: wins, exact two-sided sign test, mean errors, edit time and cost per arm.
"""
import argparse
import csv
import json
import math
import os
import random
import shutil
import sys
import tempfile

METRICS = ("id_errors", "cite_errors", "edit_minutes")
FIELDS = ["case", "better"] + ["%s_%s" % (m, s) for m in METRICS for s in "XY"] + ["note"]


def load_key(d):
    p = os.path.join(d, "_key.json")
    if not os.path.isfile(p):
        return {}
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def pairs(items, what):
    out = dict(i.split("=", 1) for i in items if "=" in i)
    if len(out) != len(items):
        sys.exit("%s 要写成 名称=值，且名称不能重复" % what)
    return out


def add(d, case, arms, costs):
    key = load_key(d)
    if len(arms) != 2:
        sys.exit("需要恰好两个 --arm")
    if case in key:
        sys.exit("案例已存在：%s" % case)
    if key and set(next(iter(key.values()))["arms"].values()) != set(arms):
        sys.exit("两组名称要与已有案例一致")
    if len({os.path.splitext(f)[1].lower() for f in arms.values()}) != 1:
        sys.exit("两个文件的扩展名要相同，否则会暴露来源")
    names = random.SystemRandom().sample(sorted(arms), 2)
    os.makedirs(os.path.join(d, case))
    for side, name in zip("XY", names):
        shutil.copyfile(arms[name], os.path.join(d, case, side + os.path.splitext(arms[name])[1]))
    key[case] = {"arms": dict(zip("XY", names)), "cost": {k: float(v) for k, v in costs.items()}}
    with open(os.path.join(d, "_key.json"), "w", encoding="utf-8") as fh:
        json.dump(key, fh, ensure_ascii=False, indent=1)
    p = os.path.join(d, "scores.csv")
    new = not os.path.isfile(p)
    with open(p, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        if new:
            w.writeheader()
        w.writerow({"case": case})


def sign_p(a, b):
    n = a + b
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2 ** n) if n else 1.0


def report(d, min_cases=5):
    key = load_key(d)
    with open(os.path.join(d, "scores.csv"), encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("better") or "").strip()]
    if not key or not rows:
        sys.exit("还没有打分：先在 scores.csv 填 better 一列")
    arms = sorted(next(iter(key.values()))["arms"].values())
    wins, ties, vals = dict.fromkeys(arms, 0), 0, {(a, m): [] for a in arms for m in METRICS + ("cost",)}
    for r in rows:
        k, b = key.get(r["case"]), r["better"].strip().upper()
        if k is None or b not in ("X", "Y", "TIE"):
            sys.exit("scores.csv 有无法识别的行：%s / %s" % (r["case"], r["better"]))
        if b == "TIE":
            ties += 1
        else:
            wins[k["arms"][b]] += 1
        for s, a in k["arms"].items():
            for m in METRICS:
                if (r.get("%s_%s" % (m, s)) or "").strip():
                    vals[a, m].append(float(r["%s_%s" % (m, s)]))
            if a in k["cost"]:
                vals[a, "cost"].append(k["cost"][a])
    p = sign_p(*wins.values())
    res = {"cases": len(rows), "wins": wins, "ties": ties, "p": round(p, 4),
           "means": {a: {m: round(sum(vals[a, m]) / len(vals[a, m]), 3) for m in METRICS + ("cost",) if vals[a, m]} for a in arms}}
    if len(rows) < min_cases:
        res["verdict"] = "案例太少（%d < %d），不下结论" % (len(rows), min_cases)
    elif p < 0.05:
        res["verdict"] = "%s 明显更好" % max(wins, key=wins.get)
    else:
        res["verdict"] = "没有证据表明哪一组更好；若其中一组更贵，应精简它"
    return res


def selftest():
    with tempfile.TemporaryDirectory() as t:
        for n, s in (("a.md", "AAA"), ("b.md", "BBB")):
            with open(os.path.join(t, n), "w") as fh:
                fh.write(s)
        d = os.path.join(t, "set")
        for i in range(6):
            add(d, "c%d" % i, {"full": os.path.join(t, "a.md"), "plain": os.path.join(t, "b.md")}, {"full": "2", "plain": "1"})
        with open(os.path.join(d, "scores.csv"), encoding="utf-8-sig") as fh:
            blind = fh.read()
        assert "full" not in blind and "plain" not in blind and sorted(os.listdir(os.path.join(d, "c0"))) == ["X.md", "Y.md"]
        key = load_key(d)
        with open(os.path.join(d, "scores.csv"), "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, FIELDS)
            w.writeheader()
            for c, k in key.items():
                s = next(s for s, a in k["arms"].items() if a == "full")
                with open(os.path.join(d, c, s + ".md")) as f2:
                    assert f2.read() == "AAA"
                w.writerow({"case": c, "better": s.lower(), "id_errors_" + s: 0, "id_errors_" + ("Y" if s == "X" else "X"): 2})
        r = report(d)
        assert r["wins"] == {"full": 6, "plain": 0} and r["p"] == 0.0312 and r["verdict"].startswith("full"), r
        assert r["means"]["plain"]["id_errors"] == 2 and r["means"]["full"]["cost"] == 2, r
        assert "不下结论" in report(d, 7)["verdict"] and sign_p(3, 3) == 1.0
    print("selftest ok")


def main():
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("add")
    p.add_argument("dir")
    p.add_argument("--case", required=True)
    p.add_argument("--arm", action="append", required=True)
    p.add_argument("--cost", action="append", default=[])
    p = sp.add_parser("report")
    p.add_argument("dir")
    p.add_argument("--min-cases", type=int, default=5)
    a = ap.parse_args()
    if a.cmd == "add":
        add(a.dir, a.case, pairs(a.arm, "--arm"), pairs(a.cost, "--cost"))
        print("已加入 %s；打分填 %s，打分前不要打开 _key.json" % (a.case, os.path.join(a.dir, "scores.csv")))
    else:
        print(json.dumps(report(a.dir, a.min_cases), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
