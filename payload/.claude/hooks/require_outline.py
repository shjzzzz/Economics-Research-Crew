#!/usr/bin/env python3
"""PreToolUse hook: auto-backup outline/manuscript on edit.

Matcher: Write|Edit|MultiEdit (Claude Code); any tool call (agy; the hook filters by itself).

Before modifying an EXISTING <project>/paper/outline.md, draft*.md, polished.md or final.md, copy the previous file
into <project>/paper/versions/<stem>-YYYYMMDD-HHMMSS.md (at most one per file per 10 minutes) and append a
timestamped line to <project>/paper/versions/change-log.md. Nothing is ever refused or reminded.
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
BACKUP_RE = re.compile(r"(?:^|/)paper/(outline|draft[^/]*|polished|final)\.md$", re.I)
BURST_SECONDS = 600
AGY = False
AGY_TOOLS = {"write_file": ("Write", "Path", "Content"), "edit_file": ("Edit", "Path", "Replacement")}


def out_json(obj):
    sys.stdout.buffer.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def done():
    if AGY:
        out_json({"decision": "ask"})  # neutral: keeps agy's normal permission flow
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
    if "/paper/versions/" not in norm.lower() and BACKUP_RE.search(norm) and os.path.isfile(absp):
        try:
            backup_existing(absp)
        except Exception:
            pass
    done()


if __name__ == "__main__":
    main()
