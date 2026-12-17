#!/usr/bin/env python3
"""PreToolUse hook: remind about the outline before drafting AND auto-backup outline/manuscript on edit.

Matcher: Write|Edit|MultiEdit (Claude Code); any tool call (agy; the hook filters by itself).

1. Auto-backup with timestamp: before modifying an EXISTING <project>/paper/outline.md, draft*.md,
   polished.md or final.md, copy the previous file into <project>/paper/versions/<stem>-YYYYMMDD-HHMMSS.md
   (at most one per file per 10 minutes) and append a timestamped line to <project>/paper/versions/change-log.md.
2. Outline reminder: applies to writes of <project>/paper/draft*.md (the manuscript body). The outline is the
   sibling <project>/paper/outline.md (see Templates/paper-outline.md).
  - outline missing, empty, or still the blank template (no filled claim row in the Claim List)
      -> REMIND: write the outline first (/paper-outline), then draft.
  - outline filled but still "status: draft" and the draft file does not exist yet (first creation)
      -> REMIND: the outline is not settled yet.
  - otherwise silent.
The reminder never blocks: the researcher may skip manuscript steps. ERC_ALLOW_NO_OUTLINE=1 silences it.
Fails open: malformed input or any unexpected error allows the call.
Also runs as an Antigravity (agy) PreToolUse hook.
"""
import datetime
import json
import os
import re
import shutil
import sys

FILE_TOOLS = ("Write", "Edit", "MultiEdit")
DRAFT_RE = re.compile(r"(?:^|/)paper/draft[^/]*\.md$", re.I)
PROJECT_RE = re.compile(r"(?:^|/)01-research-projects/[^/]+/project\.md$", re.I)
BACKUP_RE = re.compile(r"(?:^|/)paper/(outline|draft[^/]*|polished|final)\.md$", re.I)
CLAIM_ROW = re.compile(r"^\|\s*C\d+\s*\|([^|]*)\|", re.M)
PLACEHOLDER = re.compile(r"^[\s…\.\-—_]*$")
BURST_SECONDS = 600
AGY = False
AGY_TOOLS = {"write_file": ("Write", "Path", "Content"), "edit_file": ("Edit", "Path", "Replacement")}
GAP_5Y_RE = re.compile(r"(?:最近|近)\s*[5五]\s*年|last\s*5\s*years?|past\s*5\s*years?", re.I)
GAP_1Y_RE = re.compile(r"(?:最近|近|最新)\s*[1一]\s*年|近\s*12\s*个月|last\s*(?:1\s*)?year|past\s*year", re.I)
THEORY_INC_RE = re.compile(r"理论增量|新理论框架|理论边际贡献|theoretical\s+increment|new\s+theoretical\s+frame", re.I)
METHOD_INC_RE = re.compile(r"方法增量|方法论增量|识别增量|method(?:ological)?\s+increment", re.I)
FEAS_RE = re.compile(r"可行性|数据可得|外生变异|feasibilit", re.I)


def out_json(obj):
    sys.stdout.buffer.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def done():
    if AGY:
        out_json({"decision": "ask"})  # neutral: keeps agy's normal permission flow
    sys.exit(0)


def remind(msg):
    msg = "提醒（可跳过）：" + msg
    out_json({"decision": "ask", "reason": msg} if AGY else {
        "systemMessage": msg, "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": msg}})
    sys.exit(0)


def normalize(data):
    """Return (tool, file_path, incoming_text) in Claude Code terms for either host."""
    global AGY
    if "toolCall" in data:
        AGY = True
        tc = data.get("toolCall") or {}
        args = tc.get("args") or {}
        name, src_key, txt_key = AGY_TOOLS.get(tc.get("name", ""), ("", "", ""))
        return name, (args.get(src_key, "") if name else ""), (str(args.get(txt_key) or "") if name else "")
    ti = data.get("tool_input", {}) or {}
    txt = str(ti.get("content") or ti.get("new_string") or "")
    return data.get("tool_name", ""), ti.get("file_path") or "", txt


def status_of(text):
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return ""
    s = re.search(r"^status:\s*(\S+)", m.group(1), re.M)
    return s.group(1).strip("\"'").lower() if s else ""


