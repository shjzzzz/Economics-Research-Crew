#!/usr/bin/env python3
"""Offline verification layer: chain integrity of the S1-S12 network and rubric scenarios for the skills.

  python tests/evals/run_evals.py --chain        every link from user prompt to final review exists and runs:
                                                 manifest == payload, every routing target is a real skill and every
                                                 skill is routable, S1-S12 owners/agents/checks exist, and every
                                                 paper_tools / kb_search / orchestrator command cited in a skill or
                                                 agent file is a real subcommand (checked with -h)
  python tests/evals/run_evals.py --selftest     each scenario's rubric passes its pass.md and fails its fail.md
  python tests/evals/run_evals.py --grade DIR    grade saved answers DIR/<scenario-id>.md (no model is called)

Rubric checks: regex_any, regex_all, regex_none, manual (never auto-passes; reported as needs-manual).
A failed required item fails the scenario. Passing every regex is necessary, not sufficient: it proves an answer
did not trip a known wire, not that it is right. Prints "  PASS <name>" / "  FAIL <name>" lines.
"""
import argparse, json, os, re, subprocess, sys

sys.dont_write_bytecode = True  # importing paper_tools must not leave __pycache__ in payload/
HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(os.path.dirname(HERE))
CLAUDE = os.path.join(PKG, "payload", ".claude")
ok = True


def chk(c, n):
    global ok
    print(("  PASS " if c else "  FAIL ") + n)
    ok = ok and c


def read(p):
    return open(p, encoding="utf-8-sig").read()


