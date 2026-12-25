#!/usr/bin/env python3
"""PreToolUse hook: file new Stata / R / Python scripts under 01-Research-Projects/<project>/code/<lang>/ automatically.

Matcher: Write (Claude Code only; Edit/Bash writes are not intercepted).

When a NEW file with a code extension is written anywhere that is not already
01-Research-Projects/<project>/code/<lang>/... (or 09-Code/<lang>/_shared/ for cross-project code), the call is rewritten (updatedInput) to that path and the model is told
the new location (additionalContext), so later Bash/PowerShell runs use the right path.

  language by extension : .do .ado -> stata | .R .Rmd -> R | .py .ipynb -> python
  project, in this order : 01-Research-Projects/<project>/...  ->  that project
                           the only active project (STATE.json active)  ->  it
                           the only project directory                   ->  it
                           otherwise -> ASK the researcher: name the project, or approve the path.

Left alone: existing files (overwrites), hidden/underscore dirs (.claude, .agents, _vendor, _erc-*),
thesis/, Meta/, Templates/, 03-Data/, 11-Archive/, <project>/replication/ and anything outside the vault.
Escape hatch (researcher only): ERC_ALLOW_ANY_CODE_PATH=1.
Fails open on malformed input or any unexpected error.
"""
import glob
import json
import os
import re
import sys

LANG = {".do": "stata", ".ado": "stata", ".r": "R", ".rmd": "R", ".py": "python", ".ipynb": "python"}
ECON_RECIPE = {"stata": "stata-recipes.md", "R": "r-recipes.md", "python": "python-recipes.md"}
EXEMPT_TOP = {"thesis", "meta", "templates", "03-data", "11-archive"}
PROJECTS = "01-Research-Projects"
CODE = "09-Code"
STATA_CD_RE = re.compile(r"(?im)^\s*cd\s+\S")
PY_GEO_OP_RE = re.compile(r"\b(?:geopandas|sjoin|sjoin_nearest)\b|\.(?:buffer|distance|area)\b")
PY_GEO_CRS_RE = re.compile(r"\bto_crs\s*\(")
PY_PLOT_RE = re.compile(r"\b(?:matplotlib|seaborn)\b|\b(?:plt|sns)\.")
R_PLOT_RE = re.compile(r"\b(?:ggplot|ggsave)\s*\(")


def econ_guard(lang, content):
    """Return a concise Claude Code additionalContext note for new analysis scripts when guardrails are missing."""
    if not content or not content.strip():
        return ""
    warns = []
    if "DECISIONS LOG" not in content:
        warns.append("脚本头缺少 DECISIONS LOG（未获确认的推断须标 [HUMAN: please confirm]）")
    if lang == "stata":
        if STATA_CD_RE.search(content):
            warns.append("检测到 cd 切换目录（改用项目根路径宏以保证可复现）")
    extra_refs = [".claude/skills/econometric-analysis/references/data-discipline.md"]
    if lang == "python" and PY_GEO_OP_RE.search(content) and not PY_GEO_CRS_RE.search(content):
        warns.append("检测到空间几何度量/空间连接但未见 to_crs() 投影变换（严禁在 EPSG:4326 经纬度上直接算距离/面积/缓冲区）")
        extra_refs.append(".claude/skills/econometric-analysis/references/spatial-geodata.md")
    if lang == "python" and PY_PLOT_RE.search(content) and "erc.mplstyle" not in content and "nature.mplstyle" not in content:
        warns.append("Python 绘图脚本未加载默认样式 Templates/plot-style/erc.mplstyle（请先 plt.style.use('Templates/plot-style/erc.mplstyle')）")
        extra_refs.append(".claude/skills/scientific-visualization/SKILL.md")
    if lang == "R" and R_PLOT_RE.search(content) and "erc_theme.R" not in content:
        warns.append("R 绘图脚本未加载默认主题 Templates/plot-style/erc_theme.R（请先 source('Templates/plot-style/erc_theme.R') 并使用 theme_erc()）")
        extra_refs.append(".claude/skills/scientific-visualization/SKILL.md")
    if not warns:
        return ""
    ref = ".claude/skills/econometric-analysis/references/%s" % ECON_RECIPE.get(lang, "data-discipline.md")
    return "计量护栏（%s）：%s。按需参考 %s。" % (
        lang, "；".join(warns), "、".join([ref] + extra_refs)
    )


def out_json(obj):
    sys.stdout.buffer.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def ask(msg):
    # the researcher decides in the permission prompt (shown in auto mode too)
    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask",
        "permissionDecisionReason": "route_code：" + msg}}) + "\n")
    sys.stdout.flush()
    sys.exit(0)


def project_dirs(vault):
    root = os.path.join(vault, PROJECTS)
    try:
        return sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    except OSError:
        return []


