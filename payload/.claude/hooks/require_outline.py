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
BACKUP_RE = re.compile(r"(?:^|/)paper/(outline|draft[^/]*|polished|final)\.md$", re.I)
CLAIM_ROW = re.compile(r"^\|\s*C\d+\s*\|([^|]*)\|", re.M)
PLACEHOLDER = re.compile(r"^[\s…\.\-—_]*$")
BURST_SECONDS = 600
AGY = False
AGY_TOOLS = {"write_file": ("Write", "Path", "file_path"), "edit_file": ("Edit", "Path", "file_path")}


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
    """Return (tool, file_path) in Claude Code terms for either host."""
    global AGY
    if "toolCall" in data:
        AGY = True
        tc = data.get("toolCall") or {}
        args = tc.get("args") or {}
        name, src_key, _ = AGY_TOOLS.get(tc.get("name", ""), ("", "", ""))
        return name, (args.get(src_key, "") if name else "")
    return data.get("tool_name", ""), (data.get("tool_input", {}) or {}).get("file_path") or ""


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
        tool, fp = normalize(data)
        cwd = data.get("cwd") or os.getcwd()
    except Exception:
        AGY = '"toolCall"' in raw
        done()
    if tool not in FILE_TOOLS or not fp:
        done()
    absp = os.path.normpath(fp if os.path.isabs(fp) else os.path.join(cwd, fp))
    norm = absp.replace("\\", "/")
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
