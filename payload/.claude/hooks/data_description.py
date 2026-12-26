#!/usr/bin/env python3
"""PostToolUse (Write/Edit) and Stop hook: remind when a manuscript's data description lacks processing details,
or when its results sections read out tables without talking to the literature. Other reminders shown to the researcher:
- IV results without the first-stage F or the instrument tests;
- in-text citations not written as Name（year） inside a sentence or （Name，year） at its end;
- design equations without numbers, or table and figure notes that do not say which equation was estimated;
- a regression script gains estimates while the project already has some: is the new regression necessary?
- Stop: an instrument-test table that contains a failed test;
- Stop: tables or figures changed after the manuscript did; a polished file without its two reports.

- PostToolUse on 01-Research-Projects/<project>/paper/*.md: tells Claude and the researcher which details look missing.
- Stop: the same for each project's newest .docx/.md manuscript touched in the last 30 minutes (Word files are written by scripts).
Never blocks. Each manuscript is reported once per set of missing items (Meta/.erc-data-hints.json), so it does not nag.
PostToolUse also hands Claude the rules that fit the section or program just written (scripts/rule_memory.py).
Checks are keyword based (scripts/data_section.py). Pure standard library, fails open.
"""
import glob
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
SKIP = re.compile(r"^(?:~\$|\.|worklog-|handoff|outline|change-log|analysis-log|todo|exhibits|references|ai-disclosure)"
                  r"|封面|对照表|审计|论证|回复|response|cover", re.I)
REF = ".claude/skills/%s.md"
# tag: (label, what the researcher can say, reference file)
KINDS = {"": ("数据说明提醒", "“按程序补全数据说明”", "paper-draft/references/data-description"),
         "#results": ("结果写作提醒", "“让结果与文献对话”", "paper-draft/references/results-dialogue"),
         "#eq": ("公式编号提醒", "“给公式编号并写进图表注”", "paper-draft/references/empirics"),
         "#iv": ("工具变量提醒", "“补齐工具变量的 F 统计量和合格检验”", "causal-inference-audit/references/iv-design"),
         "#cite": ("引文格式提醒", "“统一文内引文格式”", "paper-draft/references/top-journal-writing")}


CODE = re.compile(r"/01-research-projects/[^/]+/code/.*\.(?:do|r|py)$", re.I)
EST = re.compile(r"(?m)^[ \t]*(?:(?:qui\w*|cap\w*|noi\w*)[ \t]+|(?:eststo|bootstrap|by|bysort)[^:\n]*:[ \t]*)*"
                 r"(?:reghdfe|xtreg|areg|reg|regress|ivreg2|ivreghdfe|ivregress|csdid|did_\w+|logit|probit|xtlogit|ppmlhdfe|rdrobust|sdid|synth)[ \t]"
                 r"|\b(?:feols|fepois|feglm|felm|att_gt|rdrobust|PanelOLS|IV2SLS|smf\.\w+|sm\.OLS|lm|glm)\s*\(")


IV_BAD = re.compile(r"(?:^|[,\"])(?:弱工具(?:，[^,\"]*)?|未通过)\"?\s*$")  # verdict column written by Templates/causal/iv.R


