#!/usr/bin/env python3
"""PreToolUse hook: protect immutable raw material.

Asks the researcher (permissionDecision "ask") before modification of anything under 03-Data/raw and
02-Literature/_sources (and the old names 06-Data/raw, 03-Literature/_sources of unmigrated vaults). Creating a NEW file via Write is allowed (importing
new raw material); overwriting/editing/deleting existing files needs approval.

Limits (be honest): Write/Edit/MultiEdit/NotebookEdit are checked exactly.
Bash and PowerShell tool commands are checked heuristically (destructive verbs, redirects, copy-to-dest
that mention a protected path); it cannot catch every shell construct.
Fails open (exit 0) on malformed hook input.

Also runs as an Antigravity (agy) PreToolUse hook: input has `toolCall`
(write_file/edit_file/run_command); output is JSON `decision` deny/ask (there "ask" is the neutral answer, so risky calls stay "deny").
"""
import json
import os
import re
import sys

# new names first; the old (pre-rename) names stay protected so an unmigrated vault keeps its guard
PROTECTED = ["03-data/raw", "02-literature/_sources", "06-data/raw", "03-literature/_sources"]
NO_DELETE_DIRS = ["01-research-projects", "02-literature", "06-theories", "07-methods", "08-research-notes", "05-areas", "10-writing", "11-archive", "04-moc", "meta",
                  "03-literature", "04-theories", "05-methods", "02-areas", "09-writing", "10-archive"]
FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
HARNESS_CFG = re.compile(r"/\.claude/(?:hooks/|scripts/|settings[^/]*\.json$)|/\.agents/(?:hooks|scripts)")  # the agent's own guard rails and checkers
SECRET_FILE = re.compile(r"(?i)(?:^|/)(?:\.env(?:\.[^/]+)?|id_rsa(?:\.pub)?|id_ed25519(?:\.pub)?|credentials\.json)$|/(?:\.ssh|\.aws)/")
IRREVERSIBLE_RM = re.compile(r"(?i)(?:rm\s+-[a-z]*r[a-z]*f|rm\s+-[a-z]*f[a-z]*r|remove-item\b[^\n;]*-recurse|rmdir\s+/s)")
FORCE_PUSH = re.compile(r"(?i)\bgit(?:\s+-c\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+push\b[^\n;]*(?:--force\b|-f\b|--force-with-lease\b)")
DESTRUCTIVE = re.compile(
    r"(?i)(?:^|[\s;&|(])(rm|rmdir|mv|move|del|erase|ren|rename|truncate|shred|"
    r"remove-item|move-item|rename-item|set-content|add-content|clear-content|out-file|tee)\b"
    r"|sed\s+-[a-z]*i"
)
DELETE_ONLY = re.compile(r"(?i)(?:^|[\s;&|(])(rm|rmdir|del|erase|remove-item)\b")
COPYLIKE = re.compile(r"(?i)(?:^|[\s;&|(])(cp|copy|xcopy|robocopy|copy-item)\b")
DEST_ARG = re.compile(r'''(?i)(?:^|\s)-dest(?:ination)?\s+(?:"([^"]+)"|'([^']+)'|(\S+))''')
SHELL_TOK = re.compile(r'''"([^"]*)"|'([^']*)'|(\S+)''')
REDIRECT = re.compile(r"(?:^|[^<\d])>>?\s*[\"']?([^\s\"'|;&]+)")


def norm(p):
    # unify separators and collapse repeats ("03-Data\\raw", "06-Data//raw")
    return re.sub(r"/+", "/", p.replace("\\", "/")).lower()


def is_protected(path):
    padded = "/" + norm(path).strip("/") + "/"
    return any(("/" + pr + "/") in padded for pr in PROTECTED)


def mentions_dir(norm_cmd, dirs):
    return any(re.search(r'(?:^|[\s"\'/;(&|])' + re.escape(d) + r'(?:$|[\s"\'/;)|&])', norm_cmd) for d in dirs)


AGY = False  # set when the input comes from Antigravity (agy) instead of Claude Code
# agy tool names / argument keys (confirmed by a live PreToolUse probe) -> Claude equivalents
AGY_TOOLS = {"write_file": ("Write", "Path", "file_path"), "edit_file": ("Edit", "Path", "file_path"),
             "read_file": ("Read", "Path", "file_path"), "run_command": ("Bash", "CommandLine", "command")}


def done():
    # agy expects JSON on stdout; "ask" keeps its normal permission flow ("allow" would auto-approve)
    if AGY:
        sys.stdout.write('{"decision":"ask"}\n')
    sys.exit(0)


