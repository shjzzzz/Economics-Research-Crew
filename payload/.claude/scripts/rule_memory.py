#!/usr/bin/env python3
"""Rule memory: keep the researcher's writing and design rules, and bring back the ones a step needs.

Two sources, one table format:
- built-in rules: skills/paper-draft/references/rule-memory.md (shipped, updated with ERC)
- the researcher's own rules: Meta/memory/writing-rules.md (appended automatically, never overwritten by an upgrade)

Used by hooks/routing_hint.py (prompt and Skill), hooks/data_description.py (after a manuscript or program is written)
and hooks/session_context.py (forget what was shown once the context is compacted). By hand:
    python rule_memory.py recall --scene 引言 [--scene 图表]     rules for these scenes
    python rule_memory.py list                                   every rule of the researcher
    python rule_memory.py add "规则" [--scene 图表] [--scope 项目名]
    python rule_memory.py edit R3 "改写后的规则" [--scene 图表]
    python rule_memory.py remove R3
Pure standard library.
"""
import argparse
import datetime
import difflib
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .claude or .agents
BUILTIN = os.path.join(BASE, "skills", "paper-draft", "references", "rule-memory.md")
SCENES = (  # scene, words that call it up
    ("引言", r"引言|导论|前言|introduction|贡献|选题|摘要|abstract"),
    ("文献", r"文献|综述|对话|literature|研究现状|期刊|工作论文"),
    ("引文", r"引文|引用|参考文献|脚注|citation|文内"),
    ("数据", r"数据|变量|样本|描述性?统计|缩尾|平减|\bdata\b|测量"),
    ("设计", r"研究设计|实证设计|识别|模型设定|估计方程|公式|估计策略|回归|内生性|econometric|双重差分|(?<![A-Za-z])DID(?![A-Za-z])|断点|事件研究"),
    ("工具变量", r"工具变量|(?<![A-Za-z])IV(?![A-Za-z])|2SLS|ivreg|heckman|自选择|内生转换"),
    ("结果", r"结果|系数|机制|异质性|稳健|基准|显著|results?\b"),
    ("图表", r"图表|表格|画图|绘图|作图|合并(?:图|表)|事件研究图|子图|表注|图注|[表图]\s*\d|\bfigure|\btable"),
    ("程序", r"程序|代码|脚本|\bdo\b|stata|python|\.R\b|跑一?遍|重跑"),
    ("语言", r"润色|改写|语言|文风|措辞|降重|AI\s*味|翻译|polish"),
    ("结论", r"结论|政策建议|启示|讨论|conclusion"),
)
SCENE_RX = [(n, re.compile(rx, re.I)) for n, rx in SCENES]
WRITING = re.compile(r"写|改|稿|论文|正文|全文|章节|起草|draft|paper", re.I)
SKILL_SCENES = {
    "paper-draft": ["写作"], "paper-outline": ["写作", "引言"], "paper-refine": ["写作", "语言"], "paper-polish": ["写作", "语言", "引文"],
    "econometric-analysis": ["设计", "程序", "结果"], "causal-inference-audit": ["设计", "工具变量"], "robustness-audit": ["设计", "结果"],
    "scientific-visualization": ["图表"], "literature-review": ["文献", "引文"], "codebook-audit": ["数据"], "academic-review": ["写作", "结果"],
}
ORDER = "| 编号 | 日期 | 场景 | 规则 | 范围 |"
HEADER = """---
type: memory-writing-rules
writer: ai-append
inject: false
updated: %s
---

# Writing rules（研究者的写作与设计规则）

> 研究者说出长期适用的要求时自动记在这里，写到相应部分时自动调出；ERC 自带的规则不在此处重复。
> 与自带规则冲突时以这里为准，这里前后冲突时以日期较新的为准；研究者当次指令始终优先。“不造假”不因任何一条而改变。
> 场景：写作（全文通用）、""" + "、".join(n for n, _ in SCENES) + """。范围：全库，或某个项目名。可直接编辑本表。

""" + ORDER + "\n|---|---|---|---|---|\n"

GENERAL = re.compile(  # wording that makes a request a standing rule
    r"(?:以后|今后|从现在起|凡是|每次|每当).{0,30}(?:都|要|用|写|不|先|必须)|一律|记住|记下来|存入记忆|写进记忆"
    r"|(?:作为|当作|设为|列为|定为|做好|写成|加入?).{0,10}(?:规则|约束|规范)|最高规则|规则约束"
    r"|默认|统一(?:用|使用|写成|采用|改成)|优先(?!处理|做|推进|完成|解决|看|改)"
    r"|(?:只要|如果|若|凡|能).{2,40}(?:就|都|则|要)|(?:更新|改动|变化|修改|完成)后.{0,24}(?:同步|注明|一起|核对)"
    r"|(?:from now on|always|never|by default)\b", re.I)