def _text(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def added_estimates(data, path):
    """Estimates this write adds, 0 when the project had none before (its first regressions need no reminder)."""
    ti, resp = data.get("tool_input") or {}, data.get("tool_response")
    edits = ti.get("edits") or ([ti] if "new_string" in ti else [])
    now = len(EST.findall(_text(path)))
    if edits:
        added = sum(len(EST.findall(e.get("new_string") or "")) - len(EST.findall(e.get("old_string") or "")) for e in edits)
    else:
        added = now - len(EST.findall((resp.get("originalFile") or "") if isinstance(resp, dict) else ""))
    if added <= 0:
        return 0
    if now > added:
        return added
    code = path.replace("\\", "/")
    root = code[:code.lower().index("/code/") + 5]
    others = [p for ext in ("do", "R", "r", "py") for p in glob.glob(os.path.join(glob.escape(root), "**", "*." + ext), recursive=True)]
    return added if any(os.path.abspath(p) != os.path.abspath(path) and EST.search(_text(p)) for p in others[:200]) else 0


def rule_note(vault, data, path):
    """[rules] line for the section or program just written; each rule once per session (scripts/rule_memory.py)."""
    import rule_memory as rm
    rel = os.path.relpath(path, vault).replace("\\", "/")
    ti = data.get("tool_input") or {}
    new = "\n".join(e.get("new_string") or "" for e in ti.get("edits") or [ti]) or ti.get("content") or ""
    if CODE.search("/" + rel):
        scenes = ["程序"] + [s for s in rm.scenes_of(new) if s == "工具变量"]
    elif in_paper(vault, path):
        heads = re.findall(r"(?m)^#{1,4}\s+(.+)$", new)
        if not heads and new:
            whole = _text(path)
            heads = re.findall(r"(?m)^#{1,4}\s+(.+)$", whole[:max(whole.find(new[:80]), 0)])[-1:]
        scenes = ["写作"] + rm.scenes_of("\n".join(heads))
    else:
        return ""
    return rm.recall(vault, scenes, data.get("session_id"), rel.split("/")[1])


def seen_file(vault):
    return os.path.join(vault, "Meta", ".erc-data-hints.json")


def once(vault, key, value):
    """True the first time this value is reported for the key."""
    try:
        with open(seen_file(vault), encoding="utf-8") as fh:
            seen = json.load(fh)
    except (OSError, ValueError):
        seen = {}
    if seen.get(key) == value:
        return False
    seen[key] = value
    with open(seen_file(vault), "w", encoding="utf-8") as fh:
        json.dump(seen, fh, ensure_ascii=False, indent=1)
    return True


def stop_notes(vault):
    """Stale text after new tables/figures; a polished manuscript without its comparison table and audit."""
    out, today = [], time.strftime("%Y-%m-%d")
    for proj in glob.glob(os.path.join(glob.escape(vault), "01-Research-Projects", "*")):
        for p in glob.glob(os.path.join(glob.escape(proj), "output", "tables", "*iv*.csv")):
            bad = [ln for ln in _text(p).splitlines() if IV_BAD.search(ln)] if time.time() - os.path.getmtime(p) <= 1800 else []
            names = "、".join(re.findall(r"[^\",]*(?:F（|LM）|J）)[^\",]*", "\n".join(bad))[:4]) or "%d 项" % len(bad)
            if bad and once(vault, os.path.basename(proj) + "/" + os.path.basename(p) + "#ivfail", names):
                out.append("[工具变量未通过提醒] %s 的 %s：%s 不合格。可说“工具变量没通过，按补救流程逐项解决”。" % (os.path.basename(proj), os.path.basename(p), names))
        papers = [p for p in glob.glob(os.path.join(glob.escape(proj), "paper", "*")) if in_paper(vault, p)]
        if not papers:
            continue
        rel = os.path.basename(proj)
        last = max(os.path.getmtime(p) for p in papers)
        new = sorted(os.path.basename(p) for d in ("tables", "figures")
                     for p in glob.glob(os.path.join(glob.escape(proj), "output", d, "**", "*.*"), recursive=True)
                     if os.path.getmtime(p) > last + 60 and time.time() - os.path.getmtime(p) <= 1800)
        if new and once(vault, rel + "#sync", today + "|" + "|".join(new)):
            out.append("[图表同步提醒] %s：%s 比稿件新。请核对正文、摘要、引言、结论、表注图注和附录里的系数、标准误、N、R² 与措辞；可说“图表更新了，同步正文”。"
                       % (rel, "、".join(new[:4]) + ("等 %d 个" % len(new) if len(new) > 4 else "")))
        for p in papers:
            stem = os.path.splitext(p)[0]
            if re.search(r"润色|polished", os.path.basename(p), re.I) and time.time() - os.path.getmtime(p) <= 1800:
                lack = [n for n in ("修改对照表", "一致性审计") if not os.path.isfile("%s_%s.md" % (stem, n))]
                if lack and once(vault, rel + "/" + os.path.basename(p) + "#polish", ",".join(lack)):
                    out.append("[润色交付提醒] %s 还缺：%s。可说“生成润色对照表和审计报告”。" % (os.path.basename(p), "、".join(lack)))
    return out


def find_vault(start):
    d = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(d, "Meta")) and os.path.isdir(os.path.join(d, "01-Research-Projects")):
            return d
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def in_paper(vault, path):
    parts = os.path.relpath(path, vault).replace("\\", "/").split("/")
    return (len(parts) == 4 and parts[0].lower() == "01-research-projects" and parts[2].lower() == "paper"
            and parts[3].lower().endswith((".md", ".docx")) and not SKIP.search(parts[3]))


def recent(vault):
    """Newest manuscript per project touched in the last 30 minutes."""
    best = {}
    for p in glob.glob(os.path.join(glob.escape(vault), "01-Research-Projects", "*", "paper", "*")):
        if in_paper(vault, p) and time.time() - os.path.getmtime(p) <= 1800:
            d = os.path.dirname(p)
            if d not in best or os.path.getmtime(p) > os.path.getmtime(best[d]):
                best[d] = p
    return sorted(best.values())