def deny_hard(msg):
    if AGY:
        sys.stdout.write(json.dumps({"decision": "deny", "reason": "BLOCKED by protect_raw hook: " + msg}) + "\n")
        sys.exit(0)
    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "protect_raw（不可逆操作硬拦截）：" + msg}}) + "\n")
    sys.stdout.flush()
    sys.exit(0)


def block(msg, soft=False):
    if AGY and soft:  # agy's "ask" is its normal permission flow
        done()
    if AGY:
        sys.stdout.write(json.dumps({"decision": "deny", "reason": "BLOCKED by protect_raw hook: " + msg}) + "\n")
        sys.exit(0)
    # the researcher decides in the permission prompt (shown in auto mode too)
    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask",
        "permissionDecisionReason": "protect_raw：" + msg}}) + "\n")
    sys.stdout.flush()
    sys.exit(0)


def normalize(data):
    """Return (tool, tool_input) in Claude Code terms for either host."""
    global AGY
    if "toolCall" in data:
        AGY = True
        tc = data.get("toolCall") or {}
        args = tc.get("args") or {}
        name, src_key, dst_key = AGY_TOOLS.get(tc.get("name", ""), ("", "", ""))
        return name, ({dst_key: args.get(src_key, "")} if name else {})
    return data.get("tool_name", ""), (data.get("tool_input", {}) or {})


def main():
    global AGY
    raw = ""
    try:
        raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")  # hosts send UTF-8; Windows python would decode as GBK
        data = json.loads(raw)
        tool, ti = normalize(data)
    except Exception:
        AGY = '"toolCall"' in raw  # agy still needs a JSON answer when its input is unreadable
        done()
    cwd = data.get("cwd") or os.getcwd()

    if tool == "Read":
        fp = ti.get("file_path") or ""
        if fp and SECRET_FILE.search(norm(fp)):
            deny_hard("禁止读取密钥/凭据文件（%s），防止明文凭据写入长会话记录。" % fp)
        done()

    if tool in FILE_TOOLS:
        fp = ti.get("file_path") or ti.get("notebook_path") or ""
        if not fp:
            done()
        absp = os.path.normpath(fp if os.path.isabs(fp) else os.path.join(cwd, fp))
        try:
            real = os.path.realpath(absp)  # a junction or symlink inside the vault may point into raw data
        except (OSError, ValueError):
            real = absp
        if is_protected(absp) or is_protected(real):
            if tool == "Write" and not os.path.exists(absp):
                done()
            block("%s 要改动已有的原始资料（%s）。原始数据与文献原件默认只读，派生结果应写到 03-Data/processed；确需改动再放行。" % (tool, fp))
        if HARNESS_CFG.search(norm(absp)):
            block("%s 要改动 harness 自身的 hook 或设置（%s），这会改变 agent 受到的约束；确认是研究者要求的再放行。" % (tool, fp), soft=True)
        done()

    if tool in ("Bash", "PowerShell"):
        cmd = ti.get("command", "") or ""
        ncmd = norm(cmd)
        if IRREVERSIBLE_RM.search(cmd) and mentions_dir(ncmd, PROTECTED):
            deny_hard("禁止递归强制删除原始资料目录（03-Data/raw 或 02-Literature/_sources，含旧名 06-Data/raw、03-Literature/_sources），该操作不可逆。")
        if FORCE_PUSH.search(cmd):
            block("命令会强制推送（git push --force/-f），可能覆盖远端历史且难以恢复；确认是研究者要求的再放行。")
        n = norm(cmd)
        if any(pr in n for pr in PROTECTED):
            if DESTRUCTIVE.search(cmd):
                # only block when a protected path is part of the same command
                block("命令里同时出现写/删文件的动作和原始数据路径。若原始路径只是脚本里要读取的，可放行；若会改动或删除原始文件，请拒绝。")
            for m in REDIRECT.finditer(cmd):
                if is_protected(m.group(1)):
                    block("命令会把输出写入原始数据目录。")
            for seg in re.split(r"&&|\|\||[;|\n]", cmd):
                if not COPYLIKE.search(seg):
                    continue
                dm = DEST_ARG.search(seg)
                if dm:
                    dest = next(g for g in dm.groups() if g is not None)
                    if is_protected(dest):
                        block("命令会把文件复制进原始数据目录。")
                    continue
                toks = [next(g for g in m.groups() if g is not None) for m in SHELL_TOK.finditer(seg)]
                pos = [t for t in toks[1:] if not t.startswith("-")]
                if len(pos) >= 2 and is_protected(pos[-1]):
                    block("命令会把文件复制进原始数据目录。")
        if DELETE_ONLY.search(cmd) and mentions_dir(n, NO_DELETE_DIRS):
            block("命令可能删除核心研究目录下的文件，请确认要删除。")
    done()


if __name__ == "__main__":
    main()
