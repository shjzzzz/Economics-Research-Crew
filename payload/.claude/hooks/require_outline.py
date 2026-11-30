#!/usr/bin/env python3
"""PreToolUse hook: no full-paper drafting before the researcher has an outline.

Matcher: Write|Edit|MultiEdit (Claude Code); any tool call (agy; the hook filters by itself).

Applies to writes of <project>/paper/draft*.md (the manuscript body). The outline is the sibling
<project>/paper/outline.md (see Templates/paper-outline.md).

  - outline missing, empty, or still the blank template (no filled claim row in the Claim List)
      -> BLOCK: write the outline first (/paper-outline), then draft.
  - outline filled but still "status: draft" and the draft file does not exist yet (first creation)
      -> ASK: the researcher must confirm the outline is settled before the full text starts.
  - otherwise allow.

Escape hatch (researcher only, set in the shell that starts the CLI): ERC_ALLOW_NO_OUTLINE=1.
Fails open: malformed input or any unexpected error allows the call. This hook only checks that an
outline exists and has content; whether it is any good is the job of the C1 gate and /academic-review.

Also runs as an Antigravity (agy) PreToolUse hook: input has "toolCall" (write_file/edit_file);
output is JSON "decision" deny/ask ("ask" is also the neutral answer, as in protect_raw.py).
"""
import json
import os
import re
import sys

FILE_TOOLS = ("Write", "Edit", "MultiEdit")
DRAFT_RE = re.compile(r"(?:^|/)paper/draft[^/]*\.md$", re.I)
CLAIM_ROW = re.compile(r"^\|\s*C\d+\s*\|([^|]*)\|", re.M)
PLACEHOLDER = re.compile(r"^[\s…\.\-—_]*$")
AGY = False
AGY_TOOLS = {"write_file": ("Write", "Path", "file_path"), "edit_file": ("Edit", "Path", "file_path")}


def out_json(obj):
    sys.stdout.buffer.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def done():
    if AGY:
        out_json({"decision": "ask"})  # neutral: keeps agy's normal permission flow
    sys.exit(0)


def block(msg):
    msg = "BLOCKED by require_outline hook: " + msg
    if AGY:
        out_json({"decision": "deny", "reason": msg})
        sys.exit(0)
    sys.stderr.buffer.write((msg + "\n").encode("utf-8"))
    sys.stderr.buffer.flush()
    sys.exit(2)


def ask(msg):
    msg = "require_outline hook: " + msg
    if AGY:
        out_json({"decision": "ask", "reason": msg})
    else:
        out_json({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                         "permissionDecisionReason": msg}})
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
    if os.environ.get("ERC_ALLOW_NO_OUTLINE", "").strip().lower() in ("1", "true", "yes"):
        done()
    if tool not in FILE_TOOLS or not fp:
        done()
    absp = os.path.normpath(fp if os.path.isabs(fp) else os.path.join(cwd, fp))
    if not DRAFT_RE.search(absp.replace("\\", "/")):
        done()

    outline = os.path.join(os.path.dirname(absp), "outline.md")
    rel = os.path.relpath(outline, cwd).replace("\\", "/")
    howto = " 请先运行 /paper-outline 写出论文大纲（主张清单、引言蓝图、章节计划），再起草全文。" \
            "（研究者确需跳过时，在启动 CLI 的终端里设置 ERC_ALLOW_NO_OUTLINE=1。）"
    try:
        if not os.path.isfile(outline):
            block("没有找到论文大纲 %s。%s" % (rel, howto))
        with open(outline, "rb") as fh:
            text = fh.read().decode("utf-8-sig", "replace")
        filled = [c for c in CLAIM_ROW.findall(text) if not PLACEHOLDER.match(c)]
        if len(text.strip()) < 200 or not filled:
            block("论文大纲 %s 还是空模板（主张清单里没有已填写的主张）。%s" % (rel, howto))
        if tool == "Write" and not os.path.exists(absp) and status_of(text) in ("", "draft"):
            ask("大纲 %s 仍是 status: draft。确认大纲已定稿、可以开始写全文吗？（定稿后把 status 改为 approved 即不再询问。）" % rel)
    except SystemExit:
        raise
    except Exception:
        done()
    done()


if __name__ == "__main__":
    main()
