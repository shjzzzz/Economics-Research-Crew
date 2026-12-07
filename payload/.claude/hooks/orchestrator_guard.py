#!/usr/bin/env python3
"""PreToolUse hook: enforce the research orchestration rules (Claude Code).

Matcher: Agent|Task|Bash|PowerShell|Write|Edit|MultiEdit

1. Agent / Task dispatch of a pipeline Agent while a project is active:
   - blocked when the agent belongs to a LATER stage than the project's current stage
     (no skipping ahead, e.g. no independent review before execution has passed its gate);
   - blocked after the stage's retry budget for that agent is used up;
   - blocked when the stage's parallel limit is reached (default 1, hard cap 3).
   Other agents (Explore, plugins, ...) and dispatches outside an active project are allowed
   (and recorded in the run ledger).
2. `orchestrator.py gate ...` through Bash/PowerShell is blocked (exit 2): only the researcher runs a gate.
3. `paper_tools.py cite confirm ...` and the other researcher-only commands are blocked the same way.
4. Direct Write/Edit of STATE.json, run-ledger.jsonl, citation-map.json, results-ledger.json or
   reviews.json is blocked: use orchestrator.py / paper_tools.py.
5. Write/Edit of an analysis plan that adds, changes or removes a value in its 「研究者事前预测」 section
   is blocked: the researcher writes the prediction in their own editor, never the AI.

Fails open: any unexpected error allows the call. `orchestrator.py enforce off` turns blocking off
for a project (the ledger still records).
"""
import json
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

_CLI_OPTS = r'''(?:--\S+(?:=\S+|\s+(?:"[^"]*"|'[^']*'|\S+))\s+)*'''
GATE_CMD = re.compile(r"orchestrator\.py[\"']?\s+" + _CLI_OPTS + r"gate\b")
PLAN_FILE = re.compile(r"(?:analysis-plan|分析计划)[^/]*\.md$", re.I)
PROTECTED_FILE = re.compile(r"(?:^|/)(?:STATE\.json|run-ledger\.jsonl|citation-map\.json|results-ledger\.json|spec-ledger\.json|reviews\.json)$", re.I)
ZNOTE_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"cite\s+zotero-note\b.*--yes\b")
CONFIRM_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"cite\s+confirm\b")
RESULT_HUMAN_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"results\s+(?:confirm|waive)\b")
RERUN_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"results\s+verify\b(?=.*--rerun\b)(?=.*--yes\b)")


def block(msg):
    # Write UTF-8 bytes: on Windows the default stderr codec (GBK) turns the Chinese reason into mojibake
    sys.stderr.buffer.write(("BLOCKED by orchestrator_guard: " + msg + "\n").encode("utf-8"))
    sys.stderr.flush()
    sys.exit(2)


