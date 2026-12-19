#!/usr/bin/env python3
"""Evolution report: turn the vault's own usage records into ranked improvement proposals for skills and agents.

Standard library only; no model calls, no network, read-only unless --write. Findings are proposals: a skill or
agent changes only after the researcher has reviewed the report (same governance as tools/upstreams reviews).

  report [--since YYYY-MM-DD] [--json] [--write] [--min N]
      reads Meta/run-ledger.jsonl (agent stops / fails, dispatches, gates, verify, results verify, spec log,
      cite add, refine record), Meta/memory/lessons.md + rules.md and Meta/constraints.md (researcher corrections,
      mapped to skills through routing-triggers.json), and paper_tools layout check. Signals with fewer than
      --min events (default 3) are listed as "insufficient data". --write saves Meta/evolution/<date>.md.
"""
import argparse
import collections
import datetime
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import orchestrator as orc  # noqa: E402

ROOT = os.path.basename(os.path.dirname(HERE))  # .claude or .agents
TRIGGERS = os.path.join(os.path.dirname(HERE), "routing-triggers.json")
MEMORY_FILES = ("Meta/memory/lessons.md", "Meta/memory/rules.md", "Meta/constraints.md")
LONG_REPORT_CHARS = 20000
LONG_RUN_MS = 15 * 60 * 1000
FAIL_CATEGORY_HINTS = {
    "context": "根因偏向上下文缺失（context）：补齐该 Agent/Skill 的前置读取或 `.claude/rules/` 路径规则",
    "tool": "根因偏向工具/脚本缺陷（tool）：在对应 CLI 脚本修复根因并补充离线回归夹具",
    "permission": "根因偏向权限/路径边界（permission）：核对 `protect_raw` / `orchestrator_guard` 规则或交接单写入范围",
    "data": "根因偏向数据/样本问题（data）：在 S5 前置检查或 `Meta/domains/microdata.md` 固化数据审计项",
    "spec": "根因偏向设定/分析计划不清（spec）：细化 `Templates/analysis-plan.md` 与交接契约",
}


def skill_file(name):
    return "%s/skills/%s/SKILL.md" % (ROOT, name)


def agent_file(name):
    return "%s/agents/%s.md" % (ROOT, name)


def stage_owners(cfg):
    """{stage id: [skill files]} from the owner strings (`/econometric-analysis (econometrics-agent)`)."""
    return {s["id"]: [skill_file(m) for m in re.findall(r"/([a-z][a-z0-9-]+)", s.get("owner", ""))] or
            [skill_file("research-pipeline")] for s in cfg["stages"]}


def read_ledger(vault, since):
    rows = []
    for e in orc.ledger_read(vault):
        if since and str(e.get("ts", ""))[:10] < since:
            continue
        rows.append(e)
    return rows


def memory_entries(vault):
    """[(file, line no, text)] for list items / headings in the researcher-correction files."""
    out = []
    for rel in MEMORY_FILES:
        p = os.path.join(vault, rel)
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8-sig", errors="replace") as fh:
            in_fm = False
            for i, line in enumerate(fh, 1):
                s = line.strip()
                if i == 1 and s == "---":
                    in_fm = True
                    continue
                if in_fm:
                    in_fm = s != "---"
                    continue
                if re.match(r"^([-*]|\d+\.)\s+\S", s) and len(s) > 6:
                    out.append((rel, i, s))
    return out


def route_patterns():
    try:
        with open(TRIGGERS, encoding="utf-8-sig") as fh:
            routes = json.load(fh)["routes"]
    except (OSError, ValueError, KeyError):
        return []
    return [(r["skill"], re.compile("|".join(r["patterns"]), re.I)) for r in routes if r.get("patterns")]


