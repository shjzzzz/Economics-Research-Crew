#!/usr/bin/env python3
"""PreToolUse hook: researcher-only actions (Claude Code). Nothing is refused outright: the calls below
ask the researcher in the permission prompt ("ask"), who approves or declines.

Matcher: Agent|Task|Bash|PowerShell|Write|Edit|MultiEdit

0. `zotero-cli` commands that change the library or its index, and `zotero-mcp authorize-local`, ask.

1. `paper_tools.py cite confirm ...`, `results confirm|waive ...` and `cite zotero-note --yes` ask: they record
   that the researcher checked the source or the number personally, or write to the Zotero cloud library.
2. Direct Write/Edit of citation-map.json or results-ledger.json asks: normally use paper_tools.py.
3. Agent / Task dispatches are never held back; with an active project they are recorded in the run ledger.

Fails open: any unexpected error allows the call.
"""
import json
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

_CLI_OPTS = r'''(?:--\S+(?:=\S+|\s+(?:"[^"]*"|'[^']*'|\S+))\s+)*'''
PROTECTED_FILE = re.compile(r"(?:^|/)(?:citation-map\.json|results-ledger\.json)$", re.I)
ZNOTE_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"cite\s+zotero-note\b.*--yes\b")
CONFIRM_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"cite\s+confirm\b")
RESULT_HUMAN_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"results\s+(?:confirm|waive)\b")

# zotero-cli (54yyyu/zotero-mcp): subcommands that write to the library or (re)build its index; reads pass
ZCLI_WRITE = re.compile(
    r"zotero-cli(?:\.exe)?[\"']?\s+(?:(?:--json|--verbose|-v)\s+)*"
    r"(?:(?:add|edit|attach|delete|batch)\b|(?:annotations|ann)\s+(?:create|update|delete|batch)\b"
    r"|(?:notes|n)\s+(?:create|update|delete)\b|(?:collections|coll)\s+(?:create|update|manage)\b"
    r"|duplicates\s+merge\b|db\s+(?:update|batch-import)\b)"
    r"|zotero-mcp(?:\.exe)?[\"']?\s+authorize-local\b", re.I)


def zotero_writes(cmd):
    """True when any part of the command line writes; --help and --dry-run parts only preview."""
    return any(ZCLI_WRITE.search(part) and not re.search(r"\s--(?:help|dry-run)\b", part)
               for part in re.split(r"&&|\|\||[;|\n]", cmd))


def ask(msg):
    # the researcher decides in the permission prompt (shown in auto mode too)
    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask",
        "permissionDecisionReason": "orchestrator_guard：" + msg}}) + "\n")
    sys.stdout.flush()
    sys.exit(0)


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace"))
        tool = data.get("tool_name", "")
        ti = data.get("tool_input", {}) or {}
    except Exception:
        return

    try:
        # Fast path: almost every call touches none of the patterns; import orchestrator.py only on a match.
        if tool in ("Write", "Edit", "MultiEdit"):
            fp = (ti.get("file_path") or "").replace("\\", "/")
            if not PROTECTED_FILE.search(fp):
                return
            import orchestrator as orc
            if not orc.find_vault(data.get("cwd")):
                return
            ask("%s 由脚本维护，通常应改用 paper_tools.py 的命令；确需直接编辑再放行。" % os.path.basename(fp))

        if tool in ("Bash", "PowerShell"):
            cmd = ti.get("command", "") or ""
            reason = None
            if zotero_writes(cmd):
                reason = "这会改动 Zotero 文献库或其索引（可能同步到其他设备，删除批注不可恢复），或授予写权限。请确认改动范围。"
            elif ZNOTE_CMD.search(cmd):
                reason = "这会向 Zotero 云端库写入一条新笔记（不可由本工具撤销）。请确认研究者同意回写，且已预览过内容。"
            elif CONFIRM_CMD.search(cmd):
                reason = "这是研究者对引文来源的人工核验：只有研究者亲自核对原文后才应确认。请确认 --note 如实反映了核对方式。"
            elif RESULT_HUMAN_CMD.search(cmd):
                reason = "这是研究者对统计结果的表态（确认手填数值或因保密数据免于重跑）：只有研究者亲自核对后才应执行。"
            if not reason:
                return
            import orchestrator as orc
            if not orc.find_vault(data.get("cwd")):
                return
            ask(reason)

        if tool not in ("Agent", "Task"):
            return
        import orchestrator as orc
        vault = orc.find_vault(data.get("cwd"))
        if not vault:
            return
        ap = orc.active_project(vault)
        proj = ap[1] if ap else None
        orc.ledger_append(vault, "dispatch_request", req_id=uuid.uuid4().hex[:12], agent=ti.get("subagent_type") or "",
                          project=proj["project"] if proj else None, stage=proj["stage"] if proj else None)
    except SystemExit:
        raise
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
    sys.exit(0)
