#!/usr/bin/env python3
"""Procedural memory trail layer (SOP.md v0.3.1 primitives) and 00-Inbox auto-intake for ERC.

Zero external dependencies (Python 3.8+ standard library only).

Usage:
    python trails.py trail --vault . <+|-|x|~|!> <target> <note> [--until YYYY-MM-DD] [--req COND]
    python trails.py smell --vault . [--target TARGET] [--date YYYY-MM-DD] [--json]
    python trails.py intake --vault . [--dry-run] [--all]
    python trails.py cleanup --vault . [--json]       (drafts, temp files, unused and duplicated scripts; read-only)
CURRENT.md (Templates/current-state.md) names what is live in a project; current_state() checks it.
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TRAILS_REL = Path("Meta") / "trails.log"
COMPACTION_SOFT_LIMIT = 150
TRAILS_HEADER = """# ERC Procedural Trails (SOP.md v0.3.1 compatible, append-only)
# Format: YYYY-MM-DD | <+|-|x|~|!> | <target> | <note>[ | until:YYYY-MM-DD][ | req:<cond>]
# Compaction Policy: Soft limit 150 active lines. Archive older lines to Meta/archive/trails-YYYY.log;
#   prune expired (~) and >30d (!), fold repeated (+/-), and ALWAYS preserve all active (x) hard-inhibits.
"""

SYMBOLS = {
    "+": (1.0, 30.0),
    "-": (-0.6, 45.0),
    "x": (-2.5, 150.0),
    "~": (0.0, None),
    "!": (0.0, None),
}

LINE_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})\s*\|\s*(?P<sym>[+\-x~!])\s*\|\s*(?P<target>[^|\n]+?)\s*\|\s*(?P<rest>.*)$"
)
UNTIL_RE = re.compile(r"\buntil:(\d{4}-\d{2}-\d{2})\b")
REQ_RE = re.compile(r"\breq:([^|\n]+)")


def _parse_date(s):
    return datetime.date.fromisoformat(s.strip())


def parse_trails(text):
    entries = []
    lint_issues = []
    for lno, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        m = LINE_RE.match(s)
        if not m:
            lint_issues.append("line %d: malformed trail entry" % lno)
            continue
        try:
            dt = _parse_date(m.group("date"))
        except ValueError:
            lint_issues.append("line %d: invalid date %r" % (lno, m.group("date")))
            continue
        sym = m.group("sym")
        target = m.group("target").strip()
        rest = m.group("rest").strip()
        um = UNTIL_RE.search(rest)
        rm = REQ_RE.search(rest)
        until = None
        if um:
            try:
                until = _parse_date(um.group(1))
            except ValueError:
                lint_issues.append("line %d: invalid until date %r" % (lno, um.group(1)))
        req = rm.group(1).strip() if rm else None
        note = rest.split("|")[0].strip()
        entries.append({
            "line": lno,
            "date": dt,
            "sym": sym,
            "target": target,
            "note": note,
            "until": until,
            "req": req,
        })
    return entries, lint_issues


def evaluate_trails(entries, today=None):
    """Evaluate read-time half-life weights and routing states per SOP.md v0.3.1 §3.2."""
    today = today or datetime.date.today()
    by_target = {}
    for e in entries:
        by_target.setdefault(e["target"], []).append(e)

    results = {}
    for target, evs in sorted(by_target.items()):
        evs = sorted(evs, key=lambda x: (x["date"], x["line"]))
        weight = 0.0
        last_pm_date = None
        last_x = None
        last_pos_date = None
        active_cooldown = None
        pending_req = None

        for e in evs:
            age = max(0, (today - e["date"]).days)
            sym = e["sym"]
            s_val, half_life = SYMBOLS[sym]
            if half_life:
                weight += s_val * (2.0 ** (-age / half_life))
            if sym in ("+", "-"):
                last_pm_date = e["date"]
            if sym == "+":
                last_pos_date = e["date"]
            if sym == "x":
                last_x = e
            if sym == "~":
                if e["until"] and today <= e["until"]:
                    active_cooldown = e
                elif e["req"]:
                    pending_req = e

        # Priority: x > ~ (active cooldown) > req: > friction pruned > regrown grass > active / neutral
        x_active = last_x is not None and (last_pos_date is None or last_pos_date <= last_x["date"])
        if x_active:
            x_age = max(0, (today - last_x["date"]).days)
            state = "hard_inhibit_review" if x_age >= 150 else "hard_inhibit"
            reason = last_x["note"]
        elif active_cooldown is not None:
            state = "cooldown"
            reason = "until %s (%s)" % (active_cooldown["until"].isoformat(), active_cooldown["note"])
        elif pending_req is not None and (last_pos_date is None or last_pos_date <= pending_req["date"]):
            state = "precondition_gate"
            reason = "req:%s (%s)" % (pending_req["req"], pending_req["note"])
        elif weight <= -0.15:
            state = "pruned"
            reason = "friction weight %.3f <= -0.15" % weight
        elif abs(weight) < 0.15 and last_pm_date is not None and (today - last_pm_date).days >= 90:
            state = "regrown_grass"
            reason = "idle %dd, |W|<0.15" % (today - last_pm_date).days
        elif weight >= 0.15:
            state = "active"
            reason = evs[-1]["note"]
        else:
            state = "neutral"
            reason = evs[-1]["note"]

        results[target] = {
            "state": state,
            "weight": round(weight, 4),
            "events": len(evs),
            "last_date": evs[-1]["date"].isoformat(),
            "reason": reason,
        }
    return results


def append_trail(vault, sym, target, note, until=None, req=None, date_str=None):
    if sym not in SYMBOLS:
        raise ValueError("invalid trail symbol %r (choose from + - x ~ !)" % sym)
    target = target.strip().replace("|", "-")
    note = note.strip().replace("|", " ").replace("\n", " ")
    if not target or not note:
        raise ValueError("target and note must be non-empty")
    dt = _parse_date(date_str) if date_str else datetime.date.today()
    parts = [dt.isoformat(), sym, target, note]
    if until:
        parts.append("until:%s" % _parse_date(until).isoformat())
    if req:
        parts.append("req:%s" % req.strip().replace("|", " "))
    line = " | ".join(parts) + "\n"

    tpath = Path(vault) / TRAILS_REL
    tpath.parent.mkdir(parents=True, exist_ok=True)
    if not tpath.exists():
        tpath.write_text(TRAILS_HEADER + line, encoding="utf-8")
    else:
        existing = tpath.read_text(encoding="utf-8")
        prefix = "" if (not existing or existing.endswith("\n")) else "\n"
        with tpath.open("a", encoding="utf-8") as fh:
            fh.write(prefix + line)
    return tpath, line.strip()


def smell_vault(vault, today=None, target=None):
    tpath = Path(vault) / TRAILS_REL
    if not tpath.exists():
        return {"exists": False, "active_lines": 0, "compaction_hint": False, "lint": [], "targets": {}}
    text = tpath.read_text(encoding="utf-8-sig", errors="replace")
    entries, lint_issues = parse_trails(text)
    evaluated = evaluate_trails(entries, today=today)
    if target:
        evaluated = {k: v for k, v in evaluated.items() if k == target}
    return {
        "exists": True,
        "active_lines": len(entries),
        "compaction_hint": len(entries) > COMPACTION_SOFT_LIMIT,
        "lint": lint_issues,
        "targets": evaluated,
    }


def _sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_literature_card(path):
    try:
        head = path.read_text(encoding="utf-8-sig", errors="replace")[:1200]
    except OSError:
        return False
    return bool(re.search(r"^---\s*\n.*?\btype:\s*literature\b", head, flags=re.S | re.M))


def _unique_dest(dst):
    if not dst.exists():
        return dst
    stem, suf = dst.stem, dst.suffix
    i = 1
    while True:
        cand = dst.with_name("%s_%d%s" % (stem, i, suf))
        if not cand.exists():
            return cand
        i += 1


def intake_inbox(vault, dry_run=False, include_all=False):
    """Auto-file staged items from 00-Inbox/ into canonical ERC directories and register them."""
    vpath = Path(vault)
    inbox = vpath / "00-Inbox"
    if not inbox.is_dir():
        return {"moved": [], "registered": 0, "indexed": 0, "logged": False}

    lit_dir = vpath / "02-Literature"
    src_dir = lit_dir / "_sources"
    law_dir = src_dir / "法源原文"
    plan = []

    for p in sorted(inbox.rglob("*")):
        if not p.is_file():
            continue
        rel_inbox = p.relative_to(inbox)
        parts_low = [x.lower() for x in rel_inbox.parts[:-1]]
        ext = p.suffix.lower()

        if ext == ".md" and _is_literature_card(p):
            plan.append((p, lit_dir / p.name, "card"))
        elif ext == ".md" and any("法源" in x or "legal" in x for x in parts_low):
            plan.append((p, law_dir / p.name, "legal_source"))
        elif ext in (".pdf", ".epub") and (include_all or len(rel_inbox.parts) > 1):
            plan.append((p, src_dir / p.name, "pdf_source"))

    if dry_run:
        return {
            "dry_run": True,
            "moved": [{"src": str(a.relative_to(vpath).as_posix()), "dst": str(b.relative_to(vpath).as_posix()), "kind": k} for a, b, k in plan],
            "registered": 0,
            "indexed": 0,
            "logged": False,
        }

    moved = []
    new_sources = []
    new_cards = []
    for src, dst, kind in plan:
        dst.parent.mkdir(parents=True, exist_ok=True)
        final_dst = _unique_dest(dst)
        if kind == "card":
            txt = src.read_text(encoding="utf-8-sig", errors="replace")
            txt = txt.replace("00-Inbox/官方文件/法源/", "02-Literature/_sources/法源原文/")
            txt = txt.replace("00-Inbox/文献/", "02-Literature/_sources/")
            final_dst.write_text(txt, encoding="utf-8")
            src.unlink()
            new_cards.append(final_dst)
        else:
            shutil.move(str(src), str(final_dst))
            new_sources.append((final_dst, kind))
        moved.append({"src": src.relative_to(vpath).as_posix(), "dst": final_dst.relative_to(vpath).as_posix(), "kind": kind})

    # Clean empty subdirectories under 00-Inbox/
    for d in sorted((x for x in inbox.rglob("*") if x.is_dir()), key=lambda x: len(x.parts), reverse=True):
        try:
            d.rmdir()
        except OSError:
            pass

    today_str = datetime.date.today().isoformat()
    reg_added = 0
    reg_path = vpath / "Meta" / "source-registry.md"
    if new_sources and reg_path.exists():
        reg_text = reg_path.read_text(encoding="utf-8-sig", errors="replace")
        existing_hashes = set(re.findall(r"\b[0-9a-f]{64}\b", reg_text))
        ids = [int(x) for x in re.findall(r"SRC-(\d+)", reg_text)]
        nxt = max(ids) + 1 if ids else 1
        rows = []
        for sp, kind in new_sources:
            dg = _sha256(sp)
            if dg in existing_hashes:
                continue
            stype = "Official legal (Markdown)" if kind == "legal_source" else "Academic PDF"
            rows.append("| SRC-%03d | %s | %s | `%s` | %s | `%s` | 自动归位摄入 |" % (
                nxt, sp.stem, stype, sp.relative_to(vpath).as_posix(), today_str, dg))
            existing_hashes.add(dg)
            nxt += 1
        if rows:
            marker = "\n> SHA256"
            blk = "\n".join(rows) + "\n"
            if marker in reg_text:
                reg_text = reg_text.replace(marker, "\n" + blk + marker.lstrip("\n"), 1)
            else:
                reg_text = reg_text.rstrip() + "\n" + blk
            reg_path.write_text(reg_text, encoding="utf-8")
            reg_added = len(rows)

    idx_added = 0
    idx_path = vpath / "Meta" / "index.md"
    if new_cards and idx_path.exists():
        idx_text = idx_path.read_text(encoding="utf-8-sig", errors="replace")
        rows = []
        for cp in new_cards:
            if ("[[%s]]" % cp.stem) in idx_text:
                continue
            txt = cp.read_text(encoding="utf-8-sig", errors="replace")
            tm = re.search(r'^title:\s*["\']?([^"\'\n]+)', txt, flags=re.M)
            cm = re.search(r'^cite_key:\s*["\']?([^"\'\n]+)', txt, flags=re.M)
            title = (tm.group(1).strip() if tm else cp.stem).replace("|", "｜")
            ck = cm.group(1).strip() if cm else ""
            rows.append("| [[%s]] | %s | %s | 1 | %s |" % (cp.stem, title, ck, today_str))
        if rows:
            anchor = "### 理论与机制（06-Theories）"
            if anchor in idx_text:
                idx_text = idx_text.replace(anchor, "\n".join(rows) + "\n\n" + anchor, 1)
            else:
                idx_text = idx_text.rstrip() + "\n" + "\n".join(rows) + "\n"
            idx_text = re.sub(r"^updated:\s*.*$", "updated: " + today_str, idx_text, count=1, flags=re.M)
            idx_path.write_text(idx_text, encoding="utf-8")
            idx_added = len(rows)

    logged = False
    log_path = vpath / "Meta" / "log.md"
    if moved and log_path.exists():
        log_text = log_path.read_text(encoding="utf-8-sig", errors="replace")
        entry = (
            "\n## [%s] ingest | 自动归位摄入 %d 个文件（`00-Inbox/`）\n"
            "- 项目 / 页面：`02-Literature/`、`Meta/source-registry.md`、`Meta/index.md`\n"
            "- Agent / Skill：`trails.py intake`\n"
            "- 输入：`00-Inbox/` 待归位批次\n"
            "- 输出：归位 %d 个文件（来源登记 +%d，索引 +%d）\n"
            "- 核验：SHA256 已自动计算并落盘\n"
            "- 研究者决定：自动归位规则执行\n"
        ) % (today_str, len(moved), len(moved), reg_added, idx_added)
        log_path.write_text(log_text.rstrip() + "\n" + entry, encoding="utf-8")
        logged = True

    if moved:
        wl = Path(__file__).with_name("wiki_lint.py")
        if wl.exists():
            subprocess.run([sys.executable, str(wl), "map", "--vault", str(vpath)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")

    return {"dry_run": False, "moved": moved, "registered": reg_added, "indexed": idx_added, "logged": logged}


def _ledger_protected_paths(vpath):
    """Collect normalized relative paths referenced in any results-ledger.json so they are never flagged."""
    protected = set()
    cands = [vpath / "Meta" / "results-ledger.json"]
    proj_root = vpath / "01-Research-Projects"
    if proj_root.is_dir():
        cands.extend(proj_root.glob("*/results-ledger.json"))
    for lp in cands:
        if not lp.is_file():
            continue
        try:
            data = json.loads(lp.read_text(encoding="utf-8-sig", errors="replace"))
        except (OSError, ValueError):
            continue
        entries = data.get("entries", data) if isinstance(data, dict) else {}
        if not isinstance(entries, dict):
            continue
        for val in entries.values():
            if not isinstance(val, dict):
                continue
            for k in ("source", "script", "data", "output"):
                p = val.get(k)
                if isinstance(p, str) and p.strip():
                    protected.add(p.strip().replace("\\", "/").lower())
    return protected


KEEP_VERSIONS = 3
MILESTONE_RE = re.compile(r"(?i)投稿|返修|录用|里程碑|submi|r&r|revis|accepted|milestone")
NEVER_ARCHIVE = {"合作者修改方案", "reviews", "replication", "change-log.md", "analysis-log.md"}


def old_versions(vdir):
    """Snapshots beyond the newest KEEP_VERSIONS of each document; milestones and files touched in the last 7 days stay."""
    groups = {}
    for p in vdir.iterdir():
        if p.is_file() and p.name != "change-log.md":
            key = re.sub(r"[-_.]?\d{8}[-_T]?\d{0,6}(?:-\d+)?(?=\.[^.]+$)", "", p.name)
            groups.setdefault(key.lower(), []).append(p)
    week_ago = datetime.datetime.now().timestamp() - 7 * 86400
    return sorted(p for g in groups.values()
                  for p in sorted(g, key=lambda x: (x.stat().st_mtime, x.name), reverse=True)[KEEP_VERSIONS:]
                  if p.stat().st_mtime < week_ago and not MILESTONE_RE.search(p.name))


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def archive_paths(vault, paths):
    """Move confirmed files to 11-Archive/<project>/<YYYYMMDD>/ with a manifest.csv. A versions/ folder means its old_versions().
    Everything is checked before the first move; nothing is deleted."""
    vpath = Path(vault).resolve()
    proj_root = vpath / "01-Research-Projects"
    protected = _ledger_protected_paths(vpath)
    todo, seen = [], set()
    for raw in paths:
        src = (vpath / raw).resolve()
        if proj_root not in src.parents or src.parent == proj_root:
            raise ValueError("只归档 01-Research-Projects/<项目>/ 里的文件：%s" % raw)
        if not src.exists():
            raise ValueError("找不到：%s" % raw)
        files = [src] if src.is_file() else (old_versions(src) if src.name == "versions" else [p for p in src.rglob("*") if p.is_file()])
        for p in files:
            rel = p.relative_to(vpath)
            if rel.as_posix().lower() in protected or NEVER_ARCHIVE & set(rel.parts) or p.name.endswith("ledger.json"):
                raise ValueError("受保护，不归档：%s" % rel.as_posix())
            dst = vpath / "11-Archive" / rel.parts[1] / datetime.date.today().strftime("%Y%m%d") / Path(*rel.parts[2:])
            if dst.exists():
                raise ValueError("归档位置已有同名文件：%s" % dst.relative_to(vpath).as_posix())
            if p not in seen:
                seen.add(p)
                todo.append((p, rel, dst))
    for p, rel, dst in todo:
        digest, size = _sha(p), p.stat().st_size
        man = vpath / "11-Archive" / rel.parts[1] / datetime.date.today().strftime("%Y%m%d") / "manifest.csv"
        dst.parent.mkdir(parents=True, exist_ok=True)
        new = not man.exists()
        with open(man, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as fh:  # row first: an interrupted move stays traceable
            w = csv.writer(fh)
            if new:
                w.writerow(["original", "archived", "sha256", "bytes"])
            w.writerow([rel.as_posix(), dst.relative_to(vpath).as_posix(), digest, size])
        shutil.move(str(p), str(dst))
        if _sha(dst) != digest:
            raise ValueError("归档后哈希不一致：%s" % dst)
    return [(rel.as_posix(), dst.relative_to(vpath).as_posix()) for _p, rel, dst in todo]


def restore_archive(vault, manifest):
    """Move the files of one manifest.csv back; an occupied original path or a changed file is skipped and reported."""
    vpath = Path(vault).resolve()
    back, skipped = [], []
    with open(vpath / manifest, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        src, dst = (vpath / r["archived"]).resolve(), (vpath / r["original"]).resolve()
        if vpath / "11-Archive" not in src.parents or vpath / "01-Research-Projects" not in dst.parents:
            skipped.append(r["original"])
        elif src.is_file() and not dst.exists() and _sha(src) == r["sha256"]:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            back.append(r["original"])
        else:
            skipped.append(r["original"])
    return back, skipped


CURRENT_MAX_LINES = 60
CODE_EXT = {".py", ".r", ".do", ".ado", ".jl", ".m", ".ps1", ".sh"}
TEXT_EXT = CODE_EXT | {".md", ".json", ".txt", ".bat", ".toml", ".yaml", ".yml", ".qmd", ".rmd", ".tex", ".ipynb"}
OLD_DIR_RE = re.compile(r"(?i)^_?(?:bak|backup|old|legacy|archive|deprecated)(?:$|[-_.\d])|(?:[-_](?:bak|backup|old))$|备份|旧版")
OLD_CODE_RE = re.compile(r"(?i)[-_](?:v\d+|old|bak|copy|backup|final|fix\d*)$")
SKIP_SCAN = {".git", ".venv", "venv", "env", "node_modules", "__pycache__", "renv", "site-packages", "raw", "data", "versions"}
DROPPED_RE = re.compile(r"^#+\s*(?:已放弃|已弃用|Abandoned)", re.I)


def split_current(text):
    """CURRENT.md without front matter and quotes -> (lines on what is live, lines under the abandoned heading)."""
    text = re.sub(r"\A---\r?\n.*?\r?\n---\r?\n", "", text, flags=re.S)
    live, dropped, into = [], [], None
    for ln in text.splitlines():
        if ln.startswith("#"):
            into = dropped if DROPPED_RE.match(ln) else live
        if ln.strip() and not ln.startswith(">"):
            (live if into is None else into).append(ln.rstrip())
    return live, dropped


def _ticked_paths(lines):
    out = []
    for tok in re.findall(r"`([^`\n]+)`", "\n".join(lines)):
        tok = tok.strip().replace("\\", "/")
        if re.search(r"\.[A-Za-z][A-Za-z0-9]{0,4}$", tok) and not re.search(r"[\s*<>{}|:]", tok.split("/")[-1]):
            out.append(tok)
    return out


def current_state(vault, proj):
    """{"path", "text", "problems"} of <project>/CURRENT.md, or None when the project has none."""
    vpath, proj = Path(vault).resolve(), Path(proj).resolve()
    cp = proj / "CURRENT.md"
    if not cp.is_file():
        return None
    live, dropped = split_current(cp.read_text(encoding="utf-8-sig", errors="replace"))
    filled = [ln for ln in live + dropped if not ln.startswith("#") and not re.match(r"^\s*(?:[-*]|\d+\.)\s*(?:[^：:]*[：:])?\s*$", ln)]
    problems = []
    if not filled:
        return {"path": cp, "text": "", "problems": ["还是空模板"]}
    if len(live) + len(dropped) > CURRENT_MAX_LINES:
        problems.append("%d 行，超过 %d 行；历史移到 Meta/log.md" % (len(live) + len(dropped), CURRENT_MAX_LINES))
    stamp, missing, newer = cp.stat().st_mtime, [], []
    for tok in dict.fromkeys(_ticked_paths(live)):
        hit = next((b / tok for b in (proj, vpath) if (b / tok).exists()), None)
        if hit is None:
            missing.append(tok)
    if missing:
        problems.append("列出的文件不存在：" + "、".join(missing[:5]))
    listed = "\n".join(live + dropped)
    for p in _walk(proj / "code"):
        rel = p.relative_to(proj)
        if (p.suffix.lower() in CODE_EXT and p.name not in listed and p.stem not in listed
                and p.stat().st_mtime > stamp + 86400):
            newer.append(rel.as_posix())
    if newer:
        problems.append("清单更新后又有 %d 个未列入的程序：%s" % (len(newer), "、".join(sorted(newer)[:3])))
    return {"path": cp, "text": "\n".join(live + dropped), "problems": problems}


def _walk(top):
    """Files under top, leaving out environments, data, snapshots and every old/backup/tmp folder."""
    for root, dirs, files in os.walk(str(top)):
        dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP_SCAN and not d.startswith((".", "_erc"))
                         and d.lower() != "tmp" and not OLD_DIR_RE.search(d))
        for f in sorted(files):
            yield Path(root) / f


def code_candidates(vpath, proj):
    """(path, category, reason, bytes) of scripts that look out of use. Name matching only: every row is a question, not a verdict."""
    out, texts, scripts = [], [], []
    recent = datetime.datetime.now().timestamp() - 7 * 86400
    for root, dirs, _files in os.walk(str(proj)):
        keep = []
        for d in sorted(dirs):
            if d.lower() in SKIP_SCAN or d.startswith((".", "_erc")) or d in NEVER_ARCHIVE:
                continue
            p = Path(root) / d
            if OLD_DIR_RE.search(d):
                files = [x for x in p.rglob("*") if x.is_file()]
                n = sum(x.suffix.lower() in CODE_EXT for x in files)
                if n:
                    out.append((p, "old-code-dir", "旧程序目录（%d 个程序，共 %d 个文件%s）" % (
                        n, len(files), "；近 7 天动过，先别归档" if max(p.stat().st_ctime, max(x.stat().st_mtime for x in files)) > recent else ""), sum(x.stat().st_size for x in files)))
                continue
            keep.append(d)
        dirs[:] = keep
    dropped = ""
    meta = vpath / "Meta"
    for p in list(_walk(proj)) + (list(_walk(meta)) if meta.is_dir() else []):
        ext = p.suffix.lower()
        if ext not in TEXT_EXT:
            continue
        try:
            if p.stat().st_size > 2000000:
                continue
            body = p.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        if p == proj / "CURRENT.md":
            live, gone = split_current(body)
            body, dropped = "\n".join(live), "\n".join(gone)
        texts.append((p, body))
        rel = p.relative_to(proj) if proj in p.parents else None
        if rel and ext in CODE_EXT and rel.parts[0] == "code":
            scripts.append(p)
    names = {p.stem.lower() for p in scripts}
    for p in scripts:
        if p.stem.startswith("__"):
            continue
        base = OLD_CODE_RE.sub("", p.stem)
        st = p.stat()
        if p.name in dropped or re.search(r"(?<!\w)%s(?!\w)" % re.escape(p.stem), dropped):
            out.append((p, "abandoned-code", "CURRENT.md 已列为放弃", st.st_size))
        elif base != p.stem and base.lower() in names:
            out.append((p, "versioned-code", "与 %s 并存，只留一个现行版" % base, st.st_size))
        elif st.st_mtime < recent and not any(q != p and p.stem in body for q, body in texts):
            out.append((p, "unreferenced-code", "项目内没有别的文件提到它；可能是手动运行的入口，先确认", st.st_size))
    return out


def audit_redundant(vault):
    """Read-only scan for obsolete/redundant files to prompt user for deletion or archiving (never deletes)."""
    vpath = Path(vault)
    protected = _ledger_protected_paths(vpath)
    items = []

    def add(rel, category, action, reason, size=0):
        norm = rel.replace("\\", "/")
        if norm.lower() in protected:
            return
        items.append({"path": norm, "category": category, "suggest": action, "reason": reason, "bytes": size})

    # 1. _erc-tmp/ and _erc-trash/ leftovers
    for special, cat, act, why in (
        ("_erc-tmp", "temp", "delete", "临时中间目录残留"),
        ("_erc-trash", "trash", "delete", "待清空回收目录"),
    ):
        d = vpath / special
        if d.is_dir():
            files = [p for p in d.rglob("*") if p.is_file()]
            if files:
                add(special + "/", cat, act, "%s（%d 个文件）" % (why, len(files)), sum(p.stat().st_size for p in files))

    # 2. _erc-backups/ accumulation (>3 snapshots)
    bdir = vpath / "_erc-backups"
    if bdir.is_dir():
        snaps = sorted([p for p in bdir.iterdir() if p.is_dir()], key=lambda p: p.name)
        if len(snaps) > 3:
            for old in snaps[:-3]:
                files = [p for p in old.rglob("*") if p.is_file()]
                add(old.relative_to(vpath).as_posix() + "/", "old-backup", "delete",
                    "历史升级备份（保留最近 3 份即可，含 %d 个文件）" % len(files),
                    sum(p.stat().st_size for p in files))

    # 3. 00-Inbox/ parked items
    inbox = vpath / "00-Inbox"
    if inbox.is_dir():
        for p in sorted(inbox.rglob("*")):
            if p.is_file():
                add(p.relative_to(vpath).as_posix(), "inbox", "intake_or_delete",
                    "滞留 00-Inbox/（归位摄入或移出删除）", p.stat().st_size)

    # 4. Versioned old drafts / submission folders & leftover extensions inside projects
    ver_re = re.compile(r"(?i)(?:_v\d+|[-_]old|[-_]bak|[-_]copy|备份|旧版)\.(docx|pdf|md)$|\.(bak|orig|tmp|new)$")
    proj_root = vpath / "01-Research-Projects"
    if proj_root.is_dir():
        for proj in sorted(p for p in proj_root.iterdir() if p.is_dir()):
            paper = proj / "paper"
            if not paper.is_dir():
                continue
            for p in sorted(paper.iterdir()):
                rel = p.relative_to(vpath).as_posix()
                if p.is_file() and ver_re.search(p.name):
                    add(rel, "superseded-draft", "archive_or_delete",
                        "疑似旧版本稿件/备份，建议移入 paper/versions/ 或归档删除", p.stat().st_size)
                elif p.is_dir() and re.match(r"(?i)^(submission_|archive_|old_)", p.name):
                    files = [x for x in p.rglob("*") if x.is_file()]
                    add(rel + "/", "old-submission", "archive",
                        "历史投稿快照目录（%d 个文件），定稿后可归档至 11-Archive/" % len(files),
                        sum(x.stat().st_size for x in files))
            vdir = paper / "versions"
            if vdir.is_dir():
                vfiles = old_versions(vdir)
                if vfiles:
                    add(vdir.relative_to(vpath).as_posix() + "/", "many-versions", "archive",
                        "%d 个历史快照可归档（每份稿件留最近 %d 份，投稿等节点和近 7 天的不动）" % (len(vfiles), KEEP_VERSIONS),
                        sum(x.stat().st_size for x in vfiles))

    # 5. Scripts that look out of use (name matching; the researcher decides)
    if proj_root.is_dir():
        for proj in sorted(p for p in proj_root.iterdir() if p.is_dir()):
            for p, cat, why, size in code_candidates(vpath, proj):
                add(p.relative_to(vpath).as_posix() + ("/" if p.is_dir() else ""), cat, "archive", why, size)

    return {"count": len(items), "total_bytes": sum(i["bytes"] for i in items), "items": items}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("trail", help="append a single procedural trail line to Meta/trails.log")
    p.add_argument("--vault", default=".")
    p.add_argument("symbol", choices=["+", "-", "x", "~", "!"])
    p.add_argument("target")
    p.add_argument("note")
    p.add_argument("--until", default=None)
    p.add_argument("--req", default=None)
    p.add_argument("--date", default=None)

    p = sub.add_parser("smell", help="evaluate half-life decayed routing state from Meta/trails.log")
    p.add_argument("--vault", default=".")
    p.add_argument("--target", default=None)
    p.add_argument("--date", default=None)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("intake", help="auto-file staged documents from 00-Inbox/ and register them")
    p.add_argument("--vault", default=".")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--all", action="store_true", help="also move top-level PDFs in 00-Inbox/")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("cleanup", help="audit obsolete/redundant files (read-only unless --archive/--restore; never deletes)")
    p.add_argument("--vault", default=".")
    p.add_argument("--archive", nargs="+", metavar="PATH", help="move researcher-confirmed files to 11-Archive/ with a manifest")
    p.add_argument("--restore", metavar="MANIFEST", help="move the files of an archive manifest.csv back")
    p.add_argument("--json", action="store_true")

    a = ap.parse_args(argv)
    if a.cmd == "trail":
        tpath, line = append_trail(a.vault, a.symbol, a.target, a.note, until=a.until, req=a.req, date_str=a.date)
        print("trailed -> %s: %s" % (tpath, line))
    elif a.cmd == "smell":
        today = _parse_date(a.date) if a.date else None
        res = smell_vault(a.vault, today=today, target=a.target)
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return
        if not res["exists"]:
            print("Meta/trails.log 尚不存在（0 条痕量记录）。")
            return
        for msg in res["lint"]:
            print("[TRAIL-LINT] %s" % msg)
        if res["compaction_hint"]:
            print("[Compaction Hint] Meta/trails.log 已有 %d 条（软上限 %d），请按文件头策略折叠归档至 Meta/archive/trails-YYYY.log（保留全部生效 x）。" % (
                res["active_lines"], COMPACTION_SOFT_LIMIT))
        for tgt, info in res["targets"].items():
            print("%-28s %-19s W=%+.3f  (%d ev, last %s)  %s" % (
                tgt, info["state"], info["weight"], info["events"], info["last_date"], info["reason"]))
    elif a.cmd == "intake":
        res = intake_inbox(a.vault, dry_run=a.dry_run, include_all=a.all)
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return
        prefix = "[DRY-RUN] " if a.dry_run else ""
        print("%s归位 %d 个文件（source-registry +%d，index +%d，log=%s）。" % (
            prefix, len(res["moved"]), res["registered"], res["indexed"], res["logged"]))
        for m in res["moved"]:
            print("  %s -> %s (%s)" % (m["src"], m["dst"], m["kind"]))
    elif a.cmd == "cleanup" and (a.archive or a.restore):
        try:
            if a.archive:
                done = archive_paths(a.vault, a.archive)
                print("已归档 %d 个文件（可用 cleanup --restore <manifest.csv> 移回）：" % len(done))
                for src, dst in done:
                    print("  %s -> %s" % (src, dst))
            else:
                back, skipped = restore_archive(a.vault, a.restore)
                print("已移回 %d 个文件；跳过 %d 个（原位置已有文件、归档件缺失或被改过）%s" % (
                    len(back), len(skipped), "：" + "、".join(skipped) if skipped else ""))
        except (OSError, ValueError, KeyError) as e:
            sys.exit("未完成：%s" % e)
    elif a.cmd == "cleanup":
        res = audit_redundant(a.vault)
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return
        if not res["items"]:
            print("未发现过时或冗余文件。")
            return
        print("发现 %d 处过时/冗余候选（共 %.1f KB；只读提示，未删除任何文件，请确认后删除或归档）：" % (
            res["count"], res["total_bytes"] / 1024.0))
        for it in res["items"]:
            print("  [%-16s] %-16s %s  (%s)" % (it["category"], it["suggest"], it["path"], it["reason"]))


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    main()