def collect(vault, since, min_n):
    cfg = orc.load_cfg()
    owners = stage_owners(cfg)
    rows = read_ledger(vault, since)
    findings, thin = [], []

    def add(target, signal, n, suggestion, evidence=()):
        findings.append({"target": target, "signal": signal, "count": n, "suggestion": suggestion,
                         "evidence": list(evidence)[:5]})

    def check(n, label):
        if n < min_n:
            if n:
                thin.append("%s（%d 次，少于 %d）" % (label, n, min_n))
            return False
        return True

    by = collections.defaultdict(list)
    for e in rows:
        by[e.get("event")].append(e)

    # A. agent failures
    fails = collections.defaultdict(list)
    own = lambda ag: os.path.isfile(os.path.join(vault, agent_file(ag)))  # project agents only, not built-ins
    for e in by["fail"]:
        if own(e.get("agent", "")):
            fails[e.get("agent")].append(e)
    for ag, es in sorted(fails.items()):
        if check(len(es), "%s 失败" % ag):
            reasons = collections.Counter(str(e.get("reason", "")).strip()[:40] for e in es).most_common(3)
            cats = collections.Counter(e.get("category") for e in es if e.get("category") in FAIL_CATEGORY_HINTS)
            top_cat = cats.most_common(1)[0][0] if cats else None
            suggestion = (FAIL_CATEGORY_HINTS[top_cat] if top_cat else
                          "把反复出现的失败原因写进该 Agent 的硬规则或交接契约的输入要求")
            ev = ["%s ×%d" % r for r in reasons]
            if cats:
                ev.append("分类：" + "，".join("%s ×%d" % c for c in cats.most_common(3)))
            add(agent_file(ag), "派发失败 %d 次" % len(es), len(es), suggestion, ev)
    # B. agent run size
    stops = collections.defaultdict(list)
    for e in by["stop"]:
        if own(e.get("agent", "")):
            stops[e.get("agent")].append(e)
    for ag, es in sorted(stops.items()):
        if not check(len(es), "%s 完成记录" % ag):
            continue
        chars = statistics.median(int(e.get("final_chars") or 0) for e in es)
        dur = statistics.median(int(e.get("duration_ms") or 0) for e in es)
        if chars > LONG_REPORT_CHARS:
            add(agent_file(ag), "汇报中位长度 %d 字（%d 次）" % (chars, len(es)), len(es),
                "收紧该 Agent 的输出格式：只回传路径、证据摘录与待决清单，长内容写文件")
        if dur > LONG_RUN_MS:
            add(agent_file(ag), "单次运行中位 %.0f 分钟（%d 次）" % (dur / 60000, len(es)), len(es),
                "交接单把任务拆小（一次一个章节 / 一组规格），或在 Skill 里写明拆分粒度")
    # C. repeated dispatches in one stage
    disp = collections.Counter((e.get("project"), e.get("stage")) for e in by["dispatch_request"])
    max_disp = cfg.get("max_stage_dispatches", 8)
    for (proj, sid), n in disp.items():
        if sid in owners and n >= max(min_n, int(max_disp * 0.75)):
            for t in owners[sid]:
                add(t, "%s 在项目 %s 派发 %d 次（上限 %d）" % (sid, proj, n, max_disp), n,
                    "该阶段反复派发，检查 Skill 的产物要求是否含糊、交接单是否缺输入")
    # D. gates: forced passes and send-backs
    forced = collections.defaultdict(list)
    back = collections.Counter()
    for e in by["gate"]:
        sid = e.get("stage")
        if e.get("forced") and e.get("unmet"):
            forced[sid].append(e)
        if e.get("decision") in ("revise", "return"):
            back[sid] += 1
    for sid, es in sorted(forced.items()):
        if sid in owners and check(len(es), "%s 强制放行" % sid):
            unmet = collections.Counter(str(u)[:40] for e in es for u in (e.get("unmet") or []))
            for t in owners[sid]:
                add(t, "%s 关卡被强制放行 %d 次" % (sid, len(es)), len(es),
                    "看未满足项是否不合理（改检查）或 Skill 没有引导产出它（改 Skill）",
                    ["%s ×%d" % u for u in unmet.most_common(3)])
    for sid, n in sorted(back.items()):
        if sid in owners and check(n, "%s 退回或要求修改" % sid):
            for t in owners[sid]:
                add(t, "%s 被研究者退回或要求修改 %d 次" % (sid, n), n,
                    "对照 Meta/decisions.md 中的退回理由，把共同原因写进 Skill 的前置读取或硬性禁止")
    # E. verify failures
    vprob = collections.defaultdict(collections.Counter)
    vfail = collections.Counter()
    for e in by["verify"]:
        if not e.get("ok"):
            vfail[e.get("stage")] += 1
            for p in e.get("problems") or []:
                vprob[e.get("stage")][str(p)[:40]] += 1
    for sid, cnt in sorted(vprob.items()):
        n = vfail[sid]
        if sid in owners and check(n, "%s 退出条件未满足" % sid):
            for t in owners[sid]:
                add(t, "%s 退出条件 %d 次未满足" % (sid, n), n, "把最常缺的产物写成 Skill 的显式产出步骤",
                    ["%s ×%d" % c for c in cnt.most_common(3)])
    # F. results reproducibility
    runs = by["results_verify"]
    if check(len(runs), "results verify"):
        bad_runs = [e for e in runs if int(e.get("different") or 0)]
        last = runs[-1]
        diff, unv = int(last.get("different") or 0), int(last.get("unverifiable") or 0)
        rep = int(last.get("reproduced") or 0) + int(last.get("matches_output") or 0)
        if bad_runs:
            add(skill_file("econometric-analysis"),
                "results verify %d 次中 %d 次有数字对不上（最近一次 %d 个）" % (len(runs), len(bad_runs), diff), len(bad_runs),
                "输出文件被覆盖或唯一键冲突：强化“机读 CSV 唯一键”“跑完一轮后 results refresh”两条")
        if unv and unv >= 0.3 * (unv + rep + diff):
            add(skill_file("econometric-analysis"), "最近一次 results verify 有 %d 个数字无法复核" % unv, unv,
                "登记时补全 --source/--script/--data 运行配方，手填数字尽早 results confirm")
    # H. citations
    st = collections.Counter(e.get("status") for e in by["cite_add"])
    n = sum(st.values())
    bad = st["mismatch"] + st["unverified"]
    if check(n, "cite add") and bad / n > 0.3:
        add(skill_file("literature-review"), "引文登记 %d 条中 %d 条未核实或不匹配" % (n, bad), bad,
            "检索阶段先拿到 DOI 与确切标题再登记；中文文献走 manual 并 cite confirm")
    # I. refinement
    dec = collections.Counter(e.get("decision") for e in by["refine_record"])
    n = sum(dec.values())
    if check(n, "refine record") and dec["revert"] / n > 0.5:
        add(skill_file("paper-refine"), "精修 %d 轮中 %d 轮被回退" % (n, dec["revert"]), dec["revert"],
            "每轮只改审稿清单中的少数问题；回退多说明一次改动过大")
    # J. researcher corrections mapped to skills
    pats = route_patterns()
    per_skill = collections.defaultdict(list)
    for rel, ln, text in memory_entries(vault):
        for skill, rx in pats:
            if rx.search(text):
                per_skill[skill].append("%s:%d" % (rel, ln))
    for skill, refs in sorted(per_skill.items()):
        if check(len(refs), "研究者纠正涉及 /%s" % skill):
            add(skill_file(skill), "研究者纠正 %d 条涉及该 Skill" % len(refs), len(refs),
                "逐条读这些纠正：已成通用规则的写进 Skill（不含项目私有内容），其余留在记忆层", refs)
    # K. file layout
    try:
        import paper_tools
        errs, _ = paper_tools.layout_problems(vault)
    except Exception:  # noqa: BLE001 - layout is an optional signal
        errs = []
    if errs:
        add(skill_file("econometric-analysis"), "layout check 报告 %d 处放置问题" % len(errs), len(errs),
            "脚本、数据、表图未按约定目录或带版本后缀：S5 交接前强制运行 layout check",
            [x.split("：")[0] for x in errs[:5]])
    findings.sort(key=lambda f: -f["count"])
    return {"since": since, "events": len(rows), "findings": findings, "insufficient": thin}


