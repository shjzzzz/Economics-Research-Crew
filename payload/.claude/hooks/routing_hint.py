#!/usr/bin/env python3
"""UserPromptSubmit hook: deterministic routing hint.

Matches the user's prompt against .claude/routing-triggers.json and, when an
intent matches, prints a one-paragraph hint that Claude Code adds to the
context ("this request maps to /skill; invoke it first"). It never blocks.

- Prompts that already start with "/" (explicit command) get no routing hint.
- No match -> no output (conceptual questions are answered directly).
- Routes marked "grill_first" (research question, outline, draft) also suggest a short pre-writing check:
  the grill-me skill when installed, else the checklist in paper-outline section 0.
- Research-thinking requests (also typed as "/skill ...") get a second [thinking] line: up to three paradigms from
  Meta/thinking-paradigms.md whose trigger words occur in the prompt, each from a different field.
- A prompt that names a document file the optional OpenDocKit engine reads (.pdf .docx .pptx .hwp .hwpx .odt .ods
  .odp .rtf .epub .doc .ppt .xls .mht .mhtml .mbox; also typed as "/skill ...") gets a [document] line: read its text
  through `wiki_lint.py inspect --extract --out`, then in segments. A bare word such as "PDF" does not trigger it.
- Fails open (exit 0, no output) on any error.

Also runs as an Antigravity (agy) PreInvocation hook: input has
`hookEventName: PreInvocation` and `lastUserInput`; the hint is injected as a
system message only on the first model call of a turn (`invocationNum == 0`),
and the output is always JSON (`{}` when there is nothing to add).
"""
import glob
import json
import os
import re
import sys


THINK_SKILLS = {"research-pipeline", "research-question", "theory-modeling", "policy-analysis",
                "causal-inference-audit", "paper-outline", "academic-review"}
THINK_CUE = re.compile(r"机制|理论|假说|视角|范式|思路|为什么|为何|如何影响|怎样影响|的影响|研究设计|创新点|贡献|竞争性?解释")
PARADIGM_ROW = re.compile(r"(?m)^\| ([A-Z])(\d+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|")


def thinking(prompt):
    """Up to three paradigms whose trigger words occur in the prompt, one per field, best match first."""
    cmd = re.match(r"/([\w-]+)", prompt)
    skills = {cmd.group(1)} if cmd else {h[0] for h in match(prompt, load_routes())}
    if not (skills & THINK_SKILLS or (not cmd and THINK_CUE.search(prompt))):
        return ""
    vault = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(vault, "Meta", "thinking-paradigms.md"), encoding="utf-8-sig") as fh:
        rows = PARADIGM_ROW.findall(fh.read())
    low, scored = prompt.lower(), []
    for field, num, name, ask, words in rows:
        hit = [w for w in (x.strip().lower() for x in words.split("、")) if w and w in low]
        if hit:
            scored.append((len(hit), sum(map(len, hit)), field, "%s%s %s：%s" % (field, num, name.strip(), ask.strip())))
    scored.sort(key=lambda s: s[:2], reverse=True)
    picked = {}
    for _, _, field, text in scored:
        picked.setdefault(field, text)
    if not picked:
        return ""
    return ("[thinking] 可用的思维范式（按触发词选出，不切题就按规则 economic-thinking 的索引另选）：\n- "
            + "\n- ".join(list(picked.values())[:3])
            + "\n可选 1 个主范式和 1 个竞争范式，找出两者预测不同的地方。")


DOC_FILE = re.compile(r"""([^\s"'“”‘’<>|*?()（）\[\]【】，。,;；：]+\.(?:pdf|docx|pptx|hwpx|hwp|odt|ods|odp|rtf|epub|doc|ppt|xls|mhtml|mht|mbox))(?![A-Za-z0-9])""", re.I)

