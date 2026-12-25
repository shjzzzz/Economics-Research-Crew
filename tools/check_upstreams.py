#!/usr/bin/env python3
"""Multi-upstream update tracker for Economics Research Crew (ERC).

Pure standard library, zero LLM quota. Runs the same adaptive check as
check_ars_updates.py over every tracked upstream and emits one design-pattern
adoption brief. Detection only: adopting a change is always a reviewed, native
rewrite (see each manifest's license and policy fields).

Upstream evolution layer (all under tools/upstreams/):
  <name>.json            one manifest per upstream (baseline, adopted / candidate / excluded patterns);
                         adding a 4th, 5th ... upstream = adding one manifest, no code change
  reviews/<name>-<date>.md  the written evaluation of one audit (fixed table, see reviews/README.md);
                         mark-audited refuses to move a baseline without one that names the new SHA
  adopted_patterns[].tests  test anchors (verbatim test names, or eval:<scenario id>) that prove each
                         adopted pattern still works; verify fails when an anchor no longer exists

Usage:
  python tools/check_upstreams.py list
  python tools/check_upstreams.py check [--repo NAME] [--mock JSON] [--out FILE] [--json]
  python tools/check_upstreams.py verify [--json]        offline: manifests, reviews and test anchors
  python tools/check_upstreams.py mark-audited --repo NAME --sha SHA [--tag TAG] [--note TEXT]

Exit codes:
  0  every checked upstream is up to date (or mark-audited / verify succeeded)
  1  a fetch failed and nothing else was found (transient; do not open an issue); verify found errors
  2  at least one upstream has updates (brief emitted)
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_ars_updates as cau  # noqa: E402

ROOT = os.path.dirname(HERE)
EXTRA_DIR = os.path.join(HERE, "upstreams")
REVIEW_DIR = os.path.join(EXTRA_DIR, "reviews")
TESTS_DIR = os.path.join(ROOT, "tests")
VERDICTS = ("ADOPT", "ADAPT", "INSPIRE", "REJECT")


def manifests():
    out = {}
    for p in sorted(glob.glob(os.path.join(EXTRA_DIR, "*.json"))):
        out[os.path.splitext(os.path.basename(p))[0]] = p
    return out


def pick(repo):
    allm = manifests()
    if not repo:
        return allm
    if repo not in allm:
        sys.exit("未知上游 %r；可选：%s" % (repo, ", ".join(sorted(allm))))
    return {repo: allm[repo]}


def cmd_list(a):
    for name, path in manifests().items():
        m = cau.load_json(path)
        print("%-22s %-14s 基线 %s %s  %s" % (name, m.get("license", ""), m.get("last_audited_tag") or "-",
                                             m.get("last_audited_sha", "")[:8], m["repo"]))
    return 0


def cmd_check(a):
    chosen = pick(a.repo)
    if a.mock and len(chosen) != 1:
        sys.exit("--mock 只能与 --repo 同用")
    results, briefs, errors = {}, [], {}
    for name, path in chosen.items():
        m = cau.load_json(path)
        try:
            res, md = cau.evaluate(m, a.mock)
        except SystemExit as exc:  # fetch_upstream exits on network errors
            errors[name] = str(exc)
            continue
        results[name] = res
        if md:
            briefs.append(md)
    any_updates = bool(briefs)
    if briefs and errors:
        briefs.append("## 抓取失败的上游（本次未检查）\n" + "\n".join("- `%s`：%s" % (n, msg) for n, msg in errors.items()))
    if a.out and briefs:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n\n---\n\n".join(briefs))
    if a.json:
        print(json.dumps({"any_updates": any_updates, "upstreams": results, "errors": errors},
                         ensure_ascii=False, indent=2))
    else:
        for name, res in results.items():
            if res["up_to_date"]:
                print("已是最新：%s（基线 %s %s）" % (name, res["baseline_tag"] or "-", res["baseline_sha"][:8]))
        if briefs:
            print("\n\n---\n\n".join(briefs))
        for name, msg in errors.items():
            print("获取失败：%s：%s" % (name, msg), file=sys.stderr)
    if any_updates:
        return 2
    return 1 if errors else 0


def reviews_for(name, sha=None):
    """Review files of one upstream; with sha, only those that name its first 8 characters."""
    out = []
    for p in sorted(glob.glob(os.path.join(REVIEW_DIR, name + "-*.md"))):
        if re.fullmatch(re.escape(name) + r"-\d{4}-\d{2}-\d{2}\.md", os.path.basename(p)):
            if sha is None or sha[:8].lower() in open(p, encoding="utf-8-sig").read().lower():
                out.append(p)
    return out


def review_problems(path):
    """A review must carry the evaluation table: at least one row whose verdict is ADOPT/ADAPT/INSPIRE/REJECT."""
    text = open(path, encoding="utf-8-sig").read()
    rows = [l for l in text.splitlines() if l.startswith("|") and not re.match(r"^\|\s*:?-", l)]
    if not any(re.search(r"\|\s*(%s)\s*\|" % "|".join(VERDICTS), r) for r in rows):
        return ["评估表里没有一行写明结论（%s）" % "/".join(VERDICTS)]
    return []


def cmd_mark(a):
    path = pick(a.repo)[a.repo]
    found = reviews_for(a.repo, a.sha)
    if not found:
        sys.exit("没有找到 tools/upstreams/reviews/%s-<日期>.md（须含 %s）：先写本次评估记录（格式见 reviews/README.md），再前移基线。"
                 % (a.repo, a.sha[:8]))
    bad = review_problems(found[-1])
    if bad:
        sys.exit("%s：%s" % (os.path.relpath(found[-1], ROOT), "；".join(bad)))
    return cau.cmd_mark(SimpleNamespace(manifest=path, tag=a.tag, sha=a.sha, note=a.note))


def test_corpus():
    """Every test name source under tests/ as one string, plus the eval scenario ids."""
    texts = []
    for p in glob.glob(os.path.join(TESTS_DIR, "**", "*"), recursive=True):
        if os.path.isfile(p) and p.endswith((".ps1", ".py", ".json")) and os.sep + "fixtures" + os.sep not in p:
            texts.append(open(p, encoding="utf-8-sig", errors="replace").read())
    sc = os.path.join(TESTS_DIR, "evals", "scenarios.json")
    data = cau.load_json(sc) if os.path.isfile(sc) else []
    ids = {s.get("id") for s in (data.get("scenarios", []) if isinstance(data, dict) else data)}
    return "\n".join(texts), ids


def pattern_ids(m):
    return {p["id"] for k, v in m.items() if k.endswith("_patterns") and isinstance(v, list)
            for p in v if isinstance(p, dict) and p.get("id")}


def dropped_ids(path, m):
    """Ids recorded in HEAD but gone from the working copy: a record was overwritten instead of extended."""
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    try:
        old = subprocess.run(["git", "-C", ROOT, "show", "HEAD:" + rel], capture_output=True)
        if old.returncode:
            return set()  # new file, or not a git checkout
        return pattern_ids(json.loads(old.stdout.decode("utf-8-sig"))) - pattern_ids(m)
    except (OSError, ValueError):
        return set()


def cmd_verify(a):
    """Offline consistency check of the evolution layer."""
    corpus, scen = test_corpus()
    errors, warnings, rows = [], [], {}
    for name, path in manifests().items():
        m = cau.load_json(path)
        for k in ("repo", "license", "policy", "last_audited_sha"):
            if not m.get(k):
                errors.append("%s：清单缺少 %s" % (name, k))
        gone = dropped_ids(path, m)
        if gone:
            errors.append("%s：比 HEAD 少了记录 %s（只能追加或在各 *_patterns 间移动）" % (name, "、".join(sorted(gone))))
        stats = {"adopted": 0, "tested": 0, "untested": 0}
        for p in m.get("adopted_patterns", []):
            stats["adopted"] += 1
            if not isinstance(p, dict) or not p.get("id"):
                errors.append("%s：adopted_patterns 的条目须是带 id 的对象：%r" % (name, p))
                continue
            if "tests" not in p:
                errors.append("%s/%s：没有 tests 字段（写测试锚点，或 tests: [] 加 untested 说明理由）" % (name, p["id"]))
                continue
            if not p["tests"]:
                stats["untested"] += 1
                if p.get("untested"):
                    warnings.append("%s/%s：没有自动测试（%s）" % (name, p["id"], p["untested"]))
                else:
                    errors.append("%s/%s：tests 为空却没有 untested 理由" % (name, p["id"]))
                continue
            missing = [t for t in p["tests"]
                       if not (t[5:] in scen if re.fullmatch(r"eval:[\w-]+", t) else t in corpus)]
            if missing:
                errors.append("%s/%s：测试锚点在 tests/ 里找不到：%s" % (name, p["id"], "；".join(missing)))
            else:
                stats["tested"] += 1
        revs = reviews_for(name)
        for r in revs:
            errors += ["%s：%s" % (os.path.relpath(r, ROOT), x) for x in review_problems(r)]
        if not reviews_for(name, m.get("last_audited_sha", "")):
            warnings.append("%s：当前基线 %s 没有评估记录（早于评估记录制度的旧基线；下次审计补上）"
                            % (name, m.get("last_audited_sha", "")[:8]))
        rows[name] = dict(stats, reviews=len(revs))
    if a.json:
        print(json.dumps({"upstreams": rows, "errors": errors, "warnings": warnings}, ensure_ascii=False, indent=2))
    else:
        for name, s in rows.items():
            print("%-22s 已采纳 %d（有测试 %d，无测试 %d），评估记录 %d 份"
                  % (name, s["adopted"], s["tested"], s["untested"], s["reviews"]))
        for w in warnings:
            print("提示：" + w)
        for e in errors:
            print("错误：" + e)
        print("verify：%s" % ("通过" if not errors else "%d 个错误" % len(errors)))
    return 1 if errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("list")
    pl.set_defaults(f=cmd_list)
    pc = sub.add_parser("check")
    pc.add_argument("--repo", help="check one upstream by name; default is all")
    pc.add_argument("--mock", help="Offline JSON fixture with {releases:[], commits:[]} (needs --repo)")
    pc.add_argument("--out", help="Write the combined Markdown brief to this path")
    pc.add_argument("--json", action="store_true")
    pc.set_defaults(f=cmd_check)
    pv = sub.add_parser("verify")
    pv.add_argument("--json", action="store_true")
    pv.set_defaults(f=cmd_verify)
    pm = sub.add_parser("mark-audited")
    pm.add_argument("--repo", required=True)
    pm.add_argument("--sha", required=True)
    pm.add_argument("--tag", default=None, help="release tag; omit for upstreams without releases")
    pm.add_argument("--note")
    pm.set_defaults(f=cmd_mark)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    sys.exit(main())