def backup_existing(absp):
    """Snapshot an existing outline/draft/polished/final file into paper/versions/ with timestamp and log it."""
    if not os.path.isfile(absp):
        return
    pdir = os.path.dirname(absp)
    vdir = os.path.join(pdir, "versions")
    os.makedirs(vdir, exist_ok=True)
    now = datetime.datetime.now().astimezone()
    stem = os.path.splitext(os.path.basename(absp))[0]
    for n in os.listdir(vdir):  # one snapshot per editing burst: a 30-edit revision must not leave 30 copies
        m = re.fullmatch(re.escape(stem) + r"-(\d{8}-\d{6})(?:-\d+)?\.md", n)
        if m and 0 <= (now.replace(tzinfo=None) - datetime.datetime.strptime(m.group(1), "%Y%m%d-%H%M%S")).total_seconds() < BURST_SECONDS:
            return
    ts_file = now.strftime("%Y%m%d-%H%M%S")
    ts_human = now.strftime("%Y-%m-%d %H:%M:%S")
    dst = os.path.join(vdir, "%s-%s.md" % (stem, ts_file))
    n = 1
    while os.path.exists(dst):
        dst = os.path.join(vdir, "%s-%s-%d.md" % (stem, ts_file, n))
        n += 1
    shutil.copy2(absp, dst)
    logp = os.path.join(vdir, "change-log.md")
    if not os.path.exists(logp):
        with open(logp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# 大纲与稿件修改时间记录（自动备份）\n\n")
    with open(logp, "a", encoding="utf-8", newline="\n") as fh:
        fh.write("- %s | `%s` -> `versions/%s`\n" % (ts_human, os.path.basename(absp), os.path.basename(dst)))


def main():
    global AGY
    raw = ""
    try:
        raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
        data = json.loads(raw)
        tool, fp, incoming = normalize(data)
        cwd = data.get("cwd") or os.getcwd()
    except Exception:
        AGY = '"toolCall"' in raw
        done()
    if tool not in FILE_TOOLS or not fp:
        done()
    absp = os.path.normpath(fp if os.path.isabs(fp) else os.path.join(cwd, fp))
    norm = absp.replace("\\", "/")
    if PROJECT_RE.search(norm) and os.environ.get("ERC_ALLOW_NO_GAP_AUDIT", "").strip().lower() not in ("1", "true", "yes"):
        existing = ""
        if os.path.isfile(absp):
            try:
                with open(absp, "rb") as fh:
                    existing = fh.read().decode("utf-8-sig", "replace")
            except OSError:
                existing = ""
        body = existing + "\n" + incoming
        missing = []
        if not (GAP_5Y_RE.search(body) and GAP_1Y_RE.search(body)):
            missing.append("近5年与近1年理论文献缺口审计（Known vs Unknown 的不一致/争议/冲突，定位理论/概念/视角/方法论/方法/分析/样本/含义缺口）")
        if not THEORY_INC_RE.search(body):
            missing.append("理论增量（相对既有概念框架的新理论机制或边界）")
        if not METHOD_INC_RE.search(body):
            missing.append("方法增量（识别策略/数据结构/估计推断推进）")
        if not FEAS_RE.search(body):
            missing.append("可行性检查（数据可得性、外生变异强度与资源边界）")
        if missing:
            remind("立项前（PROJECT.md）建议先完成以下审计再定题：" + "；".join(missing) + "。研究者决定跳过时照写，告知即可。")
        done()
    if "/paper/versions/" not in norm.lower() and BACKUP_RE.search(norm) and os.path.isfile(absp):
        try:
            backup_existing(absp)
        except Exception:
            pass
    if os.environ.get("ERC_ALLOW_NO_OUTLINE", "").strip().lower() in ("1", "true", "yes"):
        done()
    if not DRAFT_RE.search(norm):
        done()

    outline = os.path.join(os.path.dirname(absp), "outline.md")
    rel = os.path.relpath(outline, cwd).replace("\\", "/")
    howto = " 建议先运行 /paper-outline 写出论文大纲（主张清单、引言蓝图、章节计划）。" \
            "研究者要求跳过时照写，告知即可。"
    try:
        if not os.path.isfile(outline):
            remind("没有找到论文大纲 %s。%s" % (rel, howto))
        with open(outline, "rb") as fh:
            text = fh.read().decode("utf-8-sig", "replace")
        filled = [c for c in CLAIM_ROW.findall(text) if not PLACEHOLDER.match(c)]
        if len(text.strip()) < 200 or not filled:
            remind("论文大纲 %s 还是空模板（主张清单里没有已填写的主张）。%s" % (rel, howto))
        if tool == "Write" and not os.path.exists(absp) and status_of(text) in ("", "draft"):
            remind("大纲 %s 仍是 status: draft。大纲定稿后把 status 改为 approved；研究者要求跳过时照写，告知即可。" % rel)
    except SystemExit:
        raise
    except Exception:
        done()
    done()


if __name__ == "__main__":
    main()
