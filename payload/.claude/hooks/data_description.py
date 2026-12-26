#!/usr/bin/env python3
"""PostToolUse (Write/Edit) and Stop hook: remind when a manuscript's data description lacks processing details,
or when its results sections read out tables without talking to the literature.

- PostToolUse on 01-Research-Projects/<project>/paper/*.md: tells Claude and the researcher which details look missing.
- Stop: the same for each project's newest .docx/.md manuscript touched in the last 30 minutes (Word files are written by scripts).
Never blocks. Each manuscript is reported once per set of missing items (Meta/.erc-data-hints.json), so it does not nag.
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
                  r"|封面|对照表|审计报告|论证|回复|response|cover", re.I)
REF = ".claude/skills/paper-draft/references/%s.md"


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
    """[(relative path, "" or "#results", audit)] whose missing items differ from what was last reported."""
    import data_section
    sp = os.path.join(vault, "Meta", ".erc-data-hints.json")
    try:
        with open(sp, encoding="utf-8") as fh:
            seen = json.load(fh)
    except (OSError, ValueError):
        seen = {}
    out, dirty = [], False
    for p in paths:
        rel = os.path.relpath(p, vault).replace("\\", "/")
        for tag, check in (("", data_section.audit), ("#results", data_section.dialogue)):
            r = check(p)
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
    if stop:
        paths = recent(vault)
    else:
        fp = (data.get("tool_input") or {}).get("file_path") or ""
        fp = fp if os.path.isabs(fp) else os.path.join(cwd, fp)
        paths = [fp] if fp.lower().endswith(".md") and os.path.isfile(fp) and in_paper(vault, fp) else []
    rows = news(vault, paths)
    if not rows:
        return
    msg = "\n".join(("[结果写作提醒] %s：%s" % (rel, "；".join(w for _k, w in r["missing"]))) if tag else
                    "[数据说明提醒] %s%s 可能缺 %d 项：%s" % (
        rel, "" if r["section"] else "（没有单独的数据或变量小节）", len(r["missing"]),
        "；".join(w for _k, w in r["missing"])) for rel, tag, r in rows[:4])
    tags = {tag for _rel, tag, _r in rows[:4]}
    out = {"systemMessage": msg + "\n只按关键词判断；要改时可说" + "或".join(
        s for t, s in (("", "“按程序补全数据说明”"), ("#results", "“让结果与文献对话”")) if t in tags) + "。"}
    if not stop:
        out["hookSpecificOutput"] = {"hookEventName": "PostToolUse", "additionalContext":
                                     msg + "\n写法见 %s：细节从本项目的程序和输出里取，不凭记忆写；文献（测量依据、对话对象及其估计值）须读过原文再引；查不到的写 ⟦问：…⟧，并在回复里列给研究者。这是提醒，不影响继续写。"
                                     % "、".join(REF % s for t, s in (("", "data-description"), ("#results", "results-dialogue")) if t in tags)}
    sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
