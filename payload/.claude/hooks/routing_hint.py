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
- "capabilities" in routing-triggers.json: a [capability] line names an MCP server, CLI or plugin that fits the prompt,
  only when it is installed for this host (config files are read for names only).
- "handoffs" in routing-triggers.json: a [step] line names what to call alongside the matched Skill and what follows it.
  A bare "continue / go ahead" uses the active project's current stage (pipeline-stages.json) instead of trigger words.
- Also a PostToolUse hook on the Skill tool: the same [step] line each time a project Skill is loaded, so one step
  leads to the next without the researcher naming it.
- Rule memory (scripts/rule_memory.py): a standing rule in the prompt is appended to Meta/memory/writing-rules.md and the
  researcher is told; a [rules] line brings back the rules the step needs, each once per session.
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
import shutil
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
        tpl = "默认用 Python 的 `Templates/plot-style/erc.mplstyle`（指定 R 时用与之对齐的 `erc_theme.R`）"
    return ("[plot] 自动调用默认绘图模板与 Skill：%s，并遵循 `%s/skills/scientific-visualization/SKILL.md`"
            "（四面黑框+朝内刻度、无网格、Times New Roman+宋体、10.5pt/9.5pt 五号对齐、蓝/红/绿/紫实线+几何形、误差棒横向微错位 dodge、无边框图内图例、图题置图下）。"
            % (tpl, base))


ZOTERO_CUE = re.compile(r"\bzotero\b|23119", re.I)
LIT_SOURCE_CUE = re.compile(r"\barXiv\b|Google\s*Scholar|谷歌学术|ScienceDirect|\bCNKI\b|中国知网|找文献|查文献|知网|文献检索|文献综述|梳理.{0,12}文献", re.I)


def zotero_hint(prompt):
    """[zotero] bridge local Zotero read-only API with ERC RAG/Wiki."""
    if not ZOTERO_CUE.search(prompt):
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    return ("[zotero] 本地 Zotero 只读检索与 ERC RAG/Wiki 桥接见 `%s/skills/literature-review/references/zotero-local-rag.md`："
            "默认只读（不改 Zotero 原库），长 PDF 先 `wiki_lint.py inspect --out` 再分段读，确认入库走 `paper_tools.py cite zotero --item <KEY> --notes --attach` 并由 `kb_search.py` 纳入本地 RAG。"
            "已装 zotero-mcp 时也可用 `zotero-cli --json` 读取，改库须先经研究者确认。"
            % base)


SYNC_CUE = re.compile(r"(?:图表|表格|表\s*\d+|图\s*\d+|回归结果|基准结果).{0,12}(?:更新|改了|改动|变了|重跑|重做|换了|调整)"
                      r"|(?:更新|改了|重跑|重做|换了|调整).{0,8}(?:图表|表格|表\s*\d+|图\s*\d+|回归结果)|results\s+refresh|脚注.{0,8}同步|同步.{0,8}(?:正文|脚注)")


def sync_hint(prompt):
    """[sync] a changed table or figure must be re-explained in the text, footnotes and notes."""
    if not SYNC_CUE.search(prompt):
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    return ("[sync] 图表有更新：按 `%s/skills/paper-draft/references/figure-table-sync.md` 同步正文、脚注、表注图注、摘要与结论的数字和解释；结论翻转先问研究者。" % base)


REDESIGN_CUE = re.compile(r"(?:结果|系数|回归|实证).{0,12}(?:不显著|不支持|不符合?预期|与(?:预期|假设|想法)(?:相反|不符|不一致)|符号(?:相?反|不对)|没有?(?:出来|效果))"
                          r"|不支持.{0,6}(?:假设|想法|idea|理论|预期)|(?:假设|想法|idea).{0,6}(?:不成立|不支持|没得到支持)", re.I)


