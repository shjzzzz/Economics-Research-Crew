#!/usr/bin/env python3
"""UserPromptSubmit hook: deterministic routing hint.

Matches the user's prompt against .claude/routing-triggers.json and, when an
intent matches, prints a one-paragraph hint that Claude Code adds to the
context ("this request maps to /skill; invoke it first"). It never blocks.

- Prompts that already start with "/" (explicit command) get no hint.
- No match -> no output (conceptual questions are answered directly).
- Routes marked "grill_first" (research question, outline, draft) also suggest a short pre-writing check:
  the grill-me skill when installed, else the checklist in paper-outline section 0.
- Fails open (exit 0, no output) on any error.

Also runs as an Antigravity (agy) PreInvocation hook: input has
`hookEventName: PreInvocation` and `lastUserInput`; the hint is injected as a
system message only on the first model call of a turn (`invocationNum == 0`),
and the output is always JSON (`{}` when there is nothing to add).
"""
import json
import os
import re
import sys


def load_routes():
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(os.path.dirname(here), "routing-triggers.json")
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh).get("routes", [])


def match(prompt, routes):
    hits = []
    for r in routes:
        for pat in r.get("patterns", []):
            m = re.search(pat, prompt, re.IGNORECASE)
            if m:
                hits.append((r["skill"], m.group(0), bool(r.get("grill_first"))))
                break
    return hits


def hint(prompt):
    if not prompt or prompt.startswith("/"):
        return ""
    hits = match(prompt, load_routes())
    if not hits:
        return ""
    primary, trigger, grill = hits[0]
    others = [h[0] for h in hits[1:]]
    msg = ("[routing] 本请求可能适合项目 Skill `/%s`（触发词：%s）。合适就先调用它；小改动或短问题直接做。" % (primary, trigger))
    if others:
        msg += "该 Skill 执行中可能还涉及：%s（按需在流程内调用，不要同时启动）。" % "、".join("/" + o for o in others)
    if grill:
        msg += ("动笔前简短复述目标，只问会改变结果的问题（可用 `grill-me` 或 `.claude/skills/paper-outline/SKILL.md` 第 0 节「写作前拷问」）；研究者要求直接做就直接做。")
        if primary == "research-question":
            msg += "S1 探索型模式下只追问，不替研究者给出研究问题或假说的答案。"
    msg += "若请求其实只是概念性短问题，可直接回答。"
    return msg


def main():
    raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")  # hosts send UTF-8; Windows python would decode as GBK
    agy = '"PreInvocation"' in raw
    try:
        data = json.loads(raw)
        if data.get("hookEventName") == "PreInvocation":  # Antigravity
            msg = hint((data.get("lastUserInput") or "").strip()) if data.get("invocationNum", 0) == 0 else ""
            out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]} if msg else {}
            sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
            return 0
        msg = hint((data.get("prompt") or "").strip())
    except Exception:
        if agy:
            sys.stdout.write("{}\n")  # agy expects JSON even when we have nothing to add
        return 0
    if msg:
        sys.stdout.write(msg + "\n")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