SCOPED = re.compile(r"(?:论文|全文|正文|所有|每(?:张|个|段|节|篇)|图表|表注|图注|引文|脚注|摘要|引言|结论).{0,24}(?:必须|不要|不得|不能|不许|禁止|应当|需要)")
ONE_OFF = re.compile(r"第\s*[\d一二三四五六七八九十]+\s*(?:段|节|行|页|列|章|部分)|[表图]\s*[\d一二三四五六七八九十]+|这(?:张|段|句|个|次|一)|刚才|上面|上述|先(?:不要|别)|暂时|这里")
QUESTION = re.compile(r"[?？]|吗\s*$|呢\s*$|^(?:为什么|怎么|如何|什么是|是否|能不能|可不可以)")
SECRET = re.compile(r"sk-[A-Za-z0-9]|AKIA|password|passwd|密码|口令|token|api[_ -]?key|密钥|[\w.+-]+@[\w-]+\.\w+", re.I)


def user_file(vault):
    return os.path.join(vault, "Meta", "memory", "writing-rules.md")


def find_vault(start):
    d = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(d, "Meta")) and os.path.isdir(os.path.join(d, "01-Research-Projects")):
            return d
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def _read(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, path)


def _cells(line):
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def builtin_rules():
    rows = [_cells(ln) for ln in _read(BUILTIN).splitlines() if re.match(r"\|\s*B\d+\s*\|", ln)]
    return [{"id": r[0], "scenes": re.split(r"[、,，]\s*", r[1]), "rule": r[2], "ref": r[3], "scope": "全库"} for r in rows if len(r) >= 4]


def user_rules(vault):
    rows = [_cells(ln) for ln in _read(user_file(vault)).splitlines() if re.match(r"\|\s*R\d+\s*\|", ln)]
    return [{"id": r[0], "date": r[1], "scenes": re.split(r"[、,，]\s*", r[2]), "rule": r[3], "scope": r[4], "ref": ""} for r in rows if len(r) >= 5]


def scenes_of(text):
    return [n for n, rx in SCENE_RX if rx.search(text)]


def _norm(s):
    return re.sub(r"[\W_]+", "", s).lower()


def add_rule(vault, rule, scenes=None, scope="全库", today=None):
    """Append one rule; returns its id, or None when the same rule is already kept."""
    rule = re.sub(r"\s+", " ", rule).strip(" 。；;，,")
    old = user_rules(vault)
    for r in old:
        if r["scope"] in (scope, "全库") and (_norm(r["rule"]) == _norm(rule) or difflib.SequenceMatcher(None, _norm(r["rule"]), _norm(rule)).ratio() > 0.92):
            return None
    text = _read(user_file(vault)) or HEADER % (today or datetime.date.today().isoformat())
    if ORDER not in text:
        text = text.rstrip() + "\n\n" + ORDER + "\n|---|---|---|---|---|\n"
    rid = "R%d" % (max([int(r["id"][1:]) for r in old] or [0]) + 1)
    row = "| %s | %s | %s | %s | %s |" % (rid, today or datetime.date.today().isoformat(), "、".join(scenes or scenes_of(rule) or ["写作"]), rule.replace("|", "\\|"), scope)
    _write(user_file(vault), text.rstrip() + "\n" + row + "\n")
    return rid


def change_rule(vault, rid, rule=None, scenes=None):
    """Rewrite a rule, or remove it when neither a new text nor scenes are given; True when it existed."""
    out, hit = [], False
    for ln in _read(user_file(vault)).splitlines():
        c = _cells(ln) if re.match(r"\|\s*%s\s*\|" % re.escape(rid), ln) else None
        if c and len(c) >= 5:
            hit = True
            if rule is None and scenes is None:
                continue
            c[3], c[2] = (rule or c[3]), ("、".join(scenes) if scenes else c[2])
            ln = "| " + " | ".join(x.replace("|", "\\|") for x in c) + " |"
        out.append(ln)
    if hit:
        _write(user_file(vault), "\n".join(out).rstrip() + "\n")
    return hit


def standing_rules(prompt):
    """Sentences of the prompt that state a standing rule. Pasted long texts, questions, one-off edits and secrets are left out."""
    p = prompt.strip()
    if p.startswith("/") or len(p) > 1200:
        return []
    out = []
    for s in re.split(r"[。；！;!\n]+", p):
        s = re.sub(r"^\s*(?:补充|另外|还有|此外|注意)?\s*[：:，,]?\s*", "", s).strip()
        if not 6 <= len(s) <= 200 or QUESTION.search(s) or ONE_OFF.search(s) or SECRET.search(s):
            continue
        explicit = re.search(r"规则|约束|记住|记忆|规范", s)
        if (GENERAL.search(s) and (explicit or scenes_of(s) or WRITING.search(s))) or SCOPED.search(s):
            out.append(s)
    return out[:5]