def render_md(rep):
    out = ["---", "type: evolution-report", "created: %s" % datetime.date.today().isoformat(), "---", "",
           "# Skill / Agent 进化报告", "",
           "> 由 `evolve.py report` 从本库运行记录生成，只是提案：研究者审阅后才改对应 Skill 或 Agent，"
           "决定记入 `Meta/decisions.md`。", "",
           "统计范围：%s；账本事件 %d 条。" % ("自 " + rep["since"] if rep["since"] else "全部", rep["events"]), ""]
    if rep["findings"]:
        out += ["| # | 目标文件 | 信号 | 建议 | 证据 |", "|---|---|---|---|---|"]
        for i, f in enumerate(rep["findings"], 1):
            out.append("| %d | `%s` | %s | %s | %s |" % (i, f["target"], f["signal"], f["suggestion"],
                                                     "；".join(f["evidence"]).replace("|", "/")))
    else:
        out.append("没有达到阈值的信号。")
    if rep["insufficient"]:
        out += ["", "## 数据不足（暂不下结论）", ""] + ["- " + x for x in rep["insufficient"]]
    return "\n".join(out) + "\n"


def cmd_report(a):
    vault = orc.find_vault(a.vault)
    if not vault:
        sys.exit("找不到研究库根目录（需要 Meta/ 和 01-Research-Projects/）；请在库根目录运行或加 --vault。")
    rep = collect(vault, a.since, a.min)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        for i, f in enumerate(rep["findings"], 1):
            print("%2d. %s\n    信号：%s\n    建议：%s" % (i, f["target"], f["signal"], f["suggestion"]))
            for ev in f["evidence"]:
                print("      - " + ev)
        for x in rep["insufficient"]:
            print("数据不足  " + x)
        print("进化报告：提案 %d 条，数据不足 %d 项（只是提案，研究者审阅后才改 Skill / Agent）"
              % (len(rep["findings"]), len(rep["insufficient"])))
    if a.write:
        d = os.path.join(vault, "Meta", "evolution")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, datetime.date.today().isoformat() + ".md")
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_md(rep))
        print("已写入 " + os.path.relpath(p, vault).replace("\\", "/"))