ECON_REF_RULES = [
    ("data-discipline.md", re.compile(r"清洗|合并|拼接|\bmerge\b|主键|去重|样本瀑布|长转宽|宽转长|\bPII\b|去标识化|iecodebook|ieduplicates|ietoolkit|iefieldkit|\b(FRED|World\s*Bank|OECD|IMF|Eurostat|BEA|BLS|SEC\s*EDGAR|USPTO|Fiscal\s*Data)\b|宏观数据(抓取|采集|拉取)", re.I)),
    ("power-and-eda.md", re.compile(r"功效(分析|计算)?|检验力|\bpower\s*analysis\b|\bMDE\b|最小可检测效应|样本量(计算|规划)|多重(假设)?检验|\b(FDR|FWER|rwolf|Romano.?Wolf|q.?value)\b|探索性数据分析|\bEDA\b|分布诊断|厚尾|缩尾|零值|PPML", re.I)),
    ("spatial-geodata.md", re.compile(r"空间(分析|连接|权重|距离|缓冲区)|\b(geopandas|shapefile|geojson|gpkg|sjoin|to_crs|CRS|EPSG)\b|地理断点|经纬度|投影坐标系", re.I)),
    ("stata-recipes.md", re.compile(r"\bstata\b|\.do\b|reghdfe|csdid|ivreg2|ivreghdfe|weakivtest|eventstudyinteract|did_imputation|did_multiplegt|jwdid|boottest|iebaltab|esttab", re.I)),
    ("r-recipes.md", re.compile(r"(?<![A-Za-z])R(?:\s*语言|\s*脚本|\s*代码|\s*回归)|\bfixest\b|\bfeols\b|\bsunab\b|\bdidimputation\b|\bivDiag\b|\bfwildclusterboot\b|\bclubSandwich\b|\bmodelsummary\b|\brddensity\b|\brdrobust\b", re.I)),
    ("python-recipes.md", re.compile(r"\bpython\b|\.py\b|\bpyfixest\b|\blinearmodels\b|\bPanelOLS\b|\bIV2SLS\b|\bstatsmodels\b|\bwildboottest\b", re.I)),
    ("tables-export.md", re.compile(r"回归表|平衡性?(检验)?表|balance\s*table|三线表|\besttab\b|\betable\b|\bmodelsummary\b|\bstargazer\b|\bbooktabs\b|latex\s*表|导出.*表", re.I)),
]

PLOT_CUE = re.compile(
    r"(画|绘制|做|生成|出)(一张|个|幅)?[^，。；\s]{0,10}图|"
    r"(事件研究|平行趋势|系数|折线|趋势|柱状|条形|散点|分箱|核密度|分布|异质性|调节效应|误差棒|平衡性|双\s*Panel|多子)图|"
    r"出版级(图|图表)|期刊(级)?(图|配图)|论文(配图|插图|图表)|可视化|绘图|作图|"
    r"\b(matplotlib|seaborn|ggplot2?|coefplot|iplot|errorbar|binscatter)\b",
    re.I,
)
PLOT_R_CUE = re.compile(r"(?<![A-Za-z])R(?:\s*语言|\s*脚本|\s*代码|\s*画图)|\bggplot2?\b|\bpatchwork\b|\bggsave\b", re.I)
PLOT_PY_CUE = re.compile(r"\bpython\b|\.py\b|\bmatplotlib\b|\bseaborn\b|\bplt\.", re.I)


def plot_hint(prompt):
    """[plot] adaptive figure template & skill loader whenever plotting is requested."""
    cmd = re.match(r"/([\w-]+)", prompt)
    is_plot = (cmd and cmd.group(1) == "scientific-visualization") or bool(PLOT_CUE.search(prompt))
    if not is_plot:
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    use_r = bool(PLOT_R_CUE.search(prompt))
    use_py = bool(PLOT_PY_CUE.search(prompt))
    if use_r and not use_py:
        tpl = "`Templates/plot-style/erc_theme.R`（`source(\"Templates/plot-style/erc_theme.R\")`）"
    elif use_py and not use_r:
        tpl = "`Templates/plot-style/erc.mplstyle`（`plt.style.use(\"Templates/plot-style/erc.mplstyle\")`）"
    else:
        tpl = "Python 用 `Templates/plot-style/erc.mplstyle`，R 用 `Templates/plot-style/erc_theme.R`"
    return ("[plot] 自动调用默认绘图模板与 Skill：%s，并遵循 `%s/skills/scientific-visualization/SKILL.md`"
            "（四面黑框+朝内刻度、无网格、Times New Roman+宋体、10.5pt/9.5pt 五号对齐、蓝/红/绿/紫实线+几何形、误差棒横向微错位 dodge、无边框图内图例、图题置图下）。"
            % (tpl, base))


def econ_refs(prompt):
    """[econ] adaptive reference loader when the request targets econometric-analysis."""
    cmd = re.match(r"/([\w-]+)", prompt)
    if cmd:
        if cmd.group(1) != "econometric-analysis":
            return ""
    else:
        hits = match(prompt, load_routes())
        if not hits or "econometric-analysis" not in {h[0] for h in hits}:
            return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    picked = [fname for fname, pat in ECON_REF_RULES if pat.search(prompt)]
    if not picked:
        picked = ["data-discipline.md", "stata-recipes.md"]
    paths = ["%s/skills/econometric-analysis/references/%s" % (base, f) for f in picked[:3]]
    return ("[econ] 按需加载计量参考：%s。护栏：实质性口径先 ASK，脚本头写 DECISIONS LOG（未确认项标 [HUMAN: please confirm]），断言主键唯一并声明合并基数（禁 m:m），不静默切换估计量。"
            % "、".join(paths))


