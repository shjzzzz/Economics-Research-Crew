#!/usr/bin/env python3
"""Orchestration layer for the Research Director (/research-pipeline).

Keeps a machine-readable project state (STATE.json), an append-only run ledger
(Meta/run-ledger.jsonl) and enforces stage order / retries / researcher gates.
Pure standard library; no model calls.

Commands (run from the vault root, or pass --vault):
  init <project_dir> [--title T]     create STATE.json at S1 (project_dir under 01-Research-Projects/)
  status [--json]                    where the project is
  next                               what to do now (stage, owner, missing artifacts, retries)
  artifact <path>... [--stage Sn]    register stage outputs (must exist, be non-empty, be inside the vault)
  verify [--stage Sn]                check the stage's exit criteria (exit 1 when not met)
  gate --decision pass|revise|return|stop --note TEXT [--unchecked TEXT] [--to Sn] [--force] [--fatal-resolved]
                                     record the researcher's decision at a gate (only the researcher decides)
  fail --agent A --reason R [--category C]
                                     record a failed dispatch; reports retry budget & same-error streak
  recover                            mark stale "running" dispatches abandoned
  enforce on|off                     toggle hook enforcement for this project
  log [-n N]                         tail the run ledger
  trace [--json]                     summarize per-stage dispatches, fails, duration and forced gates
  links [--json] [--strict]          cross-stage id chain: hypotheses H# (PROJECT.md) -> mechanisms M# (S3) -> test rows
                                     in analysis-plan.md (H#/M#, spec ids) -> spec ledger -> outline claims C# (H#, res:id)
                                     -> results ledger -> draft {{res:id}}; advisory, exit 1 on gaps only with --strict
"""
import argparse
import atexit
import datetime
import glob
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STAGES_FILE = os.path.join(os.path.dirname(HERE), "pipeline-stages.json")  # .claude/ or .agents/ next to scripts/
PROJECTS_DIR = "01-Research-Projects"
LEDGER = os.path.join("Meta", "run-ledger.jsonl")


# ---------------------------------------------------------------- basics
def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def load_cfg():
    with open(STAGES_FILE, encoding="utf-8-sig") as fh:
        return json.load(fh)


def find_vault(start=None):
    d = os.path.abspath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(d, "Meta")) and os.path.isdir(os.path.join(d, PROJECTS_DIR)):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def rjson(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _lock(path, timeout):
    """Exclusive OS lock on the sidecar .<name>.lock (released by the OS if the process dies); TimeoutError when still taken."""
    d, b = os.path.split(os.path.abspath(path))
    fh = open(os.path.join(d, ".%s.lock" % b), "a+b")
    end = time.monotonic() + timeout
    while True:
        try:
            _os_lock(fh, True)
            return fh
        except OSError:
            if time.monotonic() >= end:
                fh.close()
                raise TimeoutError(path)
            time.sleep(0.05)


def _os_lock(fh, on):
    if os.name == "nt":
        import msvcrt
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB if on else fcntl.LOCK_UN)


def _unlock(fh):
    _os_lock(fh, False)
    fh.close()


_HELD = {}


def hold_lock(path, timeout=60):
    """Take the write lock before reading a JSON file that will be saved, and keep it until this process exits, so that
    parallel sessions cannot overwrite each other's entries. Calling it again in the same process does nothing."""
    key = os.path.normcase(os.path.abspath(path))
    if key in _HELD:
        return
    os.makedirs(os.path.dirname(key), exist_ok=True)
    try:
        _HELD[key] = _lock(path, timeout)
    except TimeoutError:
        sys.exit("另一个会话正在写 %s，等待 %d 秒后仍未释放；本次没有写入，请稍后重试。" % (path, timeout))
    atexit.register(release_lock, path)


def release_lock(path):
    """Give the write lock back before the process exits (a long job that saves entry by entry)."""
    fh = _HELD.pop(os.path.normcase(os.path.abspath(path)), None)
    if fh:
        _unlock(fh)


def wjson(path, obj):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    for i in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: another process is reading the file right now
            if i == 39:
                os.remove(tmp)
                raise
            time.sleep(0.05)


