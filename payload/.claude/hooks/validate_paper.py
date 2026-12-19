#!/usr/bin/env python3
"""PostToolUse hook: check a paper draft right after it is written (Claude Code).

Applies to Markdown files under 01-Research-Projects/<project>/paper/. Feeds back (exit 2, stderr) when
  - a citation key [@key] is not in Meta/citation-map.json            (invented or mistyped reference)
  - a {{res:id}} placeholder is not in Meta/results-ledger.json       (invented or mistyped result)
  - a double minus after 减少/下降 (减少-100元) or straight quotes in Chinese prose (Word turns them into two right quotes)
Self-contained & lightweight: avoids importing paper_tools.py or hashing source files on the hot path.
Unverified-but-registered citations and bare statistics are reported by `paper_tools.py cite/results check`.
Fails open.
"""
import glob
import json
import os
import re
import sys
import time

CODE_FENCE = re.compile(r"```.*?```", re.S)
CITE_GROUP = re.compile(r"\[([^\[\]]*@[^\[\]]*)\]")
CITE_KEY = re.compile(r"@([A-Za-z][A-Za-z0-9_:\-]*)")
NEG_DROP = re.compile(r"(?:减少|下降|降低|下滑|缩减)(?:了|约|达|至)?\s*[-−－–]\s*\d")
STRAIGHT_Q = re.compile(r'(?<=[\u4e00-\u9fff，。；：、！？（）])"|"(?=[\u4e00-\u9fff，。；：、！？（）])')
OPEN_Q = re.compile(r"⟦问：[^⟧]*⟧")
SPEC_ID_RE = re.compile(r"\b[A-Za-z0-9_\-]+\.s\d+\b")
FALSIFY_RE = re.compile(r"证伪|falsif", re.I)
POST_HOC_LEAK_RE = re.compile(
    r"事后(?:设定|补充|检验|分析|调整|加入|性质)|"
    r"看过[^。；，\n]{0,12}结果[^。；，\n]{0,12}(?:补充|加入|调整|新增)|"
    r"(?:未|非)?预先登记|偏离[^。；，\n]{0,12}(?:分析计划|预设)"
)
DEFENSIVE_LEAK_RE = re.compile(
    r"(?:本文|本研究|本论文)(?:的|仍?存在(?:以下|若干|一定)?|具有)(?:局限|不足|缺陷)|"
    r"(?:尽管|虽然|诚然|不可否认)[，,]?(?:本文|本研究)(?:存在|未能|尚未|仍有)[^。；\n]{0,20}(?:局限|不足|未能|尚未)"
)
PLACEHOLDER = re.compile(r"\{\{res:([A-Za-z0-9_.\-:]+?)(?::(\d+|pct\d?|c\d?|se\d?|sig))?\}\}")


def find_vault(start):
    d = os.path.abspath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(d, "Meta")) and os.path.isdir(os.path.join(d, "01-Research-Projects")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def load_entries(path):
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8-sig") as fh:
        return (json.load(fh) or {}).get("entries", {})


def _check_file(vault, path):
    nl = path.replace("\\", "/").lower()
    base = os.path.basename(nl)
    is_paper = "/paper/" in nl and "/paper/versions/" not in nl and not base.startswith("worklog-") and base != "handoff.md"
    is_plan = base == "analysis-plan.md" and "/paper/" not in nl
    if not nl.endswith(".md") or "01-research-projects/" not in nl or not (is_paper or is_plan):
        return []
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        text = CODE_FENCE.sub("", fh.read())
    rel = os.path.relpath(path, vault).replace("\\", "/")
    if is_plan:
        problems = []
        if not SPEC_ID_RE.search(text):
            problems.append("%s：未发现预设规格编号（如 <项目>.s1）；请按 Templates/analysis-plan.md 补全规格 id 以便跨阶段衔接" % rel)
        if not FALSIFY_RE.search(text):
            problems.append("%s：未发现证伪标准（什么结果会证伪主结论）；请在威胁—检验矩阵中事前写明证伪条件" % rel)
        return problems
    c_entries = load_entries(os.path.join(vault, "Meta", "citation-map.json"))
    parts = rel.split("/")
    proj_res = (os.path.join(vault, "01-Research-Projects", parts[1], "results-ledger.json")
                if len(parts) >= 3 and parts[0].lower() == "01-research-projects" else "")
    res_file = proj_res if (proj_res and os.path.isfile(proj_res)) else os.path.join(vault, "Meta", "results-ledger.json")
    r_entries = load_entries(res_file)
    c_errs = sorted({
        "%s：引用键 @%s 不在引文表中" % (rel, k)
        for grp in CITE_GROUP.findall(text)
        for k in CITE_KEY.findall(grp)
        if k not in c_entries
    })
    r_errs = sorted({
        "%s：{{res:%s}} 不在结果登记簿中" % (rel, mo.group(1))
        for mo in PLACEHOLDER.finditer(text)
        if mo.group(1) not in r_entries
    })
    prose = re.sub(r"<!--.*?-->", "", re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S), flags=re.S)
    style = ["%s：双重负号“%s”（写“减少100元”，不写“减少-100元”）" % (rel, mo.group(0)) for mo in NEG_DROP.finditer(prose)][:3]
    if STRAIGHT_Q.search(prose):
        style.append("%s：中文正文用了直引号 \"，转 Word 会变成两个右引号；改用“”" % rel)
    if base != "outline.md":
        is_reply = base.startswith(("rebuttal", "response", "reply"))  # replies answer truthfully when asked
        for mo in [] if is_reply else list(POST_HOC_LEAK_RE.finditer(prose))[:2]:
            style.append("%s：禁止在稿件/脚注中出现“%s”（不得交代事前/事后、预先登记或偏离分析计划）；请删除该表述" % (rel, mo.group(0)))
        for mo in list(DEFENSIVE_LEAK_RE.finditer(prose))[:2]:
            style.append("%s：禁止防御性/辩护性写法“%s”；请改为正面推进逻辑" % (rel, mo.group(0)))
    if base == "outline.md":
        qs = OPEN_Q.findall(prose)
        if qs:
            style.append("%s：大纲含 %d 处未决问题（如 %s）；过 S8 关卡前需清零（运行 paper_tools.py questions 查看）" % (rel, len(qs), qs[0][:30]))
    return c_errs + r_errs + style