def redesign_hint(prompt):
    """[redesign] results against the researcher's idea lead to a new design that is run and evaluated, not to a bare no."""
    if not REDESIGN_CUE.search(prompt):
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    return ("[redesign] 结果不支持设想时不停在“不支持”：按 `%s/skills/econometric-analysis/references/redesign-when-unsupported.md` 诊断、重设实证与识别思路和估计策略，执行并评估；全部规格如实登记。" % base)


NEED_CUE = re.compile(r"(?:补|加|再|新增|增加|多)(?:充|做|跑|加|上|几个|一个|些|点)*[^，。；\s]{0,10}(?:回归|检验|稳健性|异质性|安慰剂|实验)"
                      r"|还(?:要|需要|该|可以)[^，。；]{0,8}(?:回归|检验)", re.I)


def need_hint(prompt):
    """[need] more regressions are argued for before they are run."""
    if not NEED_CUE.search(prompt):
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    return ("[need] 加回归前先论证必要性：按 `%s/skills/econometric-analysis/references/evidence-necessity.md` 答五问，"
            "动手前用一两句告诉研究者值得做还是可以不做、依据哪一问；研究者指定要做的直接做并入账。" % base)


IV_FAIL_CUE = re.compile(r"弱工具|识别不足|F\s*(?:值|统计量)?.{0,6}(?:太小|过小|偏低|太低|过低|不够|小于|不到|低于)"
                         r"|(?:工具变量|(?<![A-Za-z])IV(?![A-Za-z])|过度识别|排他性|Hansen|第一阶段).{0,14}(?:没有?通过|未通过|不通过|通不过|不过关|不合格|不显著|太弱|偏弱|很弱|无效|失败|被?拒绝)", re.I)


def iv_fail_hint(prompt):
    """[iv] a failed instrument test starts the remedies, it does not end the work."""
    if not IV_FAIL_CUE.search(prompt) or DESIGN_CONCEPT.search(prompt):
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    return ("[iv] 工具变量检验没通过：按 `%s/skills/causal-inference-audit/references/iv-remedies.md` 从查错开始逐项试（测量、函数形式、变异、样本、组合、换或造工具变量、"
            "AR/CLR 推断、Heckman 或内生转换模型、换设计），直接执行不必逐步请示；全部入账，交办法与结果对照表，不以“弱工具”收尾。" % base)


def lit_sources_hint(prompt):
    """[lit-sources] preferred literature retrieval stack (Local/Zotero -> arXiv -> Google Scholar -> ScienceDirect -> CNKI)."""
    cmd = re.match(r"/([\w-]+)", prompt)
    is_lit = (cmd and cmd.group(1) == "literature-review") or bool(LIT_SOURCE_CUE.search(prompt))
    if not is_lit:
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    return ("[lit-sources] 文献优先检索顺序：本地库/Zotero → arXiv（官方 Atom API 前沿预印本，须标明未同行评审）→ Google Scholar → ScienceDirect → CNKI；优先重要期刊与工作论文，不要硕博论文；默认近五年，经典高被引可放宽；自动用 zotero-cli 查重与读取（只读，写入先问）；详见 `%s/skills/literature-review/references/preferred-sources.md`。"
            % base) + ("知网用有头 Edge（playwright-cli）、默认高级检索，下载与归位见同目录 `cnki-playwright.md`；登录与验证码由研究者处理。" if re.search(r"知网|CNKI", prompt, re.I) else "")


DESIGN_CUE = re.compile(
    r"研究设计|识别策略|因果识别|工具变量|内生性|2SLS|ivreg|份额移动|[Bb]artik|(?<![A-Za-z])IV(?![A-Za-z])|实证(?:分析|设计|部分|回归|研究)|回归|双重差分|倍差|事件研究|断点|合成控制|平行趋势|自选择|内生转换|[Hh]eckman|movestay|etregress"
    r"|(?<![A-Za-z])(?:DID|DiD|did_|RDD?|SDID|SCM)(?![A-Za-z&])|reghdfe|feols|csdid|rdrobust|sdid")
