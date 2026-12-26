#!/usr/bin/env python3
"""SessionStart & PreCompact hook: persist checkpoint before compaction and inject concise state after.

- PreCompact: when an active project exists, writes a compact progress snapshot to
  `01-Research-Projects/<project>/CHECKPOINT.md` and appends a `compact_checkpoint` event to
  `Meta/run-ledger.jsonl` so long-running sessions survive context compaction cleanly.
- SessionStart: injects concise project stage, top exit gaps (on compact), checkpoint pointer,
  the project's CURRENT.md (what is live) with its staleness problems, unfilled purpose warning, and L0 Meta/memory lines.
Also runs as an Antigravity (agy) SessionStart hook: input has camelCase `hookEventName`, `cwd`, `workspacePaths`;
the same text goes out as an injected system message, and the output is always JSON (`{}` when there is nothing to add).
Pure Python standard library, zero LLM calls, zero child processes. Fails open (exit 0) on any error.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

PURPOSE_PLACEHOLDER = "（一两句话：这个库为什么存在、服务哪条研究主线）"
MEMORY_CAP = 3000  # chars injected from Meta/memory files marked inject: true


def memory_block(vault):
    """L0 memory: effective lines of Meta/memory/*.md whose frontmatter says inject: true (MEMORY.md first)."""
    folder = os.path.join(vault, "Meta", "memory")
    if not os.path.isdir(folder):
        return ""
    names = sorted(n for n in os.listdir(folder) if n.endswith(".md"))
    names.sort(key=lambda n: n != "MEMORY.md")
    parts = []
    for name in names:
        with open(os.path.join(folder, name), encoding="utf-8-sig", errors="replace") as fh:
            rows = fh.read().splitlines()
        meta = {}
        if rows and rows[0].strip() == "---":
            end = next((i for i in range(1, len(rows)) if rows[i].strip() == "---"), 0)
            for r in rows[1:end]:
                k, _, v = r.partition(":")
                meta[k.strip()] = v.strip().lower()
            rows = rows[end + 1:]
        if meta.get("inject") != "true":
            continue
        eff = [r.rstrip() for r in rows
               if r.strip() and not r.lstrip().startswith(("#", ">", "|", "---")) and "待填" not in r]
        if eff:
            parts.append((name, ["[ERC 研究者记忆 Meta/memory/%s]" % name] + eff))
    out, used, omitted = [], 0, {}
    for name, rows in parts:  # whole lines only, so no rule is cut mid-sentence
        for i, r in enumerate(rows):
            if used + len(r) + 1 > MEMORY_CAP:
                omitted[name] = omitted.get(name, 0) + (len(rows) - 1 if i == 0 else 1)
                if i == 0:
                    break
                continue
            out.append(r)
            used += len(r) + 1
    if omitted:
        out.append("…（已截断：未注入 %d 行，见 %s）" % (sum(omitted.values()),
                                                 "、".join("Meta/memory/" + n for n in omitted)))
    return "\n".join(out)


CURRENT_CAP = 2500  # chars injected from the project's CURRENT.md


def current_block(vault, orc, active):
    """CURRENT.md of the active project (or of the only project that has one); otherwise just name the files."""
    rows = orc.current_states(vault)
    everyone = rows
    if active:
        rows = [r for r in rows if r[0] == active] or rows
    rows = [r for r in rows if r[1]["text"]]
    if not rows:
        return ""
    rel = lambda c: os.path.relpath(str(c["path"]), vault).replace("\\", "/")
    if len(rows) > 1:
        return "[ERC 现行清单] 动手前先读所做项目的一份：" + "、".join("`%s`" % rel(c) for _n, c in rows[:8])
    name, c = rows[0]
    out, used = [], 0
    for ln in c["text"].splitlines():
        if used + len(ln) + 1 > CURRENT_CAP:
            out.append("…（已截断，全文见 %s）" % rel(c))
            break
        out.append(ln)
        used += len(ln) + 1
    head = "[ERC 现行清单 %s] 与旧记忆、旧日志、旧稿不一致时以此为准；研究者当次指令优先。" % rel(c)
    if c["problems"]:
        head += "\n  清单可能过时，先核对再用：" + "；".join(c["problems"])
    others = ["`%s`" % rel(o) for n, o in everyone if n != name and o["text"]]
    if others:
        out.append("做其他项目时改读它自己的清单，不套用上面这份：" + "、".join(others[:8]))
    return head + "\n" + "\n".join(out)


def context(raw, agy):
    """Text to inject at session start ("" when there is nothing to say); writes the checkpoint on PreCompact."""
    try:
        data = json.loads(raw) if raw.strip() else {}
        import orchestrator as orc
        starts = [data.get("cwd")] + (data.get("workspacePaths") or [])
        vault = next((v for v in map(orc.find_vault, starts) if v), None)
        if not vault:
            return ""
        ap = orc.active_project(vault)
        if data.get("hook_event_name") == "PreCompact":
            if ap:
                p_path, st = ap
                orc.write_checkpoint(vault, p_path, st, reason=data.get("trigger") or "pre_compact")
            return ""
        lines = []
        if ap:
            p_path, st = ap
            cfg = orc.load_cfg()
            sid = st.get("stage", "")
            idx = orc.stage_index(cfg, sid)
            if idx >= 0:
                stage = cfg["stages"][idx]
                problems = orc.verify_stage(vault, cfg, st, sid)
                src = data.get("source") or "startup"
                tag = "ERC 压缩后状态恢复" if src == "compact" else "ERC 活跃研究状态"
                cp_file = os.path.join(os.path.dirname(p_path), "CHECKPOINT.md")
                cp_hint = ("；快照：`%s`" % os.path.relpath(cp_file, vault).replace("\\", "/")) if os.path.isfile(cp_file) else ""
                prof = orc.profile_name(cfg, st)
                lines.append(
                    "[%s] 项目：%s（轨道：%s）；当前阶段：%s %s（负责：%s）；退出条件缺口：%d 项%s；"
                    "恢复上下文可先运行 `python .claude/scripts/orchestrator.py next` 并读取 `Meta/decisions.md`。"
                    % (tag, st.get("project", ""), prof, sid, stage["name"], stage["owner"], len(problems), cp_hint)
                )
                if src == "compact" and problems:
                    lines.append("  未满足退出条件（前 %d 项）：%s" % (
                        min(3, len(problems)), "；".join(str(p) for p in problems[:3])
                    ))
                if src == "compact" and sid in ("S8", "S10", "S11", "S12"):
                    lines.append("  [写作防膨胀] 长稿局部改写用 `paper_tools.py envelope --section <节>`，换节前写 `paper_tools.py handoff --write`。")
        purpose = os.path.join(vault, "Meta", "purpose.md")
        if os.path.isfile(purpose):
            with open(purpose, encoding="utf-8-sig", errors="replace") as fh:
                if PURPOSE_PLACEHOLDER in fh.read():
                    lines.append("[ERC] Meta/purpose.md 仍为初始模板，尚未填写研究方向（方向由研究者填写；研究者可说“新库4问建档”逐题填写方向/项目/文风/重复任务）。")
        ledger = os.path.join(vault, "Meta", "spec-ledger.json")
        if not ap and os.path.isfile(ledger) and orc.rjson(ledger).get("entries") and orc.hint_once(vault, "intake"):
            lines.append("[ERC 可选] 账本已有回归规格，但没有进行中的项目。需要的话可由我反向采访建档（问题、估计量、识别、主规格）；不需要就忽略，本库只提示这一次。")
        src = data.get("source") or "startup"
        if src in ("compact", "clear") and data.get("session_id"):
            try:
                import rule_memory
                rule_memory.forget(vault, data["session_id"])  # rules shown before are no longer in the context
            except Exception:
                pass
        git_marker = os.path.join(vault, ".git")
        if os.path.isfile(git_marker):
            lines.append("[ERC Worktree 隔离环境] 当前位于独立 git worktree 分支；完成后运行 `/verify` 与 `orchestrator.py pr-brief`，再用 `gh pr create --draft` 提交评审（merge 先经研究者批准）。")
        if src == "clear":
            rdir = os.path.join(vault, ".claude", "rules")
            hdir = os.path.join(vault, ".claude", "hooks")
            n_rules = len([f for f in os.listdir(rdir) if f.endswith(".md")]) if os.path.isdir(rdir) else 0
            n_hooks = len([f for f in os.listdir(hdir) if f.endswith(".py")]) if os.path.isdir(hdir) else 0
            lines.append("[ERC 热激活] 已清空旧记忆并载入最新配置（%d 条路径规则、%d 个 Hook、最新脚本与指令），无需重启终端。" % (n_rules, n_hooks))
        elif src == "compact":
            lines.append("[ERC 智能提示] 已从压缩恢复：优先核对 CHECKPOINT.md 与当前阶段缺口。")
        if src != "resume":
            lp = orc.latest_session_pending(vault)
            if lp:
                d_str, pend = lp
                lines.append("[ERC 上次会话待办 %s] %s（详见 Meta/log.md）" % (d_str, pend[:160]))
        if agy:
            lines = [ln.replace(".claude/", ".agents/") for ln in lines]
        # resume 时旧对话里已有上次注入的记忆块，不再重复；startup/clear/compact 照常注入
        if src != "resume":
            try:
                cur = current_block(vault, orc, os.path.basename(os.path.dirname(ap[0])) if ap else None)
            except Exception:
                cur = ""  # a broken CURRENT.md must not cost the rest of the context
            if cur:
                lines.append(cur.replace(".claude/", ".agents/") if agy else cur)
        mem = memory_block(vault) if src != "resume" else ""
        if mem:
            lines.append(mem)
        return "\n".join(lines)
    except Exception:
        return ""


def main():
    raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
    agy = '"hookEventName"' in raw or os.path.basename(os.path.dirname(HERE)) == ".agents"
    msg = context(raw, agy)
    if agy:
        out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]} if msg else {}
    elif msg:
        out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg}}
    else:
        return
    sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
    sys.exit(0)