LESSON_LINE_RE = re.compile(r"^- \[(\d{4}-\d{2}-\d{2})\] \(([^|]+?)\s*\|\s*(this-paper|recurring)\)\s*(.+?)\s*(?:->|→)\s*(.+)$")


def _lessons_path(vault):
    return os.path.join(vault, "Meta", "memory", "lessons.md")


def cmd_lesson_append(a):
    vault = orc.find_vault(a.vault)
    if not vault:
        sys.exit("找不到研究库根目录（需要 Meta/ 和 01-Research-Projects/）。")
    lp = _lessons_path(vault)
    os.makedirs(os.path.dirname(lp), exist_ok=True)
    lines = open(lp, encoding="utf-8-sig").read().splitlines() if os.path.isfile(lp) else ["# Lessons", ""]
    key = (a.skill.strip().lower(), a.issue.strip().lower())
    today = a.date or datetime.date.today().isoformat()
    entry = "- [%s] (%s | %s) %s -> %s" % (today, a.skill.strip(), a.scope, a.issue.strip(), a.rec.strip())
    replaced = False
    for idx, ln in enumerate(lines):
        m = LESSON_LINE_RE.match(ln.strip())
        if m and (m.group(2).strip().lower(), m.group(4).strip().lower()) == key:
            lines[idx] = entry
            replaced = True
            break
    if not replaced:
        lines.append(entry)
    with open(lp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines).rstrip() + "\n")
    print("%s教训（%s | %s）：%s" % ("更新" if replaced else "追加", a.skill, a.scope, a.issue))


def cmd_lesson_prune(a):
    vault = orc.find_vault(a.vault)
    if not vault:
        sys.exit("找不到研究库根目录（需要 Meta/ 和 01-Research-Projects/）。")
    lp = _lessons_path(vault)
    if not os.path.isfile(lp):
        print("没有可清理的教训文件。")
        return
    today = datetime.date.fromisoformat(a.today) if a.today else datetime.date.today()
    raw_lines = open(lp, encoding="utf-8-sig").read().splitlines()
    header, recurring, scoped = [], [], []
    for ln in raw_lines:
        m = LESSON_LINE_RE.match(ln.strip())
        if not m:
            header.append(ln)
            continue
        dt_str, scope = m.group(1), m.group(3)
        if scope == "recurring":
            recurring.append(ln)
        else:
            try:
                age = (today - datetime.date.fromisoformat(dt_str)).days
            except ValueError:
                age = 0
            scoped.append((age, dt_str, ln))
    kept_scoped = [(age, dt, ln) for age, dt, ln in scoped if age <= a.stale_days]
    kept_scoped.sort(key=lambda x: x[1], reverse=True)
    kept_scoped = kept_scoped[:a.keep]
    dropped = len(scoped) - len(kept_scoped)
    if not a.dry_run and dropped > 0:
        out_lines = header + recurring + [ln for _, _, ln in kept_scoped]
        with open(lp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(out_lines).rstrip() + "\n")
    print("教训清理%s：保留 recurring %d 条、this-paper %d 条，移除过期/超量 this-paper %d 条。" % (
        "（dry-run）" if a.dry_run else "", len(recurring), len(kept_scoped), dropped))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vault")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("report")
    p.add_argument("--since")
    p.add_argument("--json", action="store_true")
    p.add_argument("--write", action="store_true")
    p.add_argument("--min", type=int, default=3)
    p.set_defaults(f=cmd_report)
    ls = sub.add_parser("lesson").add_subparsers(dest="lesson_cmd", required=True)
    p = ls.add_parser("append")
    p.add_argument("--skill", required=True)
    p.add_argument("--scope", required=True, choices=["this-paper", "recurring"])
    p.add_argument("--issue", required=True)
    p.add_argument("--rec", required=True)
    p.add_argument("--date", help="optional YYYY-MM-DD override")
    p.set_defaults(f=cmd_lesson_append)
    p = ls.add_parser("prune")
    p.add_argument("--keep", type=int, default=50)
    p.add_argument("--stale-days", type=int, default=365)
    p.add_argument("--today", help="optional YYYY-MM-DD override")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(f=cmd_lesson_prune)
    a = ap.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    main()