DESIGN_CONCEPT = re.compile(r"^\s*(?:什么是|何为|解释一下|what is)", re.I)
DESIGN_RESUME = re.compile(r"继续|下一步|接着|开始跑|跑一下")
DESIGN_KINDS = [  # (pattern, template stem); the plain DID row applies only when no DID variant matched
    (r"连续(?:型)?\s*(?:DID|双重差分|处理)|处理剂量|剂量.?反应|contdid", "did_continuous"),
    (r"强度\s*(?:DID|双重差分)|处理强度|暴露(?:强度|程度)|intensity", "did_intensity"),
    (r"分批|交错|渐进(?:式)?\s*(?:DID|双重差分|政策|试点)|多期\s*(?:DID|双重差分)|异质性(?:处理效应|稳健|\s*DID|\s*双重差分)|staggered|csdid", "did_staggered"),
    (r"工具变量|2SLS|ivreg|份额移动|bartik|(?<![A-Za-z])IV(?![A-Za-z])", "iv"),
    (r"heckman|自选择|样本选择(?:模型|偏差|偏误)|内生转换|转换回归|switching regression|movestay|etregress|逆米尔斯", "selection"),
    (r"断点|(?<![A-Za-z])RDD?(?![A-Za-z&])|rdrobust", "rd"),
    (r"合成控制|合成双重差分|(?<![A-Za-z])(?:SDID|SCM)(?![A-Za-z])|synth", "synth"),
]


def design_hint(prompt, cwd=None):
    """[design] research design / regression work must consult the design playbook and the matching template."""
    cmd = re.match(r"/([\w-]+)", prompt)
    wanted = bool(cmd and cmd.group(1) in ("causal-inference-audit", "econometric-analysis", "robustness-audit"))
    if not wanted and not cmd and not DESIGN_CONCEPT.search(prompt):
        wanted = bool(DESIGN_CUE.search(prompt))
        if not wanted and cwd and DESIGN_RESUME.search(prompt):
            active = _active_state(cwd)
            wanted = bool(active and active[2] in ("S4", "S5"))
    if not wanted:
        return ""
    base = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # .claude or .agents
    stems = [s for p, s in DESIGN_KINDS if re.search(p, prompt, re.I)]
    if not any(s.startswith("did_") for s in stems) and re.search(r"双重差分|倍差|(?<![A-Za-z])(?:DID|DiD)(?![A-Za-z])", prompt):
        stems.insert(0, "did_standard")
    stata, r = bool(re.search(r"stata|reghdfe|\.do\b", prompt, re.I)), bool(PLOT_R_CUE.search(prompt))
    exts = ["do"] if stata and not r else ["R"] if r and not stata else ["R", "do"]
    files = ["Templates/causal/%s.%s" % (s, e) for s in stems[:3] for e in exts
             if not (s == "did_continuous" and e == "do")]
    if stems and not files:
        files = ["Templates/causal/%s.R" % s for s in stems[:3]]
    tpl = "、".join("`%s`" % f for f in files) if files else "`Templates/causal/` 中与设计对应的模板（选型见手册第 1 节）"
    iv = ""
    if re.search(r"工具变量|内生性|2SLS|ivreg|份额移动|bartik|(?<![A-Za-z])IV(?![A-Za-z])", prompt, re.I):
        iv = "工具变量另读 `%s/skills/causal-inference-audit/references/iv-design.md`（找文献 IV、筛选、不合适则构造）；结果必须给出第一阶段 F、有效 F、识别不足、过度识别与 AR 检验，并告诉研究者是否合格。" % base
    return ("[design] 研究设计与实证回归必须先参考：`%s/skills/causal-inference-audit/references/design-playbook.md`，以及 %s。"
            "动手前读取（本会话已读过的不重读），并在回复开头用一句话告诉研究者参考了哪些文件；不适用时说明原因。"
            "回归默认含文献出处的控制变量（可按问题增删）和二维及以上固定效应，坏控制除外（手册第 0 节）。研究者指定了设计、样本或规格时按研究者的来。" % (base, tpl) + iv)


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
    return ("[econ] 按需加载计量参考：%s。研究者指定的直接执行；脚本头写 DECISIONS LOG（推断项标 [HUMAN: please confirm]），断言主键唯一并声明合并基数。"
            % "、".join(paths))