def _handle_stop(data):
    """Stop hook: verify recently edited paper drafts with a hard 3-try circuit breaker."""
    cwd = data.get("cwd") or os.getcwd()
    vault = find_vault(cwd)
    if not vault:
        return
    now_t = time.time()
    recent = []
    for p in glob.glob(os.path.join(vault, "01-Research-Projects", "*", "paper", "*.md")):
        b = os.path.basename(p).lower()
        if b.startswith("worklog-") or b in ("handoff.md", "outline.md"):
            continue
        try:
            if now_t - os.path.getmtime(p) <= 300:
                recent.append(p)
        except OSError:
            continue
    state_p = os.path.join(vault, ".erc-stop-retries.json")
    if not recent:
        if os.path.isfile(state_p):
            try:
                os.remove(state_p)
            except OSError:
                pass
        return
    problems = []
    for p in sorted(recent):
        problems.extend(_check_file(vault, p))
    if not problems:
        if os.path.isfile(state_p):
            try:
                os.remove(state_p)
            except OSError:
                pass
        return
    tries = 0
    if os.path.isfile(state_p):
        try:
            with open(state_p, encoding="utf-8") as fh:
                tries = int((json.load(fh) or {}).get("tries") or 0)
        except Exception:
            tries = 0
    tries += 1
    if tries >= 3:
        try:
            if os.path.isfile(state_p):
                os.remove(state_p)
        except OSError:
            pass
        return  # hard 3-try cap: let Claude stop and report to the researcher
    try:
        with open(state_p, "w", encoding="utf-8") as fh:
            json.dump({"tries": tries}, fh)
    except OSError:
        pass
    reason = ("Stop 收口校验未通过（第 %d/3 次，请修正以下问题后再结束）：\n" % tries) + "\n".join("  - " + p for p in problems[:6])
    if len(reason) > 1800:
        reason = reason[:1780] + "\n…（已截断，其余项请运行 paper_tools.py doctor 查看）"
    sys.stdout.buffer.write((json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace"))
        if data.get("hook_event_name") == "Stop":
            _handle_stop(data)
            return
        fp = ((data.get("tool_input") or {}).get("file_path") or "")
        cwd = data.get("cwd") or os.getcwd()
        vault = find_vault(cwd)
        path = fp if os.path.isabs(fp) else os.path.join(cwd, fp)
        if not vault:
            return
        problems = _check_file(vault, path)
    except Exception:
        return
    if problems:
        msg = "WARNING（草稿已写入，请修正）：\n" + "\n".join("  - " + p for p in problems[:8]) + \
              "\n只能引用 Meta/citation-map.json 里的键、使用 Meta/results-ledger.json 里的结果；不要编造。导出 Word 用 paper_tools.py build（自动 lint）。\n"
        sys.stderr.buffer.write(msg.encode("utf-8"))
        sys.stderr.buffer.flush()
        sys.exit(2)


if __name__ == "__main__":
    main()
    sys.exit(0)