def news(vault, paths):
    """[(relative path, tag of KINDS, audit)] whose missing items differ from what was last reported."""
    import data_section
    sp = seen_file(vault)
    try:
        with open(sp, encoding="utf-8") as fh:
            seen = json.load(fh)
    except (OSError, ValueError):
        seen = {}
    out, dirty = [], False
    for p in paths:
        rel = os.path.relpath(p, vault).replace("\\", "/")
        for tag, check in (("", data_section.audit), ("#results", data_section.dialogue), ("#eq", data_section.equations),
                           ("#iv", data_section.iv_report), ("#cite", data_section.cite_forms)):
            try:
                r = check(p)
            except Exception:  # one unreadable file (open in Word, damaged) must not silence the others
                continue
            if r is None:
                continue
            keys = ",".join(k for k, _w in r["missing"])
            if seen.get(rel + tag, "") != keys:
                seen[rel + tag], dirty = keys, True
                if keys:
                    out.append((rel, tag, r))
    if dirty:
        with open(sp, "w", encoding="utf-8") as fh:
            json.dump(seen, fh, ensure_ascii=False, indent=1)
    return out


def main():
    data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace"))
    cwd = data.get("cwd") or os.getcwd()
    vault = find_vault(cwd)
    if not vault:
        return
    stop = data.get("hook_event_name") == "Stop"
    notes = stop_notes(vault) if stop else []
    if stop:
        paths = recent(vault)
    else:
        fp = (data.get("tool_input") or {}).get("file_path") or ""
        fp = fp if os.path.isabs(fp) else os.path.join(cwd, fp)
        if data.get("session_id") and os.path.isfile(fp):
            try:
                RULES.append(rule_note(vault, data, fp))
            except Exception:
                pass
        if CODE.search(fp.replace("\\", "/")) and os.path.isfile(fp):
            n = added_estimates(data, fp)
            rel = os.path.relpath(fp, vault).replace("\\", "/")
            if n and once(vault, rel + "#need", time.strftime("%Y-%m-%d")):
                note = ("[新增回归提醒] %s 新增 %d 处估计。先看有没有必要：①对应哪个核心问题 ②有什么新证据 ③检验的是机制、识别还是适用范围 "
                        "④不做它结论还成立吗 ⑤近三年高水平论文是否把它当必要证据。没有新认识就不必加；你确定要做就照做。" % (rel, n))
                emit(note, note + "\n细则见 .claude/skills/econometric-analysis/references/evidence-necessity.md：用一两句告诉研究者值得做还是可以不做及理由；研究者已指定要做的直接做并入账。这是提醒，不影响继续。")
            return
        paths = [fp] if fp.lower().endswith(".md") and os.path.isfile(fp) and in_paper(vault, fp) else []
    rows = news(vault, paths)
    if not rows:
        if notes:
            emit("\n".join(notes))
        return
    msg = "\n".join(("[%s] %s：%s" % (KINDS[tag][0], rel, ("没有看到 " if tag == "#iv" else "") + "；".join(w for _k, w in r["missing"]))) if tag else
                    "[数据说明提醒] %s%s 可能缺 %d 项：%s" % (
        rel, "" if r["section"] else "（没有单独的数据或变量小节）", len(r["missing"]),
        "；".join(w for _k, w in r["missing"])) for rel, tag, r in rows[:6])
    tags = {tag for _rel, tag, _r in rows[:6]}
    shown = msg + "\n只按关键词判断；要改时可说" + "或".join(
        KINDS[t][1] for t in KINDS if t in tags) + "。"
    emit("\n".join([shown] + notes), None if stop else
         msg + "\n写法见 %s：细节从本项目的程序和输出里取，不凭记忆写；文献（测量依据、对话对象及其估计值）须读过原文再引；查不到的写 ⟦问：…⟧，并在回复里列给研究者。这是提醒，不影响继续写。"
         % "、".join(REF % KINDS[t][2] for t in KINDS if t in tags))


RULES = []  # [rules] text waiting for the next output


def emit(shown, context=None):
    """systemMessage is shown to the researcher; additionalContext goes to Claude."""
    out = {"systemMessage": shown} if shown else {}
    context = "\n".join(x for x in [context] + RULES if x)
    RULES.clear()
    if context:
        out["hookSpecificOutput"] = {"hookEventName": "PostToolUse", "additionalContext": context}
    sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    try:
        main()
        if any(RULES):
            emit(None)
    except Exception:
        pass
    sys.exit(0)
