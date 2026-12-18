#!/usr/bin/env python3
"""PreToolUse hook: research orchestration rules (Claude Code). Nothing is refused outright: the calls below
ask the researcher in the permission prompt ("ask"), who approves or declines.

Matcher: Agent|Task|Bash|PowerShell|Write|Edit|MultiEdit

1. Agent / Task dispatch of a pipeline Agent while a project is active:
   - reminded (never blocked) when the agent belongs to a LATER stage than the project's current stage
     (the researcher may skip stages);
   - asks after the stage's retry budget for that agent is used up;
   - asks when the stage's parallel limit is reached (default 1, hard cap 3).
   Other agents (Explore, plugins, ...) and dispatches outside an active project are allowed
   (and recorded in the run ledger).
2. `orchestrator.py gate ...` through Bash/PowerShell asks: a gate is the researcher's decision.
3. `paper_tools.py cite confirm ...` and the other researcher-only commands ask the same way.
4. Direct Write/Edit of STATE.json, run-ledger.jsonl, citation-map.json, results-ledger.json or
   reviews.json asks: normally use orchestrator.py / paper_tools.py.

Fails open: any unexpected error allows the call. `orchestrator.py enforce off` turns the dispatch checks off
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
PROTECTED_FILE = re.compile(r"(?:^|/)(?:STATE\.json|run-ledger\.jsonl|citation-map\.json|results-ledger\.json|spec-ledger\.json|data-diagnostics\.json|reviews\.json)$", re.I)
USER_OWNED_GUARD = re.compile(r"(?:^|/)Meta/(?:purpose\.md|aliases\.csv)$", re.I)
ZNOTE_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"cite\s+zotero-note\b.*--yes\b")
CONFIRM_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"cite\s+confirm\b")
RESULT_HUMAN_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"results\s+(?:confirm|waive)\b")
DONE_WHEN = re.compile(r"done_when|完成条件|完成标准|验收标准", re.I)
RERUN_CMD = re.compile(r"paper_tools\.py[\"']?\s+" + _CLI_OPTS + r"results\s+verify\b(?=.*--rerun\b)(?=.*--yes\b)")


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
        # Fast path: 99%+ of Write/Edit/Bash/PowerShell calls never touch protected files or gate commands;
        # avoid importing orchestrator.py or reading pipeline-stages.json unless a pattern actually matches.
        if tool in ("Write", "Edit", "MultiEdit"):
            fp = (ti.get("file_path") or "").replace("\\", "/")
            is_ledger = bool(PROTECTED_FILE.search(fp))
            is_user_owned = bool(USER_OWNED_GUARD.search(fp))
            if not (is_ledger or is_user_owned):
                return
            import orchestrator as orc
            if not orc.find_vault(data.get("cwd")):
                return
            if is_user_owned:
                ask("%s 属研究者自维护资产（研究方向/批准的同义词表），请确认已获研究者批准再写入。" % os.path.basename(fp))
            ask("%s 由脚本维护，通常应改用 orchestrator.py / paper_tools.py 的命令；确需直接编辑再放行。" % os.path.basename(fp))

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
            ask(reason)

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
        remind = None
        advisory_only = os.environ.get("ERC_HOOK_MODE", "").strip().lower() == "advisory"

        def add_remind(text):
            nonlocal remind
            if remind:
                text = remind["systemMessage"] + "\n" + text
            remind = {"systemMessage": text, "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}

        agent_sid = cfg["stages"][ai]["id"]
        a_pos = orc.stage_pos(cfg, proj, agent_sid)
        c_pos = orc.stage_pos(cfg, proj, sid)
        if a_pos < 0:  # agent's stage is skipped by current profile
            add_remind("提醒（轨道自适应）：当前项目轨道为 %s，阶段 %s 已跳过；如确需调用 %s（例如理论论文补充数值模拟）可直接继续。" % (orc.profile_name(cfg, proj), agent_sid, agent))
        elif c_pos >= 0 and a_pos > c_pos:  # the researcher may skip stages: remind, do not block
            add_remind("提醒（可跳过）：%s 属于阶段 %s，项目当前在 %s %s，前序关卡尚未通过。" % (agent, agent_sid, sid, stage["name"]))
        if not DONE_WHEN.search(ti.get("prompt") or ""):  # Templates/handoff.md: a brief without done_when is not sent
            add_remind("提醒：派给 %s 的简报没有写完成条件 (done_when / 完成标准)，子代理无从判断何时算完成；见 Templates/handoff.md。" % agent)
        budget = orc.retry_budget(cfg)
        n = proj["stages"][sid]["attempts"].get(agent, 0)
        if n >= budget:
            msg = "%s 在阶段 %s 已失败 %d 次，达到重试上限。放行则再派一次；gate revise 会清零。" % (agent, sid, n)
            if advisory_only:
                add_remind("智能提醒（advisory）：" + msg)
            else:
                ask(msg)
        elif n == 1:
            add_remind("智能预警：%s 在阶段 %s 已失败 1 次，重派前请确认已调整输入或范围，避免连续同错触发熔断。" % (agent, sid))
        streak, fp = orc.same_error_streak(proj, sid, agent)
        if streak >= 2:
            msg = "%s 在阶段 %s 已连续 %d 次因相同错误失败（%s），触发同错熔断。请先修正输入/环境再放行；gate revise 会清零。" % (agent, sid, streak, fp[:40])
            if advisory_only:
                add_remind("智能提醒（advisory）：" + msg)
            else:
                ask(msg)
        max_disp = cfg.get("max_stage_dispatches", 8)
        disp_n = orc.stage_dispatch_count(vault, proj["project"], sid)
        if disp_n >= max_disp:
            msg = "阶段 %s 累计派发已达 %d/%d 次熔断上限。放行则再派一次；gate revise/return 会清零。" % (sid, disp_n, max_disp)
            if advisory_only:
                add_remind("智能提醒（advisory）：" + msg)
            else:
                ask(msg)
        elif disp_n == max_disp - 1:
            add_remind("智能预警：阶段 %s 派发已达 %d/%d 次，接近熔断上限，建议先收敛子任务或运行 orchestrator.py doctor。" % (sid, disp_n, max_disp))
        limit = min(stage.get("max_parallel", 1), cfg.get("max_parallel_cap", 3))
        running = orc.running_dispatches(vault, cfg)
        if len(running) >= limit:
            msg = "阶段 %s 同时最多 %d 个 Agent，当前已有 %d 个在运行/待启动。放行则并行再派一个；若是残留记录，运行 orchestrator.py recover。" % (sid, limit, len(running))
            if advisory_only:
                add_remind("智能提醒（advisory）：" + msg)
            else:
                ask(msg)
        if remind:  # printed last: stdout may hold only one JSON object
            sys.stdout.buffer.write((json.dumps(remind, ensure_ascii=False) + "\n").encode("utf-8"))
            sys.stdout.flush()
        orc.ledger_append(vault, "dispatch_request", req_id=req_id, agent=agent, project=proj["project"], stage=sid)
    except SystemExit:
        raise
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
    sys.exit(0)
