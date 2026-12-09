#!/usr/bin/env python3
"""SessionStart hook: inject concise project stage & purpose state into Claude Code.

Fires on session startup, resume, clear and post-compaction (SessionStart). Pure Python
standard library, zero LLM calls, zero child processes; silent when no active project
exists and Meta/purpose.md is already filled. Fails open (exit 0) on any error.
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


def main():
    try:
        raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
        data = json.loads(raw) if raw.strip() else {}
        import orchestrator as orc
        vault = orc.find_vault(data.get("cwd"))
        if not vault:
            return
        lines = []
        ap = orc.active_project(vault)
        if ap:
            _, st = ap
            cfg = orc.load_cfg()
            sid = st.get("stage", "")
            idx = orc.stage_index(cfg, sid)
            if idx >= 0:
                stage = cfg["stages"][idx]
                problems = orc.verify_stage(vault, cfg, st, sid)
                src = data.get("source") or "startup"
                tag = "ERC 压缩后状态恢复" if src == "compact" else "ERC 活跃研究状态"
                lines.append(
                    "[%s] 项目：%s；当前阶段：%s %s（负责：%s）；退出条件缺口：%d 项；"
                    "恢复上下文请先运行 `python .claude/scripts/orchestrator.py next` 并读取 `Meta/decisions.md`。"
                    % (tag, st.get("project", ""), sid, stage["name"], stage["owner"], len(problems))
                )
        purpose = os.path.join(vault, "Meta", "purpose.md")
        if os.path.isfile(purpose):
            with open(purpose, encoding="utf-8-sig", errors="replace") as fh:
                if PURPOSE_PLACEHOLDER in fh.read():
                    lines.append("[ERC] Meta/purpose.md 仍为初始模板，尚未填写研究方向（须由研究者亲自填写，不得代编）。")
        # resume 时旧对话里已有上次注入的记忆块，不再重复；startup/clear/compact 照常注入
        mem = memory_block(vault) if (data.get("source") or "startup") != "resume" else ""
        if mem:
            lines.append(mem)
        if not lines:
            return
        out = {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": "\n".join(lines),
            }
        }
        sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False) + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()
    except Exception:
        return


if __name__ == "__main__":
    main()
    sys.exit(0)