def ledger_append(vault, event, **fields):
    rec = {"ts": now(), "event": event}
    rec.update({k: v for k, v in fields.items() if v is not None})
    try:
        lk = _lock(os.path.join(vault, LEDGER), 5)
        try:
            with open(os.path.join(vault, LEDGER), "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        finally:
            _unlock(lk)
    except OSError:
        pass  # observability must never break the research flow


def ledger_read(vault):
    path = os.path.join(vault, LEDGER)
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            for line in fh:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    return out


def state_paths(vault):
    return sorted(glob.glob(os.path.join(vault, PROJECTS_DIR, "*", "STATE.json")))


def newest_project(vault, active_only):
    """(path, state) of the most recently updated readable STATE.json, or None."""
    best = None
    for p in state_paths(vault):
        try:
            st = rjson(p)
        except (OSError, ValueError):
            continue
        if active_only and not st.get("active"):
            continue
        if best is None or st.get("updated", "") > best[1].get("updated", ""):
            best = (p, st)
    return best


def active_project(vault):
    """Most recently updated STATE.json whose status is active, or None."""
    return newest_project(vault, active_only=True)


def stage_index(cfg, sid):
    for i, s in enumerate(cfg["stages"]):
        if s["id"] == sid:
            return i
    return -1


def profile_name(cfg, st):
    return (st.get("profile") if isinstance(st, dict) else None) or cfg.get("default_profile", "empirical-causal")


def profile_cfg(cfg, name):
    profs = cfg.get("profiles") or {}
    if name in profs:
        return profs[name]
    default_ids = [s["id"] for s in cfg["stages"]]
    return {"label": name, "order": default_ids, "skip_stages": [], "skip_checks": {}}


def profile_order(cfg, st):
    valid = {s["id"] for s in cfg["stages"]}
    p = profile_cfg(cfg, profile_name(cfg, st))
    order = [sid for sid in p.get("order", []) if sid in valid]
    return order or [s["id"] for s in cfg["stages"]]


def stage_pos(cfg, st, sid):
    order = profile_order(cfg, st)
    return order.index(sid) if sid in order else -1


def next_stage_id(cfg, st, sid):
    order = profile_order(cfg, st)
    if sid in order:
        pos = order.index(sid)
        return order[pos + 1] if pos + 1 < len(order) else None
    idx = stage_index(cfg, sid)
    return cfg["stages"][idx + 1]["id"] if 0 <= idx + 1 < len(cfg["stages"]) else None


def skipped_checks_for(cfg, st, sid):
    p = profile_cfg(cfg, profile_name(cfg, st))
    return set((p.get("skip_checks") or {}).get(sid, []))


def retry_budget(cfg):
    """Dispatches allowed per agent and stage: the first attempt plus max_retries."""
    return 1 + cfg.get("max_retries", 2)


def agent_stage_index(cfg, agent):
    for i, s in enumerate(cfg["stages"]):
        if agent in s.get("agents", []):
            return i
    return -1


def stage_dispatch_count(vault, project, sid):
    """Count dispatch_request events for project+stage since the last revise/return/init reset."""
    n = 0
    for r in ledger_read(vault):
        if r.get("project") != project:
            continue
        ev = r.get("event")
        if ev == "init":
            n = 0
        elif ev == "gate" and r.get("decision") == "return":
            n = 0
        elif ev == "gate" and r.get("decision") == "revise" and r.get("stage") == sid:
            n = 0
        elif ev == "dispatch_request" and r.get("stage") == sid:
            n += 1
    return n


def running_dispatches(vault, cfg):
    """Dispatches that were requested/started but have no stop yet and are not stale or abandoned."""
    stale = datetime.timedelta(minutes=cfg.get("stale_minutes", 30))
    t_now = datetime.datetime.now().astimezone()
    open_ = {}
    for r in ledger_read(vault):
        ev = r.get("event")
        if ev == "recover":
            open_.clear()
            continue
        if ev == "stop":
            open_.pop(r.get("agent_id") or r.get("req_id"), None)
            continue
        if ev not in ("dispatch_request", "start"):
            continue
        try:
            ts = datetime.datetime.fromisoformat(r["ts"])
        except (KeyError, ValueError):
            continue
        if ev == "dispatch_request":
            open_[r["req_id"]] = (ts, r.get("agent"), "req")
        else:
            # a start consumes the oldest pending request for the same agent
            for k, (t0, a, kind) in list(open_.items()):
                if kind == "req" and a == r.get("agent"):
                    del open_[k]
                    break
            open_[r.get("agent_id") or r.get("req_id")] = (ts, r.get("agent"), "run")
    # A request normally becomes a start within seconds; one that never starts (permission denied,
    # tool error) must not hold a slot for the whole stale window.
    pending = datetime.timedelta(minutes=2)
    return [(k, v) for k, v in open_.items() if t_now - v[0] < (pending if v[2] == "req" else stale)]


def inside(path, root):
    try:
        return os.path.commonpath([os.path.abspath(path), os.path.abspath(root)]) == os.path.abspath(root)
    except ValueError:  # different drives
        return False


def project_ctx(args, need=True, readonly=False):
    vault = find_vault(getattr(args, "vault", None))
    if not vault:
        sys.exit("找不到研究库根目录（需要同时有 Meta/ 和 %s/）；请在库根目录运行或加 --vault。" % PROJECTS_DIR)
    proj = getattr(args, "project", None)
    if proj:
        p = os.path.join(vault, PROJECTS_DIR, proj, "STATE.json") if not os.path.isabs(proj) else os.path.join(proj, "STATE.json")
        if not os.path.exists(p):
            sys.exit("没有找到 %s；先运行：orchestrator.py init %s/<项目名>" % (p, PROJECTS_DIR))
        if not readonly:
            hold_lock(p)
        return vault, p, rjson(p)
    ap = active_project(vault)
    if not ap and readonly:  # stopped/completed projects can still be inspected
        ap = newest_project(vault, active_only=False)
    if not ap:
        if need:
            sys.exit("没有进行中的项目。先运行：orchestrator.py init 01-Research-Projects/<项目名>")
        return vault, None, None
    if not readonly:
        hold_lock(ap[0])
        return vault, ap[0], rjson(ap[0])
    return vault, ap[0], ap[1]


def save(vault, path, st):
    st["updated"] = now()
    wjson(path, st)


def print_problems(header, problems):
    print(header)
    for p in problems:
        print("  - " + p)


# ---------------------------------------------------------------- verify
def verify_stage(vault, cfg, st, sid):
    s = cfg["stages"][stage_index(cfg, sid)]
    rec = st["stages"][sid]
    problems, texts = [], []
    arts = rec.get("artifacts", [])
    for a in arts:
        p = os.path.join(vault, a)
        if not os.path.isfile(p):
            problems.append("产物不存在：%s" % a)
        elif os.path.getsize(p) == 0:
            problems.append("产物为空：%s" % a)
        else:
            try:
                with open(p, encoding="utf-8-sig", errors="replace") as fh:
                    texts.append(fh.read(2_000_000))
            except OSError:
                pass
    if len(arts) < s.get("min_artifacts", 0):
        problems.append("已登记产物 %d 个，至少需要 %d 个" % (len(arts), s.get("min_artifacts", 0)))
    for pat in s.get("require_name", []):
        if not any(re.search(pat, a, re.I) for a in arts):
            problems.append("没有路径匹配 /%s/ 的产物" % pat)
    blob = "\n".join(texts)
    for pat in s.get("require_text", []):
        if not re.search(pat, blob, re.I):
            problems.append("产物中找不到必需内容：%s" % pat)
    skip_chks = skipped_checks_for(cfg, st, sid)
    checks = [c for c in s.get("checks", []) if c not in skip_chks]
    if checks:
        files = [os.path.join(vault, a) for a in arts if os.path.isfile(os.path.join(vault, a))]
        try:
            import paper_tools  # same folder; imported lazily (it imports this module)
        except ImportError:
            problems.append("缺少 paper_tools.py，无法执行检查项：%s" % ", ".join(checks))
        else:
            for chk in checks:
                problems += paper_tools.stage_check(vault, chk, files, project=st["project"])
    return problems


def stage_advisories(vault, cfg, st, sid):
    """Findings of the stage's advisory_checks: printed by verify, never block the gate."""
    s = cfg["stages"][stage_index(cfg, sid)]
    names = s.get("advisory_checks", [])
    if not names:
        return []
    arts = st["stages"][sid].get("artifacts", [])
    files = [os.path.join(vault, a) for a in arts if os.path.isfile(os.path.join(vault, a))]
    try:
        import paper_tools
    except ImportError:
        return []
    out = []
    for chk in names:
        out += ["[%s] %s" % (chk, p) for p in paper_tools.stage_check(vault, chk, files, project=st["project"])]
    return out


# ---------------------------------------------------------------- commands
def cmd_init(a):
    cfg = load_cfg()
    vault = find_vault(a.vault)
    if not vault:
        sys.exit("找不到研究库根目录（需要同时有 Meta/ 和 %s/）。" % PROJECTS_DIR)
    pdir = os.path.abspath(a.project_dir if os.path.isabs(a.project_dir) else os.path.join(vault, a.project_dir))
    projects = os.path.join(vault, PROJECTS_DIR)
    if not inside(pdir, projects) or os.path.dirname(pdir) != os.path.abspath(projects):
        sys.exit("项目目录必须是 %s/<项目名>。" % PROJECTS_DIR)
    sp = os.path.join(pdir, "STATE.json")
    if os.path.exists(sp):
        sys.exit("已存在 %s；用 status 查看，不重复初始化。" % sp)
    profs = cfg.get("profiles") or {}
    prof = a.profile or cfg.get("default_profile", "empirical-causal")
    if profs and prof not in profs:
        sys.exit("未知研究轨道 %s；可选：%s" % (prof, ", ".join(sorted(profs))))
    pcfg = profile_cfg(cfg, prof)
    order = [sid for sid in pcfg.get("order", []) if stage_index(cfg, sid) >= 0] or [s["id"] for s in cfg["stages"]]
    skip_set = set(pcfg.get("skip_stages", []))
    start_sid = a.start_stage or order[0]
    if start_sid not in order:
        sys.exit("起始阶段 %s 不在轨道 %s 的激活序列中（可选：%s）。" % (start_sid, prof, ", ".join(order)))
    start_pos = order.index(start_sid)
    os.makedirs(pdir, exist_ok=True)
    name = os.path.basename(pdir)
    stages_map = {}
    for s in cfg["stages"]:
        sid = s["id"]
        if sid in skip_set or (sid in order and order.index(sid) < start_pos):
            status = "skipped"
        else:
            status = "pending"
        stages_map[sid] = {"status": status, "artifacts": [], "attempts": {}}
    stages_map[start_sid]["status"] = "in_progress"
    st = {"project": name, "title": a.title or name, "profile": prof,
          "active": True, "enforce": True, "status": "active",
          "gate_state": "auto", "blockers": [],
          "created": now(), "stage": start_sid,
          "stages": stages_map,
          "history": []}
    save(vault, sp, st)
    ledger_append(vault, "init", project=name, profile=prof, stage=start_sid)
    print("已创建 %s（轨道 %s，阶段 %s）。" % (os.path.relpath(sp, vault), prof, start_sid))


def cmd_profile(a):
    cfg = load_cfg()
    profs = cfg.get("profiles") or {}
    if a.list or not a.name:
        for k, v in profs.items():
            mark = "（默认）" if k == cfg.get("default_profile") else ""
            print("  %-18s %s%s" % (k, v.get("label", ""), mark))
            print("    顺序：%s" % " → ".join(v.get("order", [])))
            if v.get("skip_stages"):
                print("    跳过：%s" % ", ".join(v["skip_stages"]))
        return
    if a.name not in profs:
        sys.exit("未知研究轨道 %s；可选：%s" % (a.name, ", ".join(sorted(profs))))
    vault, path, st = project_ctx(a)
    old_prof = profile_name(cfg, st)
    st["profile"] = a.name
    pcfg = profile_cfg(cfg, a.name)
    order = profile_order(cfg, st)
    skip_set = set(pcfg.get("skip_stages", []))
    for sid, rec in st["stages"].items():
        if sid in skip_set and rec["status"] == "pending":
            rec["status"] = "skipped"
        elif sid not in skip_set and rec["status"] == "skipped":
            rec["status"] = "pending"
    cur = st["stage"]
    if cur in skip_set:
        st["stages"][cur]["status"] = "skipped"
        nxt = next((sid for sid in order if st["stages"][sid]["status"] in ("in_progress", "pending")), order[0])
        st["stage"] = nxt
        st["stages"][nxt]["status"] = "in_progress"
    save(vault, path, st)
    ledger_append(vault, "profile_change", project=st["project"], old_profile=old_prof, profile=a.name, stage=st["stage"])
    print("已切换研究轨道：%s → %s（%s），当前阶段：%s。" % (old_prof, a.name, pcfg.get("label", ""), st["stage"]))


def cmd_status(a):
    cfg = load_cfg()
    vault, path, st = project_ctx(a, readonly=True)
    if a.json:
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return
    prof = profile_name(cfg, st)
    print("项目：%s  轨道：%s  状态：%s  当前阶段：%s  闸门：%s  强制：%s" % (
        st["project"], prof, st["status"], st["stage"], st.get("gate_state", "auto"), "开" if st.get("enforce", True) else "关"))
    if st.get("blockers"):
        print("阻塞项：%s" % "；".join(str(b) for b in st["blockers"]))
    by_id = {s["id"]: s for s in cfg["stages"]}
    order = profile_order(cfg, st)
    ordered_ids = order + [s["id"] for s in cfg["stages"] if s["id"] not in order]
    for sid in ordered_ids:
        s = by_id[sid]
        r = st["stages"][sid]
        mark = {"passed": "✔", "in_progress": "▶", "pending": "·", "skipped": "⊘"}.get(r["status"], "?")
        print(" %s %s %-6s %-12s 产物 %d" % (mark, sid, s["name"], r["status"], len(r["artifacts"])))
    run = running_dispatches(vault, cfg)
    if run:
        print("运行中/待启动的派出：%d（%s）" % (len(run), ", ".join(str(v[1]) for _, v in run)))


def cmd_next(a):
    cfg = load_cfg()
    vault, path, st = project_ctx(a, readonly=True)
    if st["status"] != "active":
        print("项目已 %s，没有下一步。" % st["status"])
        return
    sid = st["stage"]
    s = cfg["stages"][stage_index(cfg, sid)]
    rec = st["stages"][sid]
    prof = profile_name(cfg, st)
    plabel = profile_cfg(cfg, prof).get("label", prof)
    nxt = next_stage_id(cfg, st, sid)
    print("当前阶段 %s %s（轨道：%s / %s）；负责：%s%s" % (
        sid, s["name"], prof, plabel, s["owner"], ("；下一阶段：%s" % nxt) if nxt else "（终检）"))
    max_disp = cfg.get("max_stage_dispatches", 8)
    cur_disp = stage_dispatch_count(vault, st["project"], sid)
    agents = list(s.get("agents", [])) + [ag for ag in sorted(rec["attempts"]) if ag not in s.get("agents", [])]
    if cur_disp or agents:
        suffix = "（已触发熔断：停下并按降级格式汇报阶段进展与阻塞原因，等研究者决定 revise/return/stop）" if cur_disp >= max_disp else ""
        print("  阶段派发步数：%d / %d%s" % (cur_disp, max_disp, suffix))
    if agents:
        budget = retry_budget(cfg)
        fails = [e for e in ledger_read(vault) if e.get("event") == "fail"
                 and e.get("project") == st["project"] and e.get("stage") == sid]
        for ag in agents:
            n = rec["attempts"].get(ag, 0)
            print("  Agent %s：已失败 %d 次，%s" % (ag, n, "可重试" if n < budget else "已达重试上限，停下并向研究者报告"))
            last = [e for e in fails if e.get("agent") == ag]
            if n and last:
                print("    上次失败原因：%s（重试时必须把它附进任务简报）" % last[-1].get("reason", ""))
    problems = verify_stage(vault, cfg, st, sid)
    replans = [e for e in ledger_read(vault) if e.get("event") == "replan"
               and e.get("project") == st["project"] and e.get("stage") == sid]
    if replans:
        rp = replans[-1]
        print("  最近重规划（Replan）：放弃「%s」→ 改走「%s」（累计 %d 次）" % (
            (rp.get("failed") or "")[:40], (rp.get("pivot") or "")[:50], len(replans)))
    gaps, _ = link_report(vault, path, st)
    if gaps:
        print("  跨阶段衔接：%d 处缺口（orchestrator.py links 查看）" % len(gaps))
    if problems:
        print_problems("通过关卡前还缺：", problems)
    else:
        print("退出条件已满足。请向研究者汇报，并询问关卡问题：「%s」" % s["gate"])
        print("研究者表态后，再运行：orchestrator.py gate --decision pass|revise|return|stop --note \"…\"")
        if s.get("require_unchecked"):
            print("本阶段通过须再加 --unchecked \"本次检查没有覆盖的一件事\"（研究者亲写）。")


def cmd_artifact(a):
    cfg = load_cfg()
    vault, path, st = project_ctx(a)
    sid = a.stage or st["stage"]
    if sid not in st["stages"]:
        sys.exit("未知阶段 %s" % sid)
    if a.remove:
        removed = []
        for raw in a.paths:
            p = os.path.abspath(raw if os.path.isabs(raw) else os.path.join(vault, raw))
            rel = os.path.relpath(p, vault).replace("\\", "/") if inside(p, vault) else raw.replace("\\", "/")
            if rel in st["stages"][sid]["artifacts"]:
                st["stages"][sid]["artifacts"].remove(rel)
                removed.append(rel)
        save(vault, path, st)
        ledger_append(vault, "artifact_remove", project=st["project"], stage=sid, artifacts=removed)
        print("已从 %s 移除 %d 个产物。" % (sid, len(removed)))
        return
    added = []
    for raw in a.paths:
        p = os.path.abspath(raw if os.path.isabs(raw) else os.path.join(vault, raw))
        if not inside(p, vault):
            sys.exit("产物必须在研究库内：%s" % raw)
        if not os.path.isfile(p) or os.path.getsize(p) == 0:
            sys.exit("产物不存在或为空：%s" % raw)
        rel = os.path.relpath(p, vault).replace("\\", "/")
        if rel not in st["stages"][sid]["artifacts"]:
            st["stages"][sid]["artifacts"].append(rel)
            added.append(rel)
    save(vault, path, st)
    ledger_append(vault, "artifact", project=st["project"], stage=sid, artifacts=added)
    print("已登记 %d 个产物到 %s。" % (len(added), sid))


def cmd_verify(a):
    cfg = load_cfg()
    vault, path, st = project_ctx(a)
    sid = a.stage or st["stage"]
    if sid not in st["stages"]:
        sys.exit("未知阶段 %s" % sid)
    problems = verify_stage(vault, cfg, st, sid)
    advisories = stage_advisories(vault, cfg, st, sid)
    ledger_append(vault, "verify", project=st["project"], stage=sid, ok=not problems, problems=problems or None,
                  advisories=advisories or None)
    if advisories:
        print_problems("提示（不阻断关卡，S12 终检时会阻断）：", advisories)
    if problems:
        print_problems("阶段 %s 未满足退出条件：" % sid, problems)
        sys.exit(1)
    print("阶段 %s 的退出条件已满足。" % sid)


FAIL_CATEGORIES = ("context", "tool", "permission", "data", "spec", "other")


def error_fingerprint(reason):
    """Normalize a failure reason into a short fingerprint for same-error loop detection."""
    s = re.sub(r"[A-Za-z]:[/\\][^\s'\"]+|/[^\s'\"]+", "<path>", (reason or "").strip().lower())
    s = re.sub(r"\b\d+(?:\.\d+)?\b", "<n>", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:80]


def same_error_streak(proj, sid, agent):
    """Return (streak, fingerprint) for consecutive identical failures of (sid, agent)."""
    lf = (proj.get("stages", {}).get(sid, {}).get("last_fail") or {}).get(agent) or {}
    return int(lf.get("streak") or 0), str(lf.get("fp") or "")


def _append_gate_receipt(vault, st, sid, stage_name, entry, problems):
    """Append a concise 15-second-readable Markdown receipt to <project>/RECEIPTS.md on gate pass."""
    proj_dir = os.path.join(vault, PROJECTS_DIR, st["project"])
    if not os.path.isdir(proj_dir):
        return
    rpath = os.path.join(proj_dir, "RECEIPTS.md")
    arts = st["stages"][sid].get("artifacts") or []
    art_txt = "、".join("`%s`" % a for a in arts) if arts else "无"
    if entry.get("forced"):
        chk_txt = "FORCE 豁免（未满足：%s）" % ("；".join(str(p) for p in (problems or [])) or "无")
    else:
        chk_txt = "全部通过"
    lines = [
        "",
        "## [%s] %s %s — PASS%s" % (entry["ts"], sid, stage_name, "（FORCE）" if entry.get("forced") else ""),
        "- 决定理由：%s" % entry["note"],
        "- 已登记产物：%s" % art_txt,
        "- 机检结果：%s" % chk_txt,
    ]
    if entry.get("unchecked"):
        lines.append("- 未覆盖盲区：%s" % entry["unchecked"])
    block = "\n".join(lines) + "\n"
    try:
        if os.path.isfile(rpath):
            prefix = ""
        else:
            prefix = "---\ntype: gate-receipts\nproject: %s\n---\n\n# 阶段通关回执（%s）\n" % (st["project"], st["project"])
        with open(rpath, "ab") as fh:
            fh.write((prefix + block).encode("utf-8"))
    except OSError:
        pass


def cmd_gate(a):
    cfg = load_cfg()
    vault, path, st = project_ctx(a)
    if st["status"] != "active":
        sys.exit("项目已 %s。" % st["status"])
    if not (a.note or "").strip():
        sys.exit("必须用 --note 写明研究者的决定与理由。")
    sid = st["stage"]
    idx = stage_index(cfg, sid)
    rec = st["stages"][sid]
    unchecked = (a.unchecked or "").strip()
    if a.decision == "pass" and cfg["stages"][idx].get("require_unchecked") and not unchecked:
        sys.exit("阶段 %s 通过须加 --unchecked \"…\"，由研究者写下本次检查没有覆盖的一件事（--force 不能代替）。" % sid)
    entry = {"ts": now(), "stage": sid, "decision": a.decision, "note": a.note, "forced": bool(a.force)}
    if unchecked:
        entry["unchecked"] = unchecked
    unmet = None
    if a.decision == "pass":
        problems = verify_stage(vault, cfg, st, sid)
        if sid == "S7" and not a.fatal_resolved:
            problems.append("S7 通过必须加 --fatal-resolved，表示研究者确认致命问题已解决")
        if problems and not a.force:
            print_problems("阶段 %s 未满足退出条件，不能通过（研究者坚持时用 --force 并在 --note 写明原因）：" % sid, problems)
            sys.exit(1)
        if a.force:  # researcher override (SOFT-GATE): keep the audit trail of exactly what was waived ([] = nothing was unmet)
            unmet = [str(p) for p in problems]
            entry["unmet"] = unmet
        rec["status"] = "passed"
        _append_gate_receipt(vault, st, sid, cfg["stages"][idx]["name"], entry, problems)
        nxt = next_stage_id(cfg, st, sid)
        if nxt:
            nxt_idx = stage_index(cfg, nxt)
            st["stage"] = nxt
            st["stages"][nxt]["status"] = "in_progress"
            msg = "阶段 %s 已通过，进入 %s %s。" % (sid, nxt, cfg["stages"][nxt_idx]["name"])
        else:
            st["status"], st["active"] = "completed", False
            msg = "全部阶段通过，项目完成。"
    elif a.decision == "revise":
        rec["attempts"] = {}
        rec["last_fail"] = {}
        rec["status"] = "in_progress"
        msg = "阶段 %s 退回修改（重试计数已清零）。" % sid
    elif a.decision == "return":
        order = profile_order(cfg, st)
        cur_pos = stage_pos(cfg, st, sid)
        to_pos = stage_pos(cfg, st, a.to) if a.to else -1
        if not a.to or a.to not in st["stages"] or to_pos < 0 or (cur_pos >= 0 and to_pos > cur_pos):
            sys.exit("--to 必须是当前轨道中当前阶段或更早的阶段（如 %s）。" % order[0])
        for rsid in order[to_pos:]:
            st["stages"][rsid]["status"] = "pending"
            st["stages"][rsid]["attempts"] = {}
            st["stages"][rsid]["last_fail"] = {}
        st["stage"] = a.to
        st["stages"][a.to]["status"] = "in_progress"
        entry["to"] = a.to
        msg = "已从 %s 退回到 %s；其后阶段需重新通过关卡。" % (sid, a.to)
    else:  # stop
        st["status"], st["active"] = "stopped", False
        msg = "项目已停止。"
    st["history"].append(entry)
    save(vault, path, st)
    ledger_append(vault, "gate", project=st["project"], stage=sid, decision=a.decision, note=a.note,
                  to=entry.get("to"), forced=bool(a.force) or None, unmet=unmet, unchecked=unchecked or None)
    print(msg)


def cmd_fail(a):
    cfg = load_cfg()
    vault, path, st = project_ctx(a)
    sid = st["stage"]
    rec = st["stages"][sid]
    rec["attempts"][a.agent] = rec["attempts"].get(a.agent, 0) + 1
    n, budget = rec["attempts"][a.agent], retry_budget(cfg)
    fp = error_fingerprint(a.reason)
    lf = rec.setdefault("last_fail", {})
    prev = lf.get(a.agent) or {}
    streak = (int(prev.get("streak") or 0) + 1) if (fp and prev.get("fp") == fp) else 1
    lf[a.agent] = {"fp": fp, "streak": streak, "category": a.category}
    save(vault, path, st)
    ledger_append(vault, "fail", project=st["project"], stage=sid, agent=a.agent, reason=a.reason,
                  attempts=n, category=a.category, fingerprint=fp or None, streak=streak)
    if n >= budget:
        print("%s 已失败 %d 次，达到上限。停下，向研究者报告原因；研究者决定 revise 后计数才清零。" % (a.agent, n))
    elif streak >= 2:
        print("已记录失败（%s 第 %d 次）；同一错误已连续出现 %d 次（%s），触发同错熔断：请先修正输入或环境再重试。"
              % (a.agent, n, streak, fp[:40]))
    else:
        print("已记录失败（%s 第 %d 次）。还可重试 %d 次；请先说明原因再重试。" % (a.agent, n, budget - n))


def cmd_recover(a):
    vault = find_vault(a.vault)
    if not vault:
        sys.exit("找不到研究库根目录。")
    cfg = load_cfg()
    n = len(running_dispatches(vault, cfg))
    ledger_append(vault, "recover", abandoned=n)
    print("已把 %d 个残留的运行中派出标记为 abandoned。" % n)


def cmd_enforce(a):
    vault, path, st = project_ctx(a)
    st["enforce"] = a.mode == "on"
    save(vault, path, st)
    ledger_append(vault, "enforce", project=st["project"], enforce=st["enforce"])
    print("强制已%s。" % ("开启" if st["enforce"] else "关闭（hook 只记录，不拦截）"))


def cmd_log(a):
    vault = find_vault(a.vault)
    if not vault:
        sys.exit("找不到研究库根目录。")
    for r in ledger_read(vault)[-a.n:]:
        print(json.dumps(r, ensure_ascii=False))


def cmd_trace(a):
    cfg = load_cfg()
    vault, path, st = project_ctx(a, readonly=True)
    proj = st["project"]
    stages = {s["id"]: {"stage": s["id"], "name": s["name"], "dispatches": 0, "stops": 0,
                        "fails": 0, "replans": 0, "duration_ms": 0, "final_chars": 0,
                        "forced_gates": 0, "success_rate": None}
              for s in cfg["stages"]}
    for r in ledger_read(vault):
        if r.get("project") != proj:
            continue
        sid = r.get("stage")
        if sid not in stages:
            continue
        rec = stages[sid]
        ev = r.get("event")
        if ev == "dispatch_request":
            rec["dispatches"] += 1
        elif ev == "stop":
            rec["stops"] += 1
            rec["duration_ms"] += int(r.get("duration_ms") or 0)
            rec["final_chars"] += int(r.get("final_chars") or 0)
        elif ev == "fail":
            rec["fails"] += 1
        elif ev == "replan":
            rec["replans"] += 1
        elif ev == "gate" and r.get("forced") and r.get("unmet"):
            rec["forced_gates"] += 1
    rows = []
    for v in stages.values():
        if any(v[k] for k in ("dispatches", "stops", "fails", "replans", "forced_gates")):
            denom = v["stops"] + v["fails"]
            v["success_rate"] = round(v["stops"] / denom, 3) if denom else None
            rows.append(v)
    t_stops = sum(r["stops"] for r in rows)
    t_fails = sum(r["fails"] for r in rows)
    t_denom = t_stops + t_fails
    summary = {
        "project": proj,
        "stage": st["stage"],
        "status": st["status"],
        "total_dispatches": sum(r["dispatches"] for r in rows),
        "total_stops": t_stops,
        "total_fails": t_fails,
        "total_replans": sum(r["replans"] for r in rows),
        "success_rate": round(t_stops / t_denom, 3) if t_denom else None,
        "total_duration_ms": sum(r["duration_ms"] for r in rows),
        "total_final_chars": sum(r["final_chars"] for r in rows),
        "total_forced_gates": sum(r["forced_gates"] for r in rows),
        "stages": rows,
    }
    if a.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return
    print("项目：%s  状态：%s  当前阶段：%s" % (proj, st["status"], st["stage"]))
    if not rows:
        print("  （暂无派发或关卡记录）")
        return
    for r in rows:
        sr = ("%.0f%%" % (r["success_rate"] * 100)) if r["success_rate"] is not None else "—"
        print("  %s %-6s 派发 %d  完成 %d  失败 %d  成功率 %s  重规划 %d  耗时 %.1fs  产出 %d字  强放 %d"
              % (r["stage"], r["name"], r["dispatches"], r["stops"], r["fails"], sr, r["replans"],
                 r["duration_ms"] / 1000.0, r["final_chars"], r["forced_gates"]))
    sr_all = ("%.0f%%" % (summary["success_rate"] * 100)) if summary["success_rate"] is not None else "—"
    print("合计：派发 %d  完成 %d  失败 %d  成功率 %s  重规划 %d  耗时 %.1fs  产出 %d字  强放 %d"
          % (summary["total_dispatches"], summary["total_stops"], summary["total_fails"], sr_all,
             summary["total_replans"], summary["total_duration_ms"] / 1000.0,
             summary["total_final_chars"], summary["total_forced_gates"]))



# ---------------------------------------------------------------- links (cross-stage hand-offs)
LINK_DEF = r"^\s*(?:[-*+]\s*|\|\s*)?\**(%s\d+)\**\s*(?:[（(][^）)]*[）)])?\s*[|:：.、]\s*(.*)$"
SPEC_ID_RE = re.compile(r"\b([A-Za-z0-9_\-]+\.s\d+)\b")
RES_ID_RE = re.compile(r"res:([A-Za-z0-9_\-]+(?:\.[A-Za-z0-9_\-]+)*)")
DROP_RE = re.compile(r"放弃|删除|不再检验|舍弃|drop", re.I)


def _read(p):
    try:
        with open(p, encoding="utf-8-sig", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def _defs(texts, letter):
    """{id: line} for lines that define an id (`H1：…`, `- M2（H1）：…`, `| C3 | …`) with non-empty content."""
    pat = re.compile(LINK_DEF % letter)
    out = {}
    for text in texts:
        in_code = False
        for line in text.splitlines():
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            m = pat.match(line)
            if not in_code and m and m.group(2).replace("|", "").strip():
                out.setdefault(m.group(1), line)
    return out


def _ids(line, letter):
    return set(re.findall(r"\b(%s\d+)\b" % letter, line))


def link_report(vault, path, st):
    """(gaps, warnings) for the S1→S3→S4→S5→S8→S10 id chain; links are checked only once the later artifact exists."""
    pdir = os.path.dirname(path)
    arts = lambda *sids: [os.path.join(vault, r) for s in sids for r in st["stages"].get(s, {}).get("artifacts", [])
                          if r.lower().endswith(".md") and os.path.isfile(os.path.join(vault, r))]
    proj_md = os.path.join(pdir, "PROJECT.md")
    plan = [p for p in arts("S4") if re.search(r"analysis-plan|分析计划", os.path.basename(p))] or \
           [p for p in [os.path.join(pdir, "analysis-plan.md")] if os.path.isfile(p)]
    outline = [p for p in arts("S8") if re.search(r"outline|大纲", os.path.basename(p), re.I)] or \
              [p for p in [os.path.join(pdir, "paper", "outline.md")] if os.path.isfile(p)]
    drafts = arts("S10", "S11", "S12") or [p for p in (os.path.join(pdir, "paper", n) for n in ("draft.md", "final.md"))
                                           if os.path.isfile(p)]
    s3 = [_read(p) for p in arts("S3")]
    hyp_texts = [_read(proj_md)] + s3
    hyps = _defs(hyp_texts, "H")
    mechs = _defs(hyp_texts, "M")
    gaps, warns = [], []
    if not hyps:
        if plan or outline:
            gaps.append("PROJECT.md 没有编号假说（每条一行 `H1：…`），后续阶段无法对上")
        return gaps, warns
    mech_h = {}
    for mid, line in mechs.items():
        hs = _ids(line, "H")
        if not hs:
            gaps.append("机制 %s 没写服务于哪条假说（H#）" % mid)
        for h in hs:
            mech_h.setdefault(h, []).append(mid)
            if h not in hyps:
                gaps.append("机制 %s 指向未定义的假说 %s" % (mid, h))
    if s3 or mechs:
        for h in sorted(hyps, key=lambda x: int(x[1:])):
            if h not in mech_h:
                gaps.append("假说 %s 没有对应的 S3 机制（M#）" % h)
    spec_path = os.path.join(pdir, "spec-ledger.json")
    if not os.path.isfile(spec_path):
        spec_path = os.path.join(vault, "Meta", "spec-ledger.json")
    specs = (rjson(spec_path).get("entries", {}) if os.path.isfile(spec_path) else {})
    if plan:
        tested, spec_rows = set(), []
        for line in _read(plan[0]).splitlines():
            if not line.lstrip().startswith("|"):
                continue
            ids = _ids(line, "H") | _ids(line, "M")
            if ids:
                tested |= ids
                spec_rows.append((sorted(ids), SPEC_ID_RE.findall(line)))
        for x in sorted(set(hyps) | set(mechs), key=lambda x: (x[0], int(x[1:]))):
            if x not in tested:
                gaps.append("%s 在 analysis-plan.md 的检验矩阵里没有检验行" % x)
        for ids, sids in spec_rows:
            if not sids:
                warns.append("analysis-plan.md 中检验 %s 的行没写规格 id（如 <项目>.s1）" % "/".join(ids))
            elif specs:
                for sid in sids:
                    if sid not in specs:
                        gaps.append("检验 %s 的规格 %s 不在 Meta/spec-ledger.json（还没跑或没登记）" % ("/".join(ids), sid))
    claim_res = set()
    if outline:
        res_path = os.path.join(pdir, "results-ledger.json")
        if not os.path.isfile(res_path):
            res_path = os.path.join(vault, "Meta", "results-ledger.json")
        results = (rjson(res_path).get("entries", {}) if os.path.isfile(res_path) else {})
        claims = _defs([_read(outline[0])], "C")
        covered = set()
        for cid, line in claims.items():
            for h in _ids(line, "H"):
                covered.add(h)
                if h not in hyps:
                    gaps.append("主张 %s 指向未定义的假说 %s" % (cid, h))
            for rid in RES_ID_RE.findall(line):
                claim_res.add(rid)
                if rid not in results:
                    gaps.append("主张 %s 的证据 res:%s 不在 Meta/results-ledger.json" % (cid, rid))
        dec = _read(os.path.join(vault, "Meta", "decisions.md")) + _read(os.path.join(pdir, "decisions.md"))
        dropped = {h for line in dec.splitlines() if DROP_RE.search(line) for h in _ids(line, "H")}
        for h in sorted(hyps, key=lambda x: int(x[1:])):
            if h not in covered and h not in dropped:
                gaps.append("假说 %s 没有进入大纲主张清单，也没在 decisions.md 记为放弃" % h)
    if outline and drafts:
        for p in drafts:
            for rid in sorted(set(re.findall(r"\{\{res:([A-Za-z0-9_.\-]+?)(?::[a-z0-9]+)?\}\}", _read(p))) - claim_res):
                warns.append("%s 引用的 res:%s 不属于任何大纲主张" % (os.path.relpath(p, vault).replace("\\", "/"), rid))
    return gaps, warns


def cmd_links(a):
    vault, path, st = project_ctx(a, readonly=True)
    gaps, warns = link_report(vault, path, st)
    if a.json:
        print(json.dumps({"project": st["project"], "gaps": gaps, "warnings": warns}, ensure_ascii=False, indent=2))
    else:
        for g in gaps:
            print("缺口  " + g)
        for w in warns:
            print("提醒  " + w)
        print("衔接检查（%s）：缺口 %d 处，提醒 %d 处%s" % (st["project"], len(gaps), len(warns),
              ""))
    if a.strict and gaps:
        sys.exit(1)


def cmd_trail(a):
    import trails
    vault = find_vault(a.vault) or os.getcwd()
    tpath, line = trails.append_trail(vault, a.symbol, a.target, a.note, until=a.until, req=a.req, date_str=a.date)
    print("trailed -> %s: %s" % (tpath, line))


def cmd_smell(a):
    import trails
    vault = find_vault(a.vault) or os.getcwd()
    argv = ["smell", "--vault", vault]
    if a.target:
        argv += ["--target", a.target]
    if a.date:
        argv += ["--date", a.date]
    if a.json:
        argv.append("--json")
    trails.main(argv)


def cmd_intake(a):
    import trails
    vault = find_vault(a.vault) or os.getcwd()
    argv = ["intake", "--vault", vault]
    if a.dry_run:
        argv.append("--dry-run")
    if a.all:
        argv.append("--all")
    if a.json:
        argv.append("--json")
    trails.main(argv)


def cmd_cleanup(a):
    import trails
    vault = find_vault(a.vault) or os.getcwd()
    argv = ["cleanup", "--vault", vault]
    if a.json:
        argv.append("--json")
    trails.main(argv)
    if not a.json:
        import paper_tools
        errors = paper_tools.layout_problems(vault)[0]
        if errors:
            print("放置问题 %d 条（只读；完整清单：python .claude/scripts/paper_tools.py layout check；迁移前先确认结果账本中的路径）：" % len(errors))
            for line in errors[:15]:
                print("  " + line)


def _trail_alerts(vault):
    """Return concise active redline / cooldown alerts from Meta/trails.log (pure stdlib, fail-soft)."""
    try:
        import trails
        sm = trails.smell_vault(vault)
    except Exception:
        return []
    alerts = []
    for tgt, info in sorted((sm.get("targets") or {}).items()):
        state = info.get("state", "")
        if state in ("hard_inhibit", "hard_inhibit_review", "cooldown", "precondition_gate"):
            note = (info.get("last_note") or info.get("note") or "").strip()
            alerts.append("%s [%s]%s" % (tgt, state, ("：" + note[:60]) if note else ""))
    return alerts


def build_checkpoint(vault, path, st, cfg=None):
    """Build a compact, high-signal structured checkpoint dict for long-running session continuity."""
    cfg = cfg or load_cfg()
    sid = st.get("stage", "")
    idx = stage_index(cfg, sid)
    stage = cfg["stages"][idx] if idx >= 0 else {"id": sid, "name": "", "owner": "", "gate": ""}
    rec = (st.get("stages") or {}).get(sid, {"artifacts": [], "attempts": {}})
    problems = verify_stage(vault, cfg, st, sid) if idx >= 0 else []
    gaps, _ = link_report(vault, path, st)
    max_disp = cfg.get("max_stage_dispatches", 8)
    cur_disp = stage_dispatch_count(vault, st["project"], sid)
    fails = [e for e in ledger_read(vault) if e.get("event") == "fail"
             and e.get("project") == st["project"] and e.get("stage") == sid]
    recent_fails = ["%s: %s" % (e.get("agent", "?"), (e.get("reason") or "")[:80]) for e in fails[-3:]]
    replans = [e for e in ledger_read(vault) if e.get("event") == "replan"
               and e.get("project") == st["project"] and e.get("stage") == sid]
    recent_replans = ["放弃「%s」→ 改走「%s」" % ((e.get("failed") or "")[:40], (e.get("pivot") or "")[:50])
                      for e in replans[-3:]]
    alerts = _trail_alerts(vault)[:5]
    next_action = (
        "修复当前阶段退出缺口后运行 `orchestrator.py verify`"
        if problems else
        "退出条件已满足：向研究者汇报并询问关卡「%s」，表态后运行 `orchestrator.py gate`" % stage.get("gate", "")
    )
    return {
        "ts": now(),
        "project": st["project"],
        "profile": profile_name(cfg, st),
        "status": st.get("status", "active"),
        "stage": sid,
        "stage_name": stage.get("name", ""),
        "owner": stage.get("owner", ""),
        "gate_state": st.get("gate_state", "auto"),
        "blockers": list(st.get("blockers") or []),
        "dispatches": "%d/%d" % (cur_disp, max_disp),
        "artifacts": list(rec.get("artifacts") or []),
        "problems": list(problems),
        "link_gaps": len(gaps),
        "recent_fails": recent_fails,
        "recent_replans": recent_replans,
        "trail_alerts": alerts,
        "next_action": next_action,
    }


def render_checkpoint_md(cp):
    """Render a compact (<=2 KB) human+agent readable CHECKPOINT.md."""
    lines = [
        "---",
        "type: checkpoint",
        "project: %s" % cp["project"],
        "stage: %s" % cp["stage"],
        "updated: %s" % cp["ts"],
        "---",
        "",
        "# Session Checkpoint — %s (%s %s)" % (cp["project"], cp["stage"], cp["stage_name"]),
        "",
        "- **轨道**：%s | **状态**：%s | **负责**：%s | **派发步数**：%s | **闸门**：%s" % (
            cp.get("profile", "empirical-causal"), cp["status"], cp["owner"], cp["dispatches"], cp["gate_state"]),
        "- **下一步**：%s" % cp["next_action"],
    ]
    if cp["blockers"]:
        lines.append("- **阻塞项**：" + "；".join(str(b) for b in cp["blockers"]))
    if cp["artifacts"]:
        lines.append("- **本阶段已登记产物**：" + "、".join("`%s`" % a for a in cp["artifacts"][:8]))
    else:
        lines.append("- **本阶段已登记产物**：无")
    if cp["problems"]:
        lines.append("")
        lines.append("## 退出条件缺口（%d）" % len(cp["problems"]))
        for p in cp["problems"][:8]:
            lines.append("- %s" % p)
    if cp["link_gaps"]:
        lines.append("")
        lines.append("- **跨阶段衔接缺口**：%d 处（运行 `orchestrator.py links` 查看）" % cp["link_gaps"])
    if cp["recent_fails"]:
        lines.append("")
        lines.append("## 近期失败记录")
        for f in cp["recent_fails"]:
            lines.append("- %s" % f)
    if cp.get("recent_replans"):
        lines.append("")
        lines.append("## 近期重规划（Replan，避免重踩死路）")
        for rp in cp["recent_replans"]:
            lines.append("- %s" % rp)
    if cp["trail_alerts"]:
        lines.append("")
        lines.append("## 活跃红线/冷却（Meta/trails.log）")
        for t in cp["trail_alerts"]:
            lines.append("- %s" % t)
    return "\n".join(lines) + "\n"


def write_checkpoint(vault, path, st, reason="manual", cfg=None):
    """Write 01-Research-Projects/<project>/CHECKPOINT.md and log compact_checkpoint in run-ledger.jsonl."""
    cp = build_checkpoint(vault, path, st, cfg=cfg)
    cp_path = os.path.join(os.path.dirname(path), "CHECKPOINT.md")
    with open(cp_path, "wb") as fh:
        fh.write(render_checkpoint_md(cp).encode("utf-8"))
    rel = os.path.relpath(cp_path, vault).replace("\\", "/")
    ledger_append(vault, "compact_checkpoint", project=st["project"], stage=st.get("stage"),
                  reason=reason, problems=len(cp["problems"]), path=rel)
    return rel, cp


def cmd_checkpoint(a):
    vault, path, st = project_ctx(a, readonly=not a.write)
    if a.write:
        rel, cp = write_checkpoint(vault, path, st, reason=a.reason or "manual")
        if a.json:
            print(json.dumps({"path": rel, "checkpoint": cp}, ensure_ascii=False, indent=2))
        else:
            print("已写入 %s（%s %s，退出缺口 %d 项）。" % (rel, cp["stage"], cp["stage_name"], len(cp["problems"])))
        return
    cp = build_checkpoint(vault, path, st)
    if a.json:
        print(json.dumps(cp, ensure_ascii=False, indent=2))
    else:
        print(render_checkpoint_md(cp), end="")


def _repair_hint(problem):
    """Map a verify_stage problem message to a concrete, actionable repair command."""
    if "尚无登记产物" in problem or "产物缺失" in problem:
        return "完成或补齐文件后运行：python .claude/scripts/orchestrator.py artifact <文件路径>"
    if "specs_logged" in problem or "规格" in problem:
        return "登记估计规格：python .claude/scripts/paper_tools.py spec log --id <proj>.s1 ..."
    if "citations" in problem or "引文" in problem:
        return "核查引文表：python .claude/scripts/paper_tools.py cite check"
    if "results" in problem or "结果" in problem:
        return "核查结果登记簿：python .claude/scripts/paper_tools.py results check"
    if "claims" in problem or "主张" in problem:
        return "核查大纲主张覆盖：python .claude/scripts/paper_tools.py claim check"
    if "package" in problem or "复现包" in problem:
        return "审计复现包：python .claude/scripts/paper_tools.py package check"
    if "问：" in problem or "questions" in problem:
        return "查看未决问题：python .claude/scripts/paper_tools.py questions"
    return "运行 python .claude/scripts/orchestrator.py next 查看阶段指引"


SUBAGENT_BLOAT_CHARS = 6000


def diagnose_project(vault, path, st, fix=False):
    """Consolidated read-only diagnostics (or safe stale-dispatch recovery with fix=True)."""
    cfg = load_cfg()
    sid = st.get("stage", "")
    issues = []
    fixed = []

    stale = running_dispatches(vault, cfg)
    if stale:
        if fix:
            ledger_append(vault, "recover", abandoned=len(stale), via="doctor")
            fixed.append("已将 %d 个残留运行中派出标记为 abandoned" % len(stale))
        else:
            issues.append({
                "kind": "stale_dispatch",
                "detail": "发现 %d 个残留运行中/待启动派出（%s）" % (len(stale), ", ".join(str(v[1]) for _, v in stale)),
                "fix": "python .claude/scripts/orchestrator.py recover（或 orchestrator.py doctor --fix）",
            })

    for prob in verify_stage(vault, cfg, st, sid):
        issues.append({"kind": "stage_exit_gap", "detail": prob, "fix": _repair_hint(prob)})

    gaps, _ = link_report(vault, path, st)
    if gaps:
        issues.append({
            "kind": "link_gap",
            "detail": "跨阶段衔接存在 %d 处缺口（如：%s）" % (len(gaps), gaps[0]),
            "fix": "python .claude/scripts/orchestrator.py links",
        })

    for alert in _trail_alerts(vault):
        issues.append({
            "kind": "trail_alert",
            "detail": "活跃轨迹约束：%s" % alert,
            "fix": "python .claude/scripts/orchestrator.py smell",
        })

    rows = [e for e in ledger_read(vault) if e.get("project") == st["project"]]
    stage_fails = [e for e in rows if e.get("event") == "fail" and e.get("stage") == sid]
    if stage_fails:
        last = stage_fails[-1]
        issues.append({
            "kind": "recent_fail",
            "detail": "阶段 %s 累计失败 %d 次；最近一次 %s：%s" % (
                sid, len(stage_fails), last.get("agent", "?"), (last.get("reason") or "")[:80]),
            "fix": "重试时将失败原因附入交接单；若已达上限请向研究者汇报后运行 orchestrator.py gate --decision revise",
        })

    bloated = [e for e in rows if e.get("event") == "stop" and int(e.get("final_chars") or 0) > SUBAGENT_BLOAT_CHARS]
    if bloated:
        worst = max(bloated, key=lambda e: int(e.get("final_chars") or 0))
        issues.append({
            "kind": "context_bloat",
            "detail": "检测到 %d 次子代理回传超过 %d 字符（最高 %s 回传 %d 字符），可能引发主会话上下文膨胀" % (
                len(bloated), SUBAGENT_BLOAT_CHARS, worst.get("agent", "?"), int(worst.get("final_chars") or 0)),
            "fix": "按 Templates/handoff.md 要求：长内容落盘到项目文件，子代理仅回传路径 + ≤300 字结构化摘要",
        })

    return {
        "project": st["project"],
        "profile": profile_name(cfg, st),
        "stage": sid,
        "healthy": len(issues) == 0,
        "fixed": fixed,
        "issues": issues,
    }


def cmd_doctor(a):
    vault, path, st = project_ctx(a, readonly=not a.fix)
    report = diagnose_project(vault, path, st, fix=a.fix)
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        sys.exit(0 if report["healthy"] else 1)
    print("ERC Doctor — 项目：%s  阶段：%s  状态：%s" % (
        report["project"], report["stage"], "健康" if report["healthy"] else "发现 %d 项待处理" % len(report["issues"])))
    for fx in report["fixed"]:
        print("  [已修复] %s" % fx)
    for it in report["issues"]:
        print("  - [%s] %s" % (it["kind"], it["detail"]))
        print("    修复：%s" % it["fix"])
    sys.exit(0 if report["healthy"] else 1)


def _append_dead_end(vault, project, stage, failed, reason, reopen):
    """Append a verified dead-end row to Meta/decisions.md without overwriting existing rows."""
    p = os.path.join(vault, "Meta", "decisions.md")
    if not os.path.isfile(p):
        return False
    esc = lambda s: (s or "").replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()
    row = "| %s | %s/%s | %s | %s | %s |" % (
        now()[:10], esc(project), esc(stage), esc(failed), esc(reason), esc(reopen or "需研究者重开")
    )
    with open(p, encoding="utf-8-sig", errors="replace") as fh:
        body = fh.read()
    sep = "" if body.endswith("\n") else "\n"
    with open(p, "ab") as fh:
        fh.write((sep + row + "\n").encode("utf-8"))
    return True


def latest_session_pending(vault):
    """Return (date_str, pending_text) from the newest `## [YYYY-MM-DD] session |` entry in Meta/log.md."""
    p = os.path.join(vault, "Meta", "log.md")
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8-sig", errors="replace") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return None
    hdr_re = re.compile(r"^##\s+\[(\d{4}-\d{2}-\d{2})\]\s+session\s*\|")
    last_date, last_pending = None, ""
    in_session = False
    for line in lines:
        m = hdr_re.match(line.strip())
        if m:
            in_session = True
            last_date = m.group(1)
            last_pending = ""
            continue
        if line.startswith("## "):
            in_session = False
            continue
        if in_session:
            s = line.strip()
            for prefix in ("- 仍待办：", "- 仍待办:", "- pending:", "- Pending:"):
                if s.startswith(prefix):
                    last_pending = s[len(prefix):].strip()
                    break
    if not last_date or not last_pending or last_pending.lower() in ("无", "none", "n/a", "-", "—"):
        return None
    return last_date, last_pending


def cmd_wrapup(a):
    """Append a concise session wrap-up entry (did / decided / pending) to Meta/log.md and ledger."""
    vault = find_vault(a.vault) or os.getcwd()
    ap = active_project(vault)
    proj = a.project or (ap[1].get("project", "") if ap else "") or "vault"
    day = now()[:10]
    did = (a.did or "").strip()
    decided = (a.decided or "").strip() or "无"
    pending = (a.pending or "").strip() or "无"
    log_path = os.path.join(vault, "Meta", "log.md")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    entry = "\n## [%s] session | %s\n- 做了什么：%s\n- 决定了什么：%s\n- 仍待办：%s\n" % (
        day, proj, did, decided, pending
    )
    if os.path.isfile(log_path):
        with open(log_path, encoding="utf-8-sig", errors="replace") as fh:
            body = fh.read()
        prefix = "" if (not body or body.endswith("\n")) else "\n"
    else:
        prefix = "---\ntype: log\n---\n\n# Log（知识库整理与研究日志）\n"
    with open(log_path, "ab") as fh:
        fh.write((prefix + entry).encode("utf-8"))
    ledger_append(vault, "session_wrapup", project=proj,
                  stage=(ap[1].get("stage", "") if ap else ""),
                  did=did[:160], decided=decided[:160], pending=pending[:160])
    out = {"date": day, "project": proj, "log": "Meta/log.md",
           "did": did, "decided": decided, "pending": pending}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print("已写入会话收尾日志（%s | %s）-> Meta/log.md（仍待办：%s）" % (day, proj, pending))


def cmd_replan(a):
    vault, path, st = project_ctx(a)
    sid = a.stage or st["stage"]
    if sid not in st["stages"]:
        sys.exit("未知阶段 %s" % sid)
    ledger_append(vault, "replan", project=st["project"], stage=sid,
                  failed=a.failed, reason=a.reason, pivot=a.pivot, reopen=a.reopen or None)
    logged_de = _append_dead_end(vault, st["project"], sid, a.failed, a.reason, a.reopen)
    out = {"project": st["project"], "stage": sid, "failed": a.failed, "reason": a.reason,
           "pivot": a.pivot, "decisions_updated": logged_de}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print("已记录重规划（%s %s）：放弃「%s」→ 改走「%s」%s。" % (
            st["project"], sid, a.failed, a.pivot,
            "（已同步登记至 Meta/decisions.md 走不通的路径）" if logged_de else ""))


def cmd_worktree(a):
    """Manage isolated git worktrees for rival identification specs, R&R revisions, or independent review."""
    vault = find_vault(a.vault) or os.getcwd()
    if a.action == "list":
        r = subprocess.run(["git", "-C", vault, "worktree", "list"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            sys.exit("git worktree list 失败（请确认当前目录是 git 仓库）：%s" % (r.stderr.strip() or r.stdout.strip()))
        print(r.stdout.strip())
        return
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", (a.slug or "").strip()).strip("-")
    if not slug:
        sys.exit("请提供合法分支标识（如 rival-did 或 rr-round1）。")
    wt_root = os.path.join(vault, ".erc-worktrees")
    wt_dir = os.path.join(wt_root, slug)
    branch = "erc/" + slug
    if a.action == "create":
        os.makedirs(wt_root, exist_ok=True)
        cmd = ["git", "-C", vault, "worktree", "add", "-b", branch, wt_dir]
        if a.base:
            cmd.append(a.base)
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            sys.exit("创建 worktree 失败：%s" % (r.stderr.strip() or r.stdout.strip()))
        ledger_append(vault, "worktree_create", branch=branch, path=os.path.relpath(wt_dir, vault).replace("\\", "/"))
        print("已创建隔离 worktree：%s（分支 %s）。进入该目录运行独立实验或返修，完成后用 pr-brief + gh pr create --draft 提审。" % (
            os.path.relpath(wt_dir, vault).replace("\\", "/"), branch))
    elif a.action == "remove":
        r = subprocess.run(["git", "-C", vault, "worktree", "remove", wt_dir], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            sys.exit("移除 worktree 失败（如有未提交改动请先处理）：%s" % (r.stderr.strip() or r.stdout.strip()))
        ledger_append(vault, "worktree_remove", branch=branch, path=os.path.relpath(wt_dir, vault).replace("\\", "/"))
        print("已移除隔离 worktree：%s。" % os.path.relpath(wt_dir, vault).replace("\\", "/"))


def cmd_pr_brief(a):
    """Build a structured Markdown PR body for `gh pr create --draft --body-file` (never auto-merges)."""
    vault, path, st = project_ctx(a, need=False, readonly=True)
    cfg = load_cfg()
    diff_stat = ""
    branch = ""
    try:
        br = subprocess.run(["git", "-C", vault, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if br.returncode == 0:
            branch = br.stdout.strip()
        ds = subprocess.run(["git", "-C", vault, "diff", "--stat"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if ds.returncode == 0:
            diff_stat = ds.stdout.strip()
    except OSError:
        pass
    lines = ["## 研究变更摘要（PR Brief）", ""]
    if st:
        prof = profile_name(cfg, st)
        sid = st.get("stage", "")
        problems = verify_stage(vault, cfg, st, sid) if stage_index(cfg, sid) >= 0 else []
        lines.append("- **项目**：`%s` | **轨道**：`%s` | **阶段**：`%s` | **状态**：`%s`" % (
            st["project"], prof, sid, st.get("status", "active")))
        lines.append("- **阶段核验缺口**：%d 项" % len(problems))
        if problems:
            for p in problems[:5]:
                lines.append("  - %s" % p)
    else:
        lines.append("- **项目**：无活跃项目（仓库级变更）")
    if branch:
        lines.append("- **当前分支**：`%s`" % branch)
    lines += [
        "",
        "## 改动范围（`git diff --stat`）",
        "```text",
        diff_stat or "（工作区无未暂存差异；如已提交请对照基础分支查看）",
        "```",
        "",
        "## 核验与评审清单（`REVIEW.md`）",
        "- [ ] 已运行 `/verify`（`orchestrator.py doctor` / `paper_tools.py doctor` / `wiki_lint.py lint`）",
        "- [ ] 原始层 `06-Data/raw/` 与 `03-Literature/_sources/` 未被修改",
        "- [ ] 引文 `[@key]` 与结果 `{{res:id}}` 均已登记可复现",
        "- [ ] 合并决定留给研究者（禁止自动 `gh pr merge`）",
        "",
        "> 建议命令：`gh pr create --draft --title \"<标题>\" --body-file <本文件路径>`",
    ]
    body = "\n".join(lines) + "\n"
    if a.out:
        out_p = os.path.abspath(a.out if os.path.isabs(a.out) else os.path.join(vault, a.out))
        os.makedirs(os.path.dirname(out_p), exist_ok=True)
        with open(out_p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(body)
        if a.json:
            print(json.dumps({"out": os.path.relpath(out_p, vault).replace("\\", "/"), "branch": branch}, ensure_ascii=False))
        else:
            print("已生成 PR 摘要：%s" % os.path.relpath(out_p, vault).replace("\\", "/"))
        return
    if a.json:
        print(json.dumps({"branch": branch, "body": body}, ensure_ascii=False, indent=2))
    else:
        print(body, end="")


def _read_ledger_count(path, key):
    if not os.path.isfile(path):
        return 0
    try:
        data = rjson(path)
    except (OSError, ValueError):
        return 0
    if not isinstance(data, dict):
        return 0
    val = data.get(key)
    return len(val) if isinstance(val, (dict, list)) else 0


def cmd_dashboard(a):
    """Render a self-contained offline local HTML dashboard from STATE.json and project/vault ledgers."""
    import html as _html
    vault, sp, st = project_ctx(a)
    cfg = load_cfg()
    pdir = os.path.dirname(sp)
    proj = os.path.basename(pdir)
    order = profile_order(cfg, st)
    sidx = {s["id"]: s for s in cfg["stages"]}
    cur = st.get("stage", "S1")
    stages_data = []
    passed_n = 0
    for sid in order:
        sst = (st.get("stages") or {}).get(sid, {})
        status = sst.get("status", "pending")
        if status == "passed":
            passed_n += 1
        stages_data.append({
            "id": sid,
            "name": sidx.get(sid, {}).get("name", sid),
            "status": status,
            "current": sid == cur,
            "artifacts": len(sst.get("artifacts") or []),
        })
    res_p = os.path.join(pdir, "results-ledger.json")
    if not os.path.isfile(res_p):
        res_p = os.path.join(vault, "Meta", "results-ledger.json")
    spec_p = os.path.join(pdir, "spec-ledger.json")
    if not os.path.isfile(spec_p):
        spec_p = os.path.join(vault, "Meta", "spec-ledger.json")
    cite_p = os.path.join(vault, "Meta", "citation-map.json")
    counts = {
        "results": _read_ledger_count(res_p, "results"),
        "specs": _read_ledger_count(spec_p, "specs"),
        "citations": _read_ledger_count(cite_p, "entries"),
        "passed_stages": passed_n,
        "total_stages": len(order),
    }
    recent = ledger_read(vault)[-12:]
    out_path = os.path.abspath(a.out) if a.out else os.path.join(pdir, "paper", "dashboard.html")
    esc = _html.escape
    stage_rows = "\n".join(
        '<tr class="%s"><td><code>%s</code></td><td>%s</td><td><span class="badge %s">%s</span></td><td>%d</td></tr>'
        % ("cur" if s["current"] else "", esc(s["id"]), esc(s["name"]), esc(s["status"]), esc(s["status"]), s["artifacts"])
        for s in stages_data
    )
    event_rows = "\n".join(
        "<li><code>%s</code> <b>%s</b> %s</li>"
        % (esc(str(e.get("ts", ""))[:19]), esc(str(e.get("event", ""))),
           esc(str(e.get("stage") or e.get("version") or e.get("decision") or "")))
        for e in reversed(recent)
    ) or "<li>暂无运行记录</li>"
    pct = int(round(100 * passed_n / max(len(order), 1)))
    html_doc = (
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>ERC Dashboard — %s</title>"
        "<style>"
        ":root{--bg:#f8fafc;--card:#fff;--fg:#0f172a;--muted:#64748b;--bd:#e2e8f0;--acc:#2563eb;--ok:#16a34a;--warn:#d97706}"
        "@media(prefers-color-scheme:dark){:root{--bg:#0f172a;--card:#1e293b;--fg:#f1f5f9;--muted:#94a3b8;--bd:#334155;--acc:#60a5fa;--ok:#4ade80;--warn:#fbbf24}}"
        "body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--fg);margin:0;padding:24px;line-height:1.5}"
        ".wrap{max-width:980px;margin:0 auto}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:16px 0}"
        ".card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px 16px}"
        ".num{font-size:26px;font-weight:700}.muted{color:var(--muted);font-size:13px}"
        ".bar{height:10px;background:var(--bd);border-radius:99px;overflow:hidden;margin-top:8px}.bar>div{height:100%%;background:var(--acc);width:%d%%}"
        "table{width:100%%;border-collapse:collapse;margin-top:8px}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--bd)}"
        "tr.cur{background:rgba(37,99,235,.08)}.badge{padding:2px 8px;border-radius:99px;font-size:12px;border:1px solid var(--bd)}"
        ".badge.passed{color:var(--ok);border-color:var(--ok)}.badge.active{color:var(--acc);border-color:var(--acc)}"
        "ul{margin:8px 0 0;padding-left:20px}"
        "</style></head><body><div class='wrap'>"
        "<h1>%s</h1><p class='muted'>轨道：%s · 当前阶段：<b>%s</b> · 生成时间：%s（纯本地离线面板，不联网上传）</p>"
        "<div class='bar'><div></div></div>"
        "<div class='grid'>"
        "<div class='card'><div class='muted'>阶段进度</div><div class='num'>%d / %d</div></div>"
        "<div class='card'><div class='muted'>结果账本 (results)</div><div class='num'>%d</div></div>"
        "<div class='card'><div class='muted'>规格账本 (specs)</div><div class='num'>%d</div></div>"
        "<div class='card'><div class='muted'>引文映射 (citations)</div><div class='num'>%d</div></div>"
        "</div>"
        "<div class='card'><h2>S1–S12 阶段状态</h2><table><thead><tr><th>阶段</th><th>名称</th><th>状态</th><th>产物数</th></tr></thead><tbody>%s</tbody></table></div>"
        "<div class='card' style='margin-top:16px'><h2>最近运行记录</h2><ul>%s</ul></div>"
        "</div></body></html>\n"
    ) % (
        esc(proj), pct, esc(st.get("title") or proj), esc(profile_name(cfg, st)), esc(cur), esc(now()),
        passed_n, len(order), counts["results"], counts["specs"], counts["citations"],
        stage_rows, event_rows,
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html_doc)
    if a.json:
        print(json.dumps({"project": proj, "stage": cur, "counts": counts, "output": out_path}, ensure_ascii=False, indent=2))
    else:
        print("已生成本地项目看板：%s（阶段 %s，结果 %d，规格 %d，引文 %d）" % (
            os.path.relpath(out_path, vault).replace("\\", "/"), cur,
            counts["results"], counts["specs"], counts["citations"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vault")
    ap.add_argument("--project", help="项目目录名（默认：进行中的项目）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("project_dir"); p.add_argument("--title"); p.add_argument("--profile", default=None, help="研究轨道（empirical-causal|data-first|theory|policy-review|revise-rr）"); p.add_argument("--start-stage", default=None, help="可选起始阶段（须属于所选轨道）"); p.set_defaults(f=cmd_init)
    p = sub.add_parser("profile"); p.add_argument("name", nargs="?"); p.add_argument("--list", action="store_true"); p.set_defaults(f=cmd_profile)
    p = sub.add_parser("status"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_status)
    p = sub.add_parser("next"); p.set_defaults(f=cmd_next)
    p = sub.add_parser("artifact"); p.add_argument("paths", nargs="+"); p.add_argument("--stage"); p.add_argument("--remove", action="store_true"); p.set_defaults(f=cmd_artifact)
    p = sub.add_parser("verify"); p.add_argument("--stage"); p.set_defaults(f=cmd_verify)
    p = sub.add_parser("gate")
    p.add_argument("--decision", required=True, choices=["pass", "revise", "return", "stop"])
    p.add_argument("--note", default="")
    p.add_argument("--unchecked", default="", help="what this gate's checks did not cover (required to pass stages marked require_unchecked)")
    p.add_argument("--to")
    p.add_argument("--force", action="store_true")
    p.add_argument("--fatal-resolved", action="store_true")
    p.set_defaults(f=cmd_gate)
    p = sub.add_parser("fail")
    p.add_argument("--agent", required=True)
    p.add_argument("--reason", required=True)
    p.add_argument("--category", choices=FAIL_CATEGORIES, default=None, help="失败根因分类（供 evolve.py 定向升级底座）")
    p.set_defaults(f=cmd_fail)
    p = sub.add_parser("recover"); p.set_defaults(f=cmd_recover)
    p = sub.add_parser("enforce"); p.add_argument("mode", choices=["on", "off"]); p.set_defaults(f=cmd_enforce)
    p = sub.add_parser("log"); p.add_argument("-n", type=int, default=20); p.set_defaults(f=cmd_log)
    p = sub.add_parser("trace"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_trace)
    p = sub.add_parser("links"); p.add_argument("--json", action="store_true"); p.add_argument("--strict", action="store_true")
    p.set_defaults(f=cmd_links)
    p = sub.add_parser("trail"); p.add_argument("symbol", choices=["+", "-", "x", "~", "!"])
    p.add_argument("target"); p.add_argument("note"); p.add_argument("--until"); p.add_argument("--req"); p.add_argument("--date")
    p.set_defaults(f=cmd_trail)
    p = sub.add_parser("smell"); p.add_argument("--target"); p.add_argument("--date"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_smell)
    p = sub.add_parser("intake"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--all", action="store_true"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_intake)
    p = sub.add_parser("cleanup"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_cleanup)
    p = sub.add_parser("checkpoint"); p.add_argument("--write", action="store_true"); p.add_argument("--reason", default="manual"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_checkpoint)
    p = sub.add_parser("doctor"); p.add_argument("--fix", action="store_true"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_doctor)
    p = sub.add_parser("replan")
    p.add_argument("--failed", required=True, help="失败的步骤、设定或数据源")
    p.add_argument("--reason", required=True, help="为何走不通及证据位置")
    p.add_argument("--pivot", required=True, help="调整后的替代路径或数据源")
    p.add_argument("--reopen", default="", help="可重开条件（可选）")
    p.add_argument("--stage", help="阶段（默认当前阶段）")
    p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_replan)
    p = sub.add_parser("wrapup")
    p.add_argument("--did", required=True, help="本次会话完成了什么")
    p.add_argument("--decided", default="", help="本次会话做出了什么决定")
    p.add_argument("--pending", default="", help="仍待办/下次会话接续项")
    p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_wrapup)
    p = sub.add_parser("worktree")
    p.add_argument("action", choices=["list", "create", "remove"], default="list", nargs="?")
    p.add_argument("slug", nargs="?", help="隔离分支短名（如 rival-did、rr-round1）")
    p.add_argument("--base", default="", help="可选基础 commit/branch")
    p.set_defaults(f=cmd_worktree)
    p = sub.add_parser("pr-brief")
    p.add_argument("--out", default="", help="可选输出路径（供 gh pr create --draft --body-file 使用）")
    p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_pr_brief)
    p = sub.add_parser("dashboard")
    p.add_argument("--out", default="", help="可选输出路径（默认 <项目>/paper/dashboard.html）")
    p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_dashboard)
    a = ap.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    main()