MAYBE = re.compile(r"不要|不能|必须|应当|应该|需要|都要|要求|采用|注明|标明|写明|加上?|注释|格式")


def maybe_rule(prompt):
    """True for a short request that may be meant as a standing rule although its wording does not say so."""
    p = prompt.strip()
    return bool(10 <= len(p) <= 300 and not p.startswith("/") and scenes_of(p) and MAYBE.search(p)
                and not (QUESTION.search(p) or ONE_OFF.search(p) or SECRET.search(p)))


def capture(vault, prompt, project=None):
    """Store the standing rules of a prompt; returns [(id, rule, scope)] that are new."""
    out = []
    for s in standing_rules(prompt):
        scope = project if project and re.search(r"本文|这篇|本项目|该项目|这个项目", prompt) else "全库"
        rid = add_rule(vault, s, scope=scope)
        if rid:
            out.append((rid, s, scope))
    return out


def _state_file(vault):
    return os.path.join(vault, "Meta", ".erc-rule-recall.json")


def _state(vault):
    try:
        st = json.loads(_read(_state_file(vault)) or "{}")
        return st if isinstance(st, dict) else {}
    except ValueError:
        return {}


def forget(vault, session):
    """After a compaction the rules shown earlier are gone from the context: let them be shown again."""
    st = _state(vault)
    if st.pop(session, None) is not None:
        _write(_state_file(vault), json.dumps(st, ensure_ascii=False))


def recall(vault, scenes, session=None, project=None, limit=8):
    """[rules] text for these scenes, researcher's rules first; with a session, each rule is shown once."""
    if not scenes:
        return ""
    want = set(scenes)
    st = _state(vault) if session else {}
    shown = set(st.get(session, []))
    mine = [r for r in reversed(user_rules(vault)) if r["scope"] in ("全库", project)]
    general = "写作" in want
    rows = [r for r in mine + builtin_rules() if (want & set(r["scenes"]) or (general and "写作" in r["scenes"])) and r["id"] + _norm(r["rule"])[:12] not in shown]
    rows.sort(key=lambda r: (r["id"][0] != "R", "写作" in r["scenes"]))  # own rules, then scene rules, then general ones
    rows = rows[:limit] if limit else rows
    if not rows:
        return ""
    if session:
        st.pop(session, None)
        st[session] = sorted(shown | {r["id"] + _norm(r["rule"])[:12] for r in rows})
        _write(_state_file(vault), json.dumps(dict(list(st.items())[-12:]), ensure_ascii=False))
    refs = []
    for r in rows:
        if r["ref"] and r["ref"] not in refs:
            refs.append(r["ref"])
    return ("[rules] 本步适用的规则（%s；R 为研究者自定，与 B 冲突时以 R 为准，当次指令最优先）：" % "、".join(s for s in scenes)
            + "；".join("%s %s" % (r["id"], r["rule"]) for r in rows) + "。"
            + ("细则按需读：%s。" % "、".join("`%s`" % x for x in refs[:5]) if refs else ""))


def main():
    ap = argparse.ArgumentParser(description="researcher's writing and design rules")
    ap.add_argument("--vault")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("recall"); p.add_argument("--scene", action="append", required=True); p.add_argument("--project")
    sub.add_parser("list")
    p = sub.add_parser("add"); p.add_argument("rule"); p.add_argument("--scene", action="append"); p.add_argument("--scope", default="全库")
    p = sub.add_parser("edit"); p.add_argument("id"); p.add_argument("rule"); p.add_argument("--scene", action="append")
    p = sub.add_parser("remove"); p.add_argument("id")
    a = ap.parse_args()
    vault = find_vault(a.vault)
    if not vault:
        sys.exit("找不到研究库根目录（需要 Meta/ 和 01-Research-Projects/）。")
    if a.cmd == "recall":
        print(recall(vault, a.scene, project=a.project, limit=0) or "这些场景没有登记规则。")
    elif a.cmd == "list":
        rows = user_rules(vault)
        print("\n".join("%s [%s｜%s｜%s] %s" % (r["id"], r["date"], "、".join(r["scenes"]), r["scope"], r["rule"]) for r in rows) or "还没有研究者自定的规则。")
    elif a.cmd == "add":
        if SECRET.search(a.rule):
            sys.exit("疑似含密钥、密码或邮箱，不记入记忆。")
        rid = add_rule(vault, a.rule, a.scene, a.scope)
        print("已记为 %s。" % rid if rid else "已有相同的规则，未重复记录。")
    else:
        ok = change_rule(vault, a.id, getattr(a, "rule", None), getattr(a, "scene", None))
        if not ok:
            sys.exit("没有找到规则 %s。" % a.id)
        print("%s %s。" % ("已改写" if a.cmd == "edit" else "已删除", a.id))


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    main()