def documents(prompt):
    """[document] line for document files named in the prompt (at most three), or ''."""
    files = []
    for f in DOC_FILE.findall(prompt):
        f = f.lstrip("@")
        if f not in files:
            files.append(f)
    if not files:
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    cmds = ["python %s/scripts/wiki_lint.py inspect \"%s\" --extract --out \"_erc-tmp/%s.md\""
            % (base, f, re.split(r"[\\/]", f)[-1]) for f in files[:3]]
    return ("[document] 要读取文档正文，先运行 " + "；".join(cmds)
            + "，再按需分段读 _erc-tmp 下的文本（装了 OpenDocKit 时自动用它转换）；要在原件上编辑或导出时不适用。")


def _active_state(cwd):
    """Lightweight read of the newest active STATE.json (no heavy imports, fail-open)."""
    try:
        d = os.path.abspath(cwd or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        vault = None
        while True:
            if os.path.isdir(os.path.join(d, "Meta")) and os.path.isdir(os.path.join(d, "01-Research-Projects")):
                vault = d
                break
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
        if not vault:
            return None
        best = None
        for p in glob.glob(os.path.join(vault, "01-Research-Projects", "*", "STATE.json")):
            try:
                with open(p, encoding="utf-8-sig") as fh:
                    st = json.load(fh)
            except Exception:
                continue
            if not st.get("active"):
                continue
            if best is None or st.get("updated", "") > best.get("updated", ""):
                best = st
        if not best:
            return None
        return (
            best.get("project", ""),
            best.get("profile") or "empirical-causal",
            best.get("stage", ""),
        )
    except Exception:
        return None


def load_routes():
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(os.path.dirname(here), "routing-triggers.json")
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh).get("routes", [])


def match(prompt, routes):
    hits = []
    for r in routes:
        for pat in r.get("patterns", []):
            m = re.search(pat, prompt, re.IGNORECASE)
            if m:
                hits.append((r["skill"], m.group(0), bool(r.get("grill_first"))))
                break
    return hits


def hint(prompt, cwd=None):
    if not prompt or prompt.startswith("/"):
        return ""
    hits = match(prompt, load_routes())
    if not hits:
        return ""
    primary, trigger, grill = hits[0]
    others = [h[0] for h in hits[1:]]
    active = _active_state(cwd) if cwd else None
    adapt_note = ""
    if active:
        proj, prof, sid = active
        if primary == "paper-draft" and sid == "S11":
            primary = "paper-refine"
            adapt_note = "（已按当前阶段 S11 自适应优先衔接 /paper-refine；局部改稿可用 paper_tools.py envelope）"
        elif primary in ("causal-inference-audit", "econometric-analysis") and prof in ("theory", "policy-review"):
            adapt_note = "（注：当前轨道为 %s，默认跳过实证阶段；若转为实证可运行 orchestrator.py profile 切轨）" % prof
        adapt_note += "当前活跃项目：%s（轨道 %s · 阶段 %s）。" % (proj, prof, sid)
    msg = ("[routing] 本请求可能适合项目 Skill `/%s`（触发词：%s）。%s可先调用它；小改动或短问题可直接做。" % (primary, trigger, adapt_note))
    if others:
        msg += "该 Skill 执行中可能还涉及：%s（可在流程内按需调用）。" % "、".join("/" + o for o in others)
    if grill:
        msg += ("动笔前可简短复述目标，只问会改变结果的问题（可用 `grill-me` 或 `.claude/skills/paper-outline/SKILL.md` 第 0 节「写作前拷问」）。")
    msg += "概念性短问题可直接回答。"
    return msg


def full_hint(prompt, cwd=None):
    parts = [hint(prompt, cwd=cwd)]
    try:
        parts.append(econ_refs(prompt))
    except Exception:
        pass
    try:
        parts.append(plot_hint(prompt))
    except Exception:
        pass
    try:
        parts.append(thinking(prompt))
    except Exception:
        pass  # a missing or edited paradigm table must not cost the routing hint
    try:
        parts.append(documents(prompt))
    except Exception:
        pass
    return "\n".join(p for p in parts if p)


def main():
    raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")  # hosts send UTF-8; Windows python would decode as GBK
    agy = '"PreInvocation"' in raw
    try:
        data = json.loads(raw)
        cwd = data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
        if data.get("hookEventName") == "PreInvocation":  # Antigravity
            msg = full_hint((data.get("lastUserInput") or "").strip(), cwd=cwd) if data.get("invocationNum", 0) == 0 else ""
            out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]} if msg else {}
            sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
            return 0
        msg = full_hint((data.get("prompt") or "").strip(), cwd=cwd)
    except Exception:
        if agy:
            sys.stdout.write("{}\n")  # agy expects JSON even when we have nothing to add
        return 0
    if msg:
        sys.stdout.write(msg + "\n")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