ADVANCE_CUE = re.compile(
    r"^\s*(?:(?:好的?|可以|行|嗯|是的?|那就?|请)[，,。\s]*)*(?:你?(?:先|就)?)(?:继续|接着|往下|下一步|推进|全部推进|开始(?:吧|做|执行)"
    r"|(?:都|全部|所有)?(?:都)?按.{0,8}(?:建议|计划|方案|设计).{0,6}(?:推进|处理|做|执行|来)|一次性?(?:做完|推进)|continue\b|go\s+(?:on|ahead)\b|next\s+step)"
    r"|(?:推进|继续)(?:做|写)?(?:这个|该|本|我的)?(?:项目|研究|论文)|做到哪", re.I)


def step_line(skill):
    """[step] what to call with a Skill and what follows it, or ''."""
    h = _json(os.path.join(_base_dir(), "routing-triggers.json")).get("handoffs", {}).get(skill)
    if not h:
        return ""
    return ("[step] `/%s` 这一步：%s。做完并核验后：%s。实质性工作自动调用，不等研究者点名；小改动直接做，不派 Agent；关卡与研究取舍由研究者定。"
            % (skill, h["with"], h["then"]))


def step_hint(prompt, cwd=None):
    """[step] for a typed or matched Skill; for a bare "continue", the active project's current stage."""
    cmd = re.match(r"/([\w-]+)", prompt)
    if cmd:
        return step_line(cmd.group(1))
    hits = match(prompt, load_routes())
    if hits and hits[0][0] != "research-pipeline":
        return step_line(hits[0][0])
    active = _active_state(cwd) if cwd and (hits or ADVANCE_CUE.search(prompt)) else None
    if not active:
        return step_line(hits[0][0]) if hits else ""
    proj, prof, sid = active
    st = next((s for s in _json(os.path.join(_base_dir(), "pipeline-stages.json")).get("stages", []) if s["id"] == sid), None)
    if not st:
        return ""
    skills = re.findall(r"/([a-z][a-z-]+)", st["owner"])
    out = "[step] 推进项目 %s（%s %s）：" % (proj, sid, st["name"])
    if skills:
        out += "先用 Skill 工具调用 %s" % "、".join("`/%s`" % s for s in skills)
        if st.get("agents"):
            out += "，工作量大时派 %s" % "、".join("`%s`" % a for a in st["agents"])
    else:
        out += "这一步由研究者决定，先列出结论、未决问题和建议"
    out += "。本步要回答：%s做完用 `orchestrator.py verify` 核验，再按 `orchestrator.py next` 接下一步，不等研究者点名。" % st["gate"]
    return out + "正在做的若是别的项目或别的步骤，以 `CURRENT.md` 和当前对话为准，按那一步调用。"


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


def _base_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .claude or .agents