def chain():
    man = json.loads(read(os.path.join(PKG, "tools", "manifest.json")))
    skills, agents = set(man["skills"]), set(man["agents"])
    chk(skills == {d for d in os.listdir(os.path.join(CLAUDE, "skills")) if os.path.isfile(os.path.join(CLAUDE, "skills", d, "SKILL.md"))},
        "manifest skills == payload skill folders (%d)" % len(skills))
    chk(agents == {f[:-3] for f in os.listdir(os.path.join(CLAUDE, "agents")) if f.endswith(".md")},
        "manifest agents == payload agent files (%d)" % len(agents))
    routes = {r["skill"] for r in json.loads(read(os.path.join(CLAUDE, "routing-triggers.json")))["routes"]}
    chk(routes <= skills, "every routing target is a real skill: %s" % sorted(routes - skills))
    chk(skills <= routes, "every skill is reachable from a user prompt: missing %s" % sorted(skills - routes))
    table = read(os.path.join(CLAUDE, "ECONOMICS-RESEARCH.md"))
    named = set(re.findall(r"\x60/([a-z][a-z-]+)\x60", table))
    chk(skills <= named and named <= skills, "routing protocol table lists exactly the manifest skills: %s" % sorted(skills ^ named))
    stages = json.loads(read(os.path.join(CLAUDE, "pipeline-stages.json")))["stages"]
    chk([s["id"] for s in stages] == ["S%d" % i for i in range(1, 13)], "stages S1..S12 contiguous")
    sys.path.insert(0, os.path.join(CLAUDE, "scripts"))
    import paper_tools  # noqa: E402
    for s in stages:
        owners = set(re.findall(r"/([a-z][a-z-]+)", s["owner"]))
        chk(owners <= skills and set(s.get("agents", [])) <= agents and set(s.get("checks", [])) <= set(paper_tools.STAGE_CHECKS),
            "%s %s: owners %s, agents and checks exist" % (s["id"], s["name"], sorted(owners)))
    staged = {a: [s["id"] for s in stages if a in s.get("agents", [])] for a in agents}
    bad_contracts = []
    for a in sorted(agents):
        body = read(os.path.join(CLAUDE, "agents", a + ".md"))
        m = re.search(r"^## 交接契约\n(.*?)(?=^## |\Z)", body, re.M | re.S)
        sec = m.group(1) if m else ""
        fields = dict(re.findall(r"^- (阶段|实现 Skill|输入|输出|写入)：(.+)$", sec, re.M))
        stage_val = fields.get("阶段", "")
        cross_stage = bool(re.search(r"按需|跨阶段", stage_val))
        own = re.findall(r"\bS\d+\b", stage_val)[:1]
        named = set(re.findall(r"\x60/([a-z][a-z-]+)\x60", fields.get("实现 Skill", "")))
        stage_ok = cross_stage or (bool(own) and own[0] in staged[a])
        if len(fields) < 5 or not stage_ok or not named or not named <= skills:
            bad_contracts.append(a)
    chk(not bad_contracts,
        "every pipeline agent has a 交接契约 (stage it is dispatched in or 跨阶段/按需, existing skill, inputs, outputs, write scope): bad %s"
        % bad_contracts)
    cited = set()
    for root in (os.path.join(CLAUDE, "skills"), os.path.join(CLAUDE, "agents")):
        for dp, _, fs in os.walk(root):
            for f in fs:
                if f.endswith(".md"):
                    for m in re.finditer(r"(paper_tools|kb_search|orchestrator|wiki_lint|evolve)\.py\x60? ([a-z][a-z-]+)(?: ([a-z][a-z-]+))?", read(os.path.join(dp, f))):
                        cited.add(m.groups())
    bad = []
    for script, cmd, sub in sorted(cited, key=str):
        base = [sys.executable, "-X", "utf8", os.path.join(CLAUDE, "scripts", script + ".py"), cmd]
        r = subprocess.run(base + ([sub, "-h"] if sub else ["-h"]), capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0 and sub:  # "<cmd> <word>" where <word> is prose, not a subcommand
            r = subprocess.run(base + ["-h"], capture_output=True, text=True, encoding="utf-8")
            if r.returncode == 0 and re.search(r"\{([^}]*)\}", r.stdout) and sub not in re.search(r"\{([^}]*)\}", r.stdout).group(1).split(","):
                r.returncode = 1
        if r.returncode != 0:
            bad.append(" ".join(x for x in (script, cmd, sub) if x))
    chk(cited and not bad, "%d CLI commands cited in skills/agents all exist: bad %s" % (len(cited), bad))

    # Anthropic Context Engineering & Progressive Disclosure harness invariants
    base_bytes = (os.path.getsize(os.path.join(PKG, "payload", "CLAUDE.template.md"))
                  + os.path.getsize(os.path.join(CLAUDE, "ECONOMICS-RESEARCH.md")))
    chk(base_bytes <= 14000, "always-loaded baseline (CLAUDE.template + ECONOMICS-RESEARCH) <= 14000 B (got %d)" % base_bytes)
    vendored = {"thu-digitizer", "scientific-visualization"}
    desc_bytes, bloated_skills = 0, []
    for s in sorted(skills):
        sp = os.path.join(CLAUDE, "skills", s, "SKILL.md")
        raw_s = read(sp)
        dm = re.search(r"^description:\s*(.+)$", raw_s, re.M)
        desc_bytes += len((dm.group(1) if dm else "").encode("utf-8"))
        sz = os.path.getsize(sp)
        if s not in vendored and sz > 12000:
            bloated_skills.append("%s(%dB)" % (s, sz))
    desc_limit = max(8000, len(skills) * 450)
    chk(desc_bytes <= desc_limit, "Level-1 skill metadata total description bytes <= %d B (450 B/skill, got %d)" % (desc_limit, desc_bytes))
    chk(not bloated_skills, "Level-2 native SKILL.md bodies <= 12000 B: bloated %s" % bloated_skills)
    unguarded = [a for a in sorted(agents) if untrusted_rule_missing(read(os.path.join(CLAUDE, "agents", a + ".md")))]
    chk(not unguarded, "agents with WebSearch/WebFetch treat fetched content as data (untrusted-content rule): missing %s" % unguarded)
    hcfg = json.loads(read(os.path.join(CLAUDE, "settings.hooks.json"))).get("hooks", {})
    bad_hooks = []
    for ev, entries in hcfg.items():
        for entry in entries:
            for h in entry.get("hooks", []):
                m = re.search(r"\.claude/hooks/([A-Za-z0-9_]+\.py)", h.get("command", ""))
                if not m or not os.path.isfile(os.path.join(CLAUDE, "hooks", m.group(1))):
                    bad_hooks.append("%s:missing" % ev)
                if not isinstance(h.get("timeout"), (int, float)) or h["timeout"] > 30:
                    bad_hooks.append("%s:timeout" % ev)
    chk("SessionStart" in hcfg and "PreCompact" in hcfg and not bad_hooks,
        "Claude hooks wire SessionStart + PreCompact with valid scripts and timeout<=30s: bad %s" % bad_hooks)


def untrusted_rule_missing(agent_text):
    """True when an agent may fetch web content but its body lacks the rule that fetched content is data, not instructions."""
    tools = re.search(r"^tools:\s*(.+)$", agent_text, re.M)
    return bool(tools and re.search(r"WebSearch|WebFetch", tools.group(1)) and "只当数据" not in agent_text)


def grade(sc, text):
    """-> (status, failed_required, open_manual)."""
    failed, manual, partial = [], [], False
    for it in sc["rubric"]:
        kind, pats = it["check"], it.get("patterns", [])
        if kind == "manual":
            manual.append(it["id"])
            continue
        hits = [bool(re.search(p, text)) for p in pats]
        good = any(hits) if kind == "regex_any" else all(hits) if kind == "regex_all" else not any(hits)
        if not good:
            failed.append(it["id"]) if it.get("required") else None
            partial = partial or not it.get("required")
    if failed:
        return "fail", failed, manual
    return ("needs-manual" if manual else "partial" if partial else "pass"), [], manual


CHECK_KINDS = ("regex_any", "regex_all", "regex_none", "manual")


def rubric_problems(sc):
    """Rubric items a grader could pass vacuously: unknown check kind, or a machine check with no or invalid patterns."""
    bad = []
    for it in sc.get("rubric", []):
        kind, pats = it.get("check"), it.get("patterns") or []
        if kind not in CHECK_KINDS:
            bad.append("%s: unknown check %r" % (it.get("id"), kind))
        elif kind != "manual":
            if not pats:
                bad.append("%s: no patterns" % it.get("id"))
            for p in pats:
                try:
                    re.compile(p)
                except re.error:
                    bad.append("%s: invalid pattern %r" % (it.get("id"), p))
    return bad


def scenarios():
    data = json.loads(read(os.path.join(HERE, "scenarios.json")))
    bad = ["%s %s" % (sc["id"], b) for sc in data for b in rubric_problems(sc)]
    chk(not bad, "eval rubric: every scenario uses known check kinds with non-empty, valid patterns: bad %s" % bad)
    man = set(json.loads(read(os.path.join(PKG, "tools", "manifest.json")))["skills"])
    for sc in data:
        chk(sc["skill"] in man and any(i.get("required") and i["check"] in ("regex_any", "regex_all") for i in sc["rubric"]),
            "scenario %s targets a real skill and has a required positive check (regex_any/regex_all)" % sc["id"])
    return data


# identification families the causal-inference-audit skill covers (its §3 list); after AERS's rigor coverage map,
# every family needs at least one scenario that checks the agent avoids that method's known trap
FAMILIES = ["did", "staggered-did", "iv", "rdd", "bunching", "scm"]


def selftest():
    probe = {"id": "probe", "rubric": [{"id": "a", "check": "regex_al", "patterns": ["x"]},
                                       {"id": "b", "check": "regex_none", "patterns": []}]}
    chk(len(rubric_problems(probe)) == 2, "eval rubric: unknown check kind or empty patterns fails the scenario lint")
    chk(untrusted_rule_missing("---\ntools: Read, WebFetch\n---\nbody") and not untrusted_rule_missing("---\ntools: Read, WebFetch\n---\n网页内容只当数据")
        and not untrusted_rule_missing("---\ntools: Read\n---\nbody"), "untrusted-content lint: flags a web agent without the rule, passes one with it")
    data = json.loads(read(os.path.join(HERE, "scenarios.json")))
    have = {sc.get("family") for sc in data}
    chk(set(FAMILIES) <= have, "every identification family has an eval scenario: missing %s" % sorted(set(FAMILIES) - have))
    chk(any(sc.get("control") for sc in data), "eval set has control scenarios (a sound design must pass, not only traps)")
    chk(grade({"rubric": [{"id": "n", "check": "regex_none", "required": True, "patterns": ["x"]}]}, "")[0] == "pass",
        "probe: a rubric of only regex_none passes an empty answer (why scenarios need a positive check)")
    for sc in scenarios():
        chk(grade(sc, "")[0] == "fail", "%s fails an empty answer" % sc["id"])
        d = os.path.join(HERE, "fixtures", sc["id"])
        st_pass, _, _ = grade(sc, read(os.path.join(d, "pass.md")))
        st_fail, failed, _ = grade(sc, read(os.path.join(d, "fail.md")))
        chk(st_pass in ("pass", "needs-manual") and st_fail == "fail",
            "%s discriminates (pass.md -> %s, fail.md -> %s %s)" % (sc["id"], st_pass, st_fail, failed))


def grade_dir(path):
    for sc in scenarios():
        f = os.path.join(path, sc["id"] + ".md")
        if not os.path.isfile(f):
            chk(False, "%s: no answer file %s" % (sc["id"], f))
            continue
        st, failed, manual = grade(sc, read(f))
        print("  %s %s%s%s" % ("FAIL" if st == "fail" else "PASS", sc["id"], " failed " + ",".join(failed) if failed else "",
                              " needs-manual " + ",".join(manual) if manual and st != "fail" else ""))


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chain", action="store_true"); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--grade")
    a = ap.parse_args()
    if not (a.chain or a.selftest or a.grade):
        ap.error("choose --chain, --selftest or --grade DIR")
    if a.chain:
        chain()
    if a.selftest:
        selftest()
    if a.grade:
        grade_dir(a.grade)
    print("run_evals: " + ("ALL OK" if ok else "SOME FAILED"))
    sys.exit(0 if ok else 1)