def planned_text(fp, tool, ti):
    """(current text, text after this Write/Edit/MultiEdit) of a file, applied in memory."""
    try:
        with open(fp, encoding="utf-8-sig") as fh:
            old = fh.read()
    except OSError:
        old = ""
    if tool == "Write":
        return old, ti.get("content", "") or ""
    new = old
    for e in (ti.get("edits") or []) if tool == "MultiEdit" else [ti]:
        a, b = e.get("old_string", "") or "", e.get("new_string", "") or ""
        new = new.replace(a, b) if e.get("replace_all") else new.replace(a, b, 1)
    return old, new


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace"))
        tool = data.get("tool_name", "")
        ti = data.get("tool_input", {}) or {}
    except Exception:
        return

    try:
        # Fast path: 99%+ of Write/Edit/Bash/PowerShell calls never touch protected files or gate commands;
        # avoid importing orchestrator.py or reading pipeline-stages.json unless a pattern actually matches.
        if tool in ("Write", "Edit", "MultiEdit"):
            fp = (ti.get("file_path") or "").replace("\\", "/")
            if PLAN_FILE.search(fp):
                import paper_tools
                path = fp if os.path.isabs(fp) else os.path.join(data.get("cwd") or os.getcwd(), fp)
                old, new = planned_text(path, tool, ti)
                was, now = paper_tools.prior_values(old) or {}, paper_tools.prior_values(new) or {}
                if any(was.get(k, "") != now.get(k, "") for k in paper_tools.PRIOR_FIELDS):
                    block("分析计划第 0 节「研究者事前预测」只能由研究者本人在自己的编辑器里填写或修改，AI 不得写入。")
                return
            if not PROTECTED_FILE.search(fp):
                return
            import orchestrator as orc
            if not orc.find_vault(data.get("cwd")):
                return
            block("%s 由脚本维护，不要直接编辑；用 orchestrator.py / paper_tools.py 的命令。" % os.path.basename(fp))

        if tool in ("Bash", "PowerShell"):
            cmd = ti.get("command", "") or ""
            reason = None
            if GATE_CMD.search(cmd):
                reason = "这是研究关卡决定：只有研究者表态后才应通过。请确认研究者已作出该决定（--decision / --note 与其一致）。"
            elif ZNOTE_CMD.search(cmd):
                reason = "这会向 Zotero 云端库写入一条新笔记（不可由本工具撤销）。请确认研究者同意回写，且已预览过内容。"
            elif CONFIRM_CMD.search(cmd):
                reason = "这是研究者对引文来源的人工核验：只有研究者亲自核对原文后才应确认。请确认 --note 如实反映了核对方式。"
            elif RESULT_HUMAN_CMD.search(cmd):
                reason = "这是研究者对统计结果的表态（确认手填数值或因保密数据免于重跑）：只有研究者亲自核对后才应执行。"
            elif RERUN_CMD.search(cmd):
                reason = "这会在本机重新运行分析脚本（Stata/R/Python）以核对结果：请确认研究者同意运行这些脚本。"
            if not reason:
                return
            import orchestrator as orc
            if not orc.find_vault(data.get("cwd")):
                return
            block(reason + "（此类命令只能由研究者本人执行：在输入框用 ! 前缀或在终端运行；AI 不得代跑。）")

        if tool not in ("Agent", "Task"):
            return
        import orchestrator as orc
        vault = orc.find_vault(data.get("cwd"))
        if not vault:
            return
        cfg = orc.load_cfg()
        agent = ti.get("subagent_type") or ""
        ap = orc.active_project(vault)
        req_id = uuid.uuid4().hex[:12]
        proj = ap[1] if ap else None
        sid = proj["stage"] if proj else None
        if not proj or not proj.get("enforce", True):
            orc.ledger_append(vault, "dispatch_request", req_id=req_id, agent=agent,
                              project=proj["project"] if proj else None, stage=sid, enforced=False)
            return
        ai = orc.agent_stage_index(cfg, agent)
        if ai < 0:  # not a pipeline agent
            orc.ledger_append(vault, "dispatch_request", req_id=req_id, agent=agent, project=proj["project"], stage=sid)
            return
        ci = orc.stage_index(cfg, sid)
        stage = cfg["stages"][ci]
        if ai > ci:
            block("%s 属于阶段 %s，而项目当前在 %s %s；前序关卡未通过，不能跳阶段。先用 orchestrator.py next 查看。"
                  % (agent, cfg["stages"][ai]["id"], sid, stage["name"]))
        budget = orc.retry_budget(cfg)
        n = proj["stages"][sid]["attempts"].get(agent, 0)
        if n >= budget:
            block("%s 在阶段 %s 已失败 %d 次，达到重试上限。停下并向研究者报告；研究者决定 revise 后才可继续。" % (agent, sid, n))
        max_disp = cfg.get("max_stage_dispatches", 8)
        disp_n = orc.stage_dispatch_count(vault, proj["project"], sid)
        if disp_n >= max_disp:
            block("阶段 %s 累计派发已达 %d/%d 次熔断上限。停下并按降级格式向研究者汇报阶段进展与阻塞原因；研究者决定 revise/return 后计数才清零。"
                  % (sid, disp_n, max_disp))
        limit = min(stage.get("max_parallel", 1), cfg.get("max_parallel_cap", 3))
        running = orc.running_dispatches(vault, cfg)
        if len(running) >= limit:
            block("阶段 %s 同时最多 %d 个 Agent，当前已有 %d 个在运行/待启动。等其完成；若是残留记录，运行 orchestrator.py recover。"
                  % (sid, limit, len(running)))
        orc.ledger_append(vault, "dispatch_request", req_id=req_id, agent=agent, project=proj["project"], stage=sid)
    except SystemExit:
        raise
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
    sys.exit(0)