def pick_project(vault):
    """Only active project, else only project directory, else None."""
    active = []
    for p in glob.glob(os.path.join(vault, PROJECTS, "*", "STATE.json")):
        try:
            with open(p, encoding="utf-8-sig") as fh:
                if json.load(fh).get("active"):
                    active.append(os.path.basename(os.path.dirname(p)))
        except (OSError, ValueError):
            continue
    if len(active) == 1:
        return active[0]
    dirs = project_dirs(vault)
    return dirs[0] if not active and len(dirs) == 1 else None


def route(parts, lang, vault):
    """Target path parts under the vault, or None to leave as is; raises LookupError when no project.
    Project code lives with the project; only cross-project code stays in 09-Code/<lang>/_shared/."""
    top = parts[0].lower()
    langs = ("python", "r", "stata")
    if top == CODE.lower():
        rest = parts[2:] if len(parts) > 1 and parts[1].lower() in langs else parts[1:]
        if rest and rest[0].lower() == "_shared":
            return [CODE, lang] + rest
        if len(rest) >= 2:
            return [PROJECTS, rest[0], "code", lang] + rest[1:]
        project = pick_project(vault)
        if not project:
            raise LookupError
        return [PROJECTS, project, "code", lang] + rest
    if top == PROJECTS.lower() and len(parts) >= 3:
        if len(parts) > 3 and parts[2].lower() == "replication":
            return None
        rest = parts[2:]
        if rest[0].lower() in ("code", "scripts", "09-code") and len(rest) > 1:
            rest = rest[1:]
        if rest[0].lower() in langs and len(rest) > 1:
            rest = rest[1:]
        return [PROJECTS, parts[1], "code", lang] + rest
    project = pick_project(vault)
    if not project:
        raise LookupError
    return [PROJECTS, project, "code", lang, parts[-1]]


REGRESSION_RE = re.compile(r"(?im)\b(?:reghdfe|ivreghdfe|ivreg2?|xtreg|areg|csdid|rdrobust|feols|fepois|felm|PanelOLS|IV2SLS)\b|\bsmf\.(?:ols|logit)\b|^\s*reg(?:ress)?\s")


def plan_hint(vault, parts, content):
    """One optional line per project when a regression script is written before any analysis plan exists."""
    if len(parts) < 3 or parts[0] != PROJECTS or not REGRESSION_RE.search(content):
        return ""
    pdir = os.path.join(vault, PROJECTS, parts[1])
    if not os.path.isdir(pdir) or glob.glob(os.path.join(glob.escape(pdir), "**", "analysis-plan.md"), recursive=True):
        return ""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
    import orchestrator as orc
    if not orc.hint_once(vault, "plan:" + parts[1]):
        return ""
    return "（可选）项目 %s 还没有 analysis-plan.md，需要时可补一张设计卡；脚本照常写入，本项目只提示这一次。" % parts[1]


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace"))
        if data.get("tool_name") != "Write":
            return
        ti = data.get("tool_input", {}) or {}
        fp = ti.get("file_path") or ""
        lang = LANG.get(os.path.splitext(fp)[1].lower())
        if not fp or not lang or os.environ.get("ERC_ALLOW_ANY_CODE_PATH", "").strip().lower() in ("1", "true", "yes"):
            return
        vault = os.path.abspath(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
        absp = os.path.normpath(fp if os.path.isabs(fp) else os.path.join(data.get("cwd") or vault, fp))
        if os.path.exists(absp):
            return
        rel = os.path.relpath(absp, vault).replace("\\", "/")
        parts = rel.split("/")
        if parts[0] == "..":
            return
        if parts[0].startswith((".", "_")) or parts[0].lower() in EXEMPT_TOP:
            return
        try:
            target = route(parts, lang, vault)
        except LookupError:
            ask("%s 是 %s 脚本，应放在 %s/<项目>/code/%s/ 下（多项目共用的放 %s/%s/_shared/），但无法判断属于哪个项目（没有唯一的进行中项目）。"
                  "放行则按原路径写入；拒绝后可让 AI 写到 %s/<项目>/code/%s/%s。" % (rel, lang, PROJECTS, lang, CODE, lang, PROJECTS, lang, parts[-1]))
            return
        if target is None:
            return
        guard = " ".join(x for x in (econ_guard(lang, ti.get("content") or ""),
                                     plan_hint(vault, target, ti.get("content") or "")) if x)
        if target == parts:
            if guard:
                out_json({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                                 "permissionDecisionReason": guard, "additionalContext": guard}})
            return
    except SystemExit:
        raise
    except Exception:
        return
    new_rel = "/".join(target)
    new_ti = dict(ti)
    new_ti["file_path"] = os.path.join(vault, *target)
    note = "route_code：%s 脚本已自动归档到 %s（原路径 %s）。之后运行/引用该脚本请使用新路径。" % (lang, new_rel, rel)
    if guard:
        note = note + " " + guard
    out_json({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                     "permissionDecisionReason": note, "updatedInput": new_ti,
                                     "additionalContext": note}})


if __name__ == "__main__":
    main()