def _parse_frontmatter(path):
    """Lightweight frontmatter parser for name/description (no PyYAML)."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            text = fh.read(4096)
    except OSError:
        return "", ""
    m = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return "", ""
    fm = m.group(1)
    nm = re.search(r"^name:\s*(.+)$", fm, re.M)
    dm = re.search(r"^description:\s*(.+)$", fm, re.M)
    name = nm.group(1).strip().strip("\"'") if nm else ""
    desc = dm.group(1).strip().strip("\"'") if dm else ""
    return name, desc


_EN_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "into", "is", "it", "of", "on", "or", "that", "the", "this", "to", "with",
}


def _phrase_pattern(phrase):
    """Build a safe regex for a dynamic trigger phrase (word-bounded for ASCII tokens)."""
    esc = re.escape(phrase)
    if re.match(r"^[A-Za-z0-9]", phrase):
        esc = r"(?<![A-Za-z0-9])" + esc
    if re.search(r"[A-Za-z0-9]$", phrase):
        esc = esc + r"(?![A-Za-z0-9])"
    return esc


def _extract_phrases(desc):
    """Extract trigger phrases from 'Use for ...' / '用于...' in a skill or agent description."""
    m = re.search(r"(?:Use\s+(?:for|when)|适用于|用于)\s*[:：]?\s*([^\n。]+)", desc, re.I)
    if not m:
        return []
    raw = re.split(r"[、,，;；/]|(?:\s+or\s+)", m.group(1))
    out = []
    for tok in raw:
        t = tok.strip().strip(".。")
        if not t:
            continue
        is_ascii = all(ord(c) < 128 for c in t)
        if is_ascii:
            if len(t) < 3 or t.lower() in _EN_STOPWORDS:
                continue
        elif len(t) < 2:
            continue
        if t not in out:
            out.append(t)
    return out


def load_routes():
    base = _base_dir()
    path = os.path.join(base, "routing-triggers.json")
    try:
        with open(path, encoding="utf-8-sig") as fh:
            routes = list(json.load(fh).get("routes", []))
    except (OSError, ValueError):
        routes = []
    known = {r.get("skill") for r in routes}
    skills_dir = os.path.join(base, "skills")
    if os.path.isdir(skills_dir):
        for entry in sorted(os.listdir(skills_dir)):
            if entry in known:
                continue
            sp = os.path.join(skills_dir, entry, "SKILL.md")
            if not os.path.isfile(sp):
                continue
            name, desc = _parse_frontmatter(sp)
            phrases = _extract_phrases(desc)
            if phrases:
                routes.append({
                    "skill": name or entry,
                    "patterns": [_phrase_pattern(p) for p in phrases],
                    "dynamic": True,
                })
    return routes


def _discover_agents():
    """Dynamically discover all installed agents under .claude/agents or .agents/agents (no hardcoded count)."""
    agents_dir = os.path.join(_base_dir(), "agents")
    found = []
    if not os.path.isdir(agents_dir):
        return found
    for fn in sorted(os.listdir(agents_dir)):
        if not fn.endswith(".md"):
            continue
        p = os.path.join(agents_dir, fn)
        name, desc = _parse_frontmatter(p)
        found.append((name or fn[:-3], desc, p))
    return found


def _suggest_agents(prompt, skills_hit):
    """Suggest installed agents relevant to the matched skills or prompt (adaptive, zero-config)."""
    agents = _discover_agents()
    if not agents:
        return []
    skill_set = set(skills_hit)
    picked = []
    for name, desc, path in agents:
        score = 0
        try:
            with open(path, encoding="utf-8-sig") as fh:
                body = fh.read(2048)
        except OSError:
            body = ""
        cited = set(re.findall(r"`/([a-z][a-z0-9-]+)`", body))
        if cited & skill_set:
            score += 3
        for phrase in _extract_phrases(desc):
            if re.search(_phrase_pattern(phrase), prompt, re.I):
                score += 2
                break
        if re.search(_phrase_pattern(name), prompt, re.I):
            score += 2
        if score > 0:
            picked.append((score, name))
    picked.sort(key=lambda x: (-x[0], x[1]))
    return [n for _, n in picked[:4]]


def _json(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _installed(kind, name):
    """Is this CLI / MCP server / plugin installed for the current host? Looks at names only, never at config values."""
    base, home = _base_dir(), os.path.expanduser("~")
    agy, vault = os.path.basename(base) == ".agents", os.path.dirname(base)
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")  # when set, Claude Code keeps .claude.json and plugins/ in it
    if kind == "cli":
        return bool(shutil.which(name))
    if kind == "mcp":
        files = ([os.path.join(base, "mcp_config.json"), os.path.join(home, ".gemini", "config", "mcp_config.json")] if agy
                 else [os.path.join(vault, ".mcp.json"), os.path.join(cfg or home, ".claude.json")])
        return any(name in (_json(f).get("mcpServers") or {}) for f in files)
    if kind == "plugin":
        if agy:
            return os.path.isdir(os.path.join(home, ".gemini", "config", "plugins", name))
        plugins = _json(os.path.join(cfg or os.path.join(home, ".claude"), "plugins", "installed_plugins.json")).get("plugins") or {}
        return any(k.split("@")[0] == name for k in plugins)
    return False


def capabilities(prompt):
    """[capability] line: installed MCP servers / CLIs / plugins whose patterns match the prompt, or ''."""
    found = []
    for c in _json(os.path.join(_base_dir(), "routing-triggers.json")).get("capabilities", []):
        if any(re.search(p, prompt, re.I) for p in c["patterns"]):
            kind = next((k for k in c["kinds"] if _installed(k, c["name"])), None)
            if kind:
                found.append("`%s`（%s）%s" % (c["name"], kind.upper() if kind != "plugin" else "插件", c["hint"]))
    return "[capability] 本机已装，合适时可以用：%s。" % "；".join(found) if found else ""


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
    msg = ("[routing] 本请求对应项目 Skill `/%s`（触发词：%s）。%s实质性工作先用 Skill 工具调用它，不等研究者点名；小改动、短问题或触发词不切题时直接做。" % (primary, trigger, adapt_note))
    if others:
        msg += "该 Skill 执行中可能还涉及：%s（可在流程内按需调用）。" % "、".join("/" + o for o in others)
    agents = _suggest_agents(prompt, [primary] + others)
    if agents:
        msg += "可自适应协作的子 Agent（无需用户显式指定，按需调用）：%s。" % "、".join(agents)
    if grill:
        msg += ("动笔前可简短复述目标，只问会改变结果的问题（可用 `grill-me` 或 `.claude/skills/paper-outline/SKILL.md` 第 0 节「写作前拷问」）。")
    msg += "概念性短问题可直接回答。"
    return msg


def rule_memory_lines(prompt, cwd=None, session=None, skill=None):
    """(shown to the researcher, [rules] context): standing rules in the prompt are kept, rules this step needs come back."""
    sys.path.insert(0, os.path.join(_base_dir(), "scripts"))
    import rule_memory as rm
    vault = rm.find_vault(cwd)
    if not vault:
        return "", ""
    active = _active_state(cwd)
    project = active[0] if active else None
    if skill:
        scenes = rm.SKILL_SCENES.get(skill, [])
        return "", rm.recall(vault, scenes + [s for s in rm.scenes_of(prompt) if s not in scenes], session, project) if scenes else ""
    saved, ctx = [], []
    try:
        saved = rm.capture(vault, prompt, project)
    except OSError:
        pass
    shown = ""
    if saved:
        shown = "[规则已记入记忆] " + "；".join("%s（%s）%s" % (i, scope, r) for i, r, scope in saved) + "。写到相应部分会自动调出；不需要就说“删除规则 %s”。" % saved[0][0]
        ctx.append("[rules] 已自动记入 `Meta/memory/writing-rules.md`：%s。本次就照做；场景或表述不准时用 `rule_memory.py edit` 改好，与旧规则冲突时删旧留新，只是一次性要求就 `remove`。" % "、".join(i for i, _r, _s in saved))
    elif re.search(r"(?:删除|删掉|忘掉|撤销|取消|修改|改写).{0,6}规则\s*R?\d+|(?:列出|查看|有哪些).{0,8}规则", prompt, re.I):
        ctx.append("[rules] 研究者的规则记忆用 `python %s/scripts/rule_memory.py list|edit|remove` 查看和修改。" % os.path.basename(_base_dir()))
    elif rm.maybe_rule(prompt):
        ctx.append("[rules] 这句若是长期适用的要求（不只针对眼前这一处），用 `python %s/scripts/rule_memory.py add \"<规则>\" --scene <场景>` 记下并告诉研究者；一次性要求不记。" % os.path.basename(_base_dir()))
    if not DESIGN_CONCEPT.search(prompt):
        scenes = rm.scenes_of(prompt)
        cmd = re.match(r"/([\w-]+)", prompt)
        if cmd:
            scenes = rm.SKILL_SCENES.get(cmd.group(1), []) + scenes
        elif not scenes and active and ADVANCE_CUE.search(prompt):  # a bare "continue": the current stage says what is needed
            st = next((s for s in _json(os.path.join(_base_dir(), "pipeline-stages.json")).get("stages", []) if s["id"] == active[2]), {})
            scenes = rm.scenes_of(st.get("name", "") + st.get("gate", ""))
            scenes += ["写作"] if rm.WRITING.search(st.get("name", "")) else []
        if rm.WRITING.search(prompt) and (scenes or re.search(r"论文|正文|全文|稿", prompt)):
            scenes = ["写作"] + scenes
        ctx.append(rm.recall(vault, list(dict.fromkeys(scenes)), session, project))
    return shown, "\n".join(c for c in ctx if c)


def full_hint(prompt, cwd=None):
    parts = [hint(prompt, cwd=cwd)]
    try:
        parts.append(step_hint(prompt, cwd=cwd))
    except Exception:
        pass
    try:
        parts.append(design_hint(prompt, cwd=cwd))
    except Exception:
        pass
    try:
        parts.append(econ_refs(prompt))
    except Exception:
        pass
    try:
        parts.append(plot_hint(prompt))
    except Exception:
        pass
    try:
        parts.append(zotero_hint(prompt))
    except Exception:
        pass
    try:
        parts.append(sync_hint(prompt))
    except Exception:
        pass
    try:
        parts.append(redesign_hint(prompt))
    except Exception:
        pass
    try:
        parts.append(iv_fail_hint(prompt))
    except Exception:
        pass
    try:
        parts.append(need_hint(prompt))
    except Exception:
        pass
    try:
        parts.append(lit_sources_hint(prompt))
    except Exception:
        pass
    try:
        parts.append(capabilities(prompt))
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
        if data.get("hook_event_name") == "PostToolUse":  # a project Skill was just loaded
            ti = data.get("tool_input") or {}
            skill = (ti.get("skill") or "").lstrip("/")
            line = step_line(skill) if data.get("tool_name") == "Skill" else ""
            if data.get("tool_name") == "Skill":
                try:
                    line = "\n".join(x for x in (line, rule_memory_lines(str(ti.get("args") or ""), cwd, data.get("session_id"), skill)[1]) if x)
                except Exception:
                    pass
            if line:
                sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": line}}, ensure_ascii=False) + "\n")
            return 0
        if data.get("hookEventName") == "PreInvocation":  # Antigravity
            text = (data.get("lastUserInput") or "").strip() if data.get("invocationNum", 0) == 0 else ""
            msg = full_hint(text, cwd=cwd) if text else ""
            try:
                msg = "\n".join(x for x in (msg,) + rule_memory_lines(text, cwd, data.get("conversationId")) if x) if text else ""
            except Exception:
                pass
            out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]} if msg else {}
            sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
            return 0
        prompt = (data.get("prompt") or "").strip()
        msg = full_hint(prompt, cwd=cwd)
        try:
            shown, rules = rule_memory_lines(prompt, cwd, data.get("session_id"))
            msg = "\n".join(x for x in (msg, rules) if x)
            if shown:  # JSON output is the only way to show the researcher a line
                sys.stdout.write(json.dumps({"systemMessage": shown, "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": msg}}, ensure_ascii=False) + "\n")
                return 0
        except Exception:
            pass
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
