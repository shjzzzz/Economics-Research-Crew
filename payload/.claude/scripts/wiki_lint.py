#!/usr/bin/env python3
"""Deterministic wiki checks for the Economics Research Crew vault.

Usage:
    python wiki_lint.py lint [--vault PATH] [--json] [--strict] [--against REF]
    python wiki_lint.py map [--vault PATH] [--check] [--no-embed]
    python wiki_lint.py hash FILE [--vault PATH]
    python wiki_lint.py inspect FILE [--extract] [--out FILE] [--max-chars N] [--json]

lint    : frontmatter, sources[] resolvability, broken wikilinks, orphan pages,
          index coverage, duplicate concept pages declared in Meta/aliases.csv,
          optional [source: ... | as-of: ...] fact-line lifecycle tags,
          optional <!-- current-picture:start/end --> summary blocks, page size
          hygiene, and (--against REF) non-destructive fact-line survival check.
          Scope = new research folders only (legacy tax-law notes are never scanned).
map     : generate Meta/folder-map.md (real folders) and Meta/link-map.md (wikilink graph: hubs,
          adjacency, orphans, broken links, duplicate names; legacy notes summarised per folder
          only) and refresh the compact map between ERC:MAP markers in CLAUDE.local.md (legacy vaults: CLAUDE.md) and AGENTS.md.
          --check reports drift without writing (exit 1).
hash    : print SHA256 of FILE and report whether Meta/source-registry.md
          already contains it (exit 10 if already registered).
inspect : read-only pre-check for raw sources. Stdlib parsers: .txt/.md/.csv/.html/.eml/.xlsx
          (xlsx keeps raw cell values) and, as fallback, .docx/.pptx/.pdf (pypdf optional).
          If the optional external engine OpenDocKit is installed (env ERC_OPENDOCKIT = path or "off";
          else ~/.erc/opendockit-venv; else PATH) it is run as a separate offline process for .pdf .docx
          .pptx .hwp .hwpx .odt .ods .odp .rtf .epub .doc .ppt .xls .mht .mhtml .mbox, and warnings
          are passed through. A failed engine is reported in `fallback`/`error`, never silent.
          --out FILE writes the full text to FILE (implies --extract; refuses the source itself and
          03-Data/raw, 02-Literature/_sources) so long text stays out of the conversation.

Exit codes: 0 ok, 1 errors found (or warnings with --strict), 2 scanned/unreadable PDF, 10 hash already registered.
"""
import argparse
import datetime
import email
import email.policy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

SCOPE = ["01-Research-Projects", "02-Literature", "05-Areas", "06-Theories",
         "07-Methods", "08-Research-Notes", "10-Writing"]
SECRET_RE = re.compile(r"(?i)(?:api[_-]?key|secret|token|password|passwd|密码|口令)\s*[:=：]\s*\S{6,}"
                       r"|\bsk-[A-Za-z0-9_-]{20,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bAKIA[0-9A-Z]{16}\b")
MEMORY_INDEX_MAX = 60
SKIP_PARTS = {"_sources", ".obsidian", ".claude", ".agents", ".codex", ".git", "node_modules",
              "_vendor", "_erc-staging", "_erc-backups", "_erc-trash", "Templates"}
# old versions / intermediates left beside real files (installer .new/.bak, tmp_*, *.rendered.md, tmp dirs)
LEFTOVER_RE = re.compile(r"(?i)\.(new|bak|orig|tmp)$|^_?tmp[_.-]|[._]rendered\.")
LEFTOVER_DIR_RE = re.compile(r"(?i)^_?tmp")
LEFTOVER_SCOPE = SCOPE + ["03-Data/processed", "09-Code", "Meta", "Templates"]
NEEDS_SOURCES = {"literature", "theory", "method", "synthesis", "query"}
OVERRIDE_WINDOW, OVERRIDE_MIN, OVERRIDE_LIMIT = 10, 3, 0.30  # SOFT-GATE audit: >30% forced gate passes in the last 10
STALE_DAYS = 365  # freshness policy: evidence pages not updated for a year get a review warning (never auto-edited)
PATH_EXT = (".pdf", ".md", ".txt", ".csv", ".dta", ".xlsx", ".html", ".epub", ".docx",
            ".pptx", ".doc", ".ppt", ".xls", ".hwp", ".hwpx", ".odt", ".ods", ".odp", ".rtf")
NON_PAGE_EXT = (".base", ".canvas", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".pdf", ".csv", ".dta", ".xlsx", ".docx",
                ".pptx", ".doc", ".ppt", ".xls", ".hwp", ".hwpx", ".odt", ".ods", ".odp", ".rtf")
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
CODE_FENCE = re.compile(r"```.*?```", re.S)
INLINE_CODE = re.compile(r"`[^`\n]+`")

# Optional fact-line lifecycle tag: [source: <id> | as-of: YYYY-MM-DD | valid_from: ... | valid_to: ... | retracted: ... | section: ...]
_DATE_PAT = r"\d{4}-\d{2}-\d{2}"
SOURCE_TAG_RE = re.compile(
    r"\[source:\s*(?P<source>[A-Za-z0-9][A-Za-z0-9._-]*)\s*\|\s*as-of:\s*(?P<as_of>" + _DATE_PAT + r")"
    r"(?:\s*\|\s*valid_from:\s*(?P<valid_from>" + _DATE_PAT + r"))?"
    r"(?:\s*\|\s*valid_to:\s*(?P<valid_to>" + _DATE_PAT + r"))?"
    r"(?:\s*\|\s*retracted:\s*(?P<retracted>" + _DATE_PAT + r"))?"
    r"(?:\s*\|\s*section:\s*(?P<section>[^\]|\n]+?))?"
    r"\s*\]"
)
SOURCE_TAG_START = re.compile(r"\[source:", re.I)
SOURCE_TAG_ANY = re.compile(r"\[source:[^\]\n]*\]", re.I)
LIFECYCLE_FIELD = re.compile(r"\s*\|\s*(?:valid_to|retracted):\s*" + _DATE_PAT)
PIC_START = "<!-- current-picture:start -->"
PIC_END = "<!-- current-picture:end -->"
PIC_MAX_LINES = 30
PAGE_WARN_BYTES = 20 * 1024
PAGE_MAX_BYTES = 100 * 1024
MIN_PDF_CHARS_PER_PAGE = 40
LONG_DOC_CHUNK_CHARS = 120000


def _valid_iso_date(s):
    try:
        datetime.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def parse_source_tags(line):
    """Return (valid_tag_dicts, malformed_snippets) for every '[source:' occurrence in line."""
    good, bad = [], []
    for m in SOURCE_TAG_START.finditer(line):
        tm = SOURCE_TAG_RE.match(line, m.start())
        if tm:
            good.append(tm.groupdict())
        else:
            end = line.find("]", m.start())
            bad.append(line[m.start(): end + 1 if end != -1 else len(line)])
    return good, bad


def _strip_lifecycle(line):
    line = line.rstrip()
    if "valid_to:" not in line and "retracted:" not in line:
        return line
    return SOURCE_TAG_ANY.sub(lambda m: LIFECYCLE_FIELD.sub("", m.group(0)), line)


def lifecycle_only_added(base_line, cur_line):
    """True if cur_line equals base_line, or only added valid_to/retracted inside its [source: ...] tags."""
    if base_line.rstrip() == cur_line.rstrip():
        return True
    if _strip_lifecycle(base_line) != _strip_lifecycle(cur_line):
        return False
    bt, ct = parse_source_tags(base_line)[0], parse_source_tags(cur_line)[0]
    if len(bt) != len(ct):
        return False
    for b, c in zip(bt, ct):
        for k in ("valid_to", "retracted"):
            if b.get(k) and b.get(k) != c.get(k):
                return False
    return True


def _known_source_ids(vault, scope_pages, read_cached):
    """Collect known source IDs from literature cite_keys/stems, Meta/citation-map.json, and Meta/source-registry.md."""
    ids = set()
    for p in scope_pages:
        if p.relative_to(vault).parts[0] == "02-Literature":
            ids.add(p.stem.lower())
            fm, err = parse_frontmatter(read_cached(p))
            if fm and not err and fm.get("cite_key"):
                ids.add(str(fm["cite_key"]).strip().lower())
    cmap = vault / "Meta" / "citation-map.json"
    if cmap.exists():
        try:
            data = json.loads(read(cmap))
            entries = data.get("entries", data) if isinstance(data, dict) else {}
            if isinstance(entries, dict):
                ids.update(k.lower() for k in entries.keys())
        except ValueError:
            pass
    reg = vault / "Meta" / "source-registry.md"
    if reg.exists():
        for m in re.finditer(r"\b([A-Za-z0-9][A-Za-z0-9._-]{2,})\b", read(reg)):
            tok = m.group(1).lower()
            ids.add(tok)
            if "." in tok:
                ids.add(tok.rsplit(".", 1)[0])
    return ids


def _tagged_fact_lines(text):
    """Return list of (1-based line_no, line_text) for non-code lines containing a valid [source: ...] tag."""
    out = []
    in_fence = False
    for n, ln in enumerate(text.splitlines(), 1):
        if ln.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        clean = INLINE_CODE.sub("", ln)
        if SOURCE_TAG_START.search(clean):
            good, _ = parse_source_tags(clean)
            if good:
                out.append((n, ln))
    return out


def check_against_ref(vault, ref, read_cached):
    """Verify every [source: ...] fact line in Tier 1 pages at git REF survives unchanged or with only valid_to/retracted added."""
    findings = []
    r = subprocess.run(["git", "-C", str(vault), "rev-parse", "--verify", ref], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return [{"level": "error", "file": ref, "check": "against", "msg": "git ref not found or vault is not a git repository"}]
    ls = subprocess.run(["git", "-C", str(vault), "ls-tree", "-r", "--name-only", ref], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if ls.returncode != 0:
        return [{"level": "error", "file": ref, "check": "against", "msg": "failed to list files at ref %s" % ref}]
    for rel in ls.stdout.splitlines():
        if not rel.endswith(".md"):
            continue
        rel_path = Path(rel)
        if not rel_path.parts or rel_path.parts[0] not in SCOPE:
            continue
        if any(part in SKIP_PARTS or part.startswith("_erc") for part in rel_path.parts):
            continue
        if _is_paper_version(rel_path) or _is_project_subartifact(rel_path):
            continue
        sh = subprocess.run(["git", "-C", str(vault), "show", "%s:%s" % (ref, rel)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if sh.returncode != 0:
            continue
        base_facts = _tagged_fact_lines(sh.stdout)
        if not base_facts:
            continue
        cur_path = vault / rel_path
        if not cur_path.exists():
            findings.append({"level": "error", "file": rel, "check": "against",
                             "msg": "file with %d tagged fact line(s) was deleted since %s" % (len(base_facts), ref)})
            continue
        cur_lines = [ln for _, ln in _tagged_fact_lines(read_cached(cur_path))]
        used = [False] * len(cur_lines)
        for n, bline in base_facts:
            matched = next((i for i, cline in enumerate(cur_lines) if not used[i] and lifecycle_only_added(bline, cline)), None)
            if matched is not None:
                used[matched] = True
            else:
                findings.append({"level": "error", "file": rel, "check": "against",
                                 "msg": "base line %d missing or modified beyond valid_to/retracted: %r" % (n, bline.strip()[:80])})
    return findings


def _strip_code_spans(text):
    return INLINE_CODE.sub("", CODE_FENCE.sub("", text))


def _resolve_wikilink(raw, stems, vault):
    cleaned = raw.strip().replace("\\", "/")
    no_ext = cleaned[:-3].lower() if cleaned.lower().endswith(".md") else cleaned.lower()
    hits = stems.get(_target(cleaned), [])
    if "/" in no_ext:
        return [h for h in hits
                if h.relative_to(vault).as_posix()[:-3].lower() == no_ext
                or h.relative_to(vault).as_posix()[:-3].lower().endswith("/" + no_ext)]
    return hits


def read(p):
    return p.read_text(encoding="utf-8-sig", errors="replace")


def _fm_value(val):
    """One YAML scalar: a quoted value ends at its closing quote; an unquoted one ends before ' #' (a comment)."""
    val = val.strip()
    if val[:1] in ("'", '"'):
        end = val.find(val[0], 1)
        return val[1:end] if end > 0 else val.strip("\"'")
    return re.sub(r"\s+#.*$", "", val).strip()


def parse_frontmatter(text):
    """Return (dict | None, error | None). None dict = no frontmatter."""
    text = text.lstrip("﻿")
    if not text.startswith("---"):
        return None, None
    lines = text.splitlines()
    if lines[0].strip() != "---":
        return None, "malformed opening delimiter"
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, "missing closing '---'"
    fm, key = {}, None
    for ln in lines[1:end]:
        if "\t" in ln:
            return fm, "tab character in frontmatter (YAML needs spaces)"
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", ln)
        if m and not ln.startswith((" ", "-")):
            key, val = m.group(1), m.group(2).strip()
            if not val.startswith(("'", '"')):
                val = re.sub(r"\s+#.*$", "", val)
            if val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                fm[key] = [x.strip().strip("\"'") for x in inner.split(",") if x.strip()]
            elif val == "":
                fm[key] = []
            else:
                fm[key] = _fm_value(val)
        elif ln.lstrip().startswith("- ") and key is not None:
            if not isinstance(fm.get(key), list):
                fm[key] = []
            fm[key].append(_fm_value(ln.lstrip()[2:]))
    return fm, None


def _is_paper_version(rel):
    parts = [x.lower() for x in rel.parts]
    return any(parts[i] == "paper" and i + 1 < len(parts) and parts[i + 1] == "versions" for i in range(len(parts)))


def _is_project_entry(rel):
    """True for 01-Research-Projects/<project>/PROJECT.md (the single wiki entry page per project)."""
    return len(rel.parts) == 3 and rel.parts[0] == "01-Research-Projects" and rel.parts[2].lower() == "project.md"


def _is_project_subartifact(rel):
    """True for project-internal files (paper drafts, worklogs, analysis logs) under 01-Research-Projects/<project>/."""
    return len(rel.parts) >= 3 and rel.parts[0] == "01-Research-Projects" and not _is_project_entry(rel)


def _page_label(p, vault):
    """Human-readable node label; qualifies PROJECT.md with its project folder name."""
    rel = p.relative_to(vault)
    return "%s/PROJECT" % rel.parts[1] if _is_project_entry(rel) else p.stem


def md_files(root, dirs=None):
    bases = [root / d for d in dirs] if dirs else [root]
    for base in bases:
        if not base.exists():
            continue
        for p in base.rglob("*.md"):
            rel = p.relative_to(root)
            if any(part in SKIP_PARTS or part.startswith("_erc") for part in rel.parts):
                continue
            if _is_paper_version(rel):
                continue
            yield p


def looks_like_path(s):
    return ("/" in s or "\\" in s or s.lower().endswith(PATH_EXT)) and not re.match(r"^(https?:|doi:|10\.\d)", s, re.I)


def _target(raw):
    """Lower-cased page name a [[wikilink]] target resolves to (folder and .md stripped)."""
    t = raw.strip().replace("\\", "/").split("/")[-1]
    return (t[:-3] if t.lower().endswith(".md") else t).lower()


def _stem_index(pages):
    stems = {}
    for p in pages:
        stems.setdefault(p.stem.lower(), []).append(p)
    return stems


def _index_targets(index_text):
    """Return (stems_set, rel_targets_set) extracted from [[wikilinks]] in Meta/index.md."""
    stems, rels = set(), set()
    for m in WIKILINK.finditer(index_text):
        raw = m.group(1).strip().replace("\\", "/")
        if raw.lower().endswith(".md"):
            raw = raw[:-3]
        low = raw.lower()
        rels.add(low)
        stems.add(low.split("/")[-1])
    return stems, rels


def override_rate(vault):
    """(overridden, total) over the last OVERRIDE_WINDOW gate passes in Meta/run-ledger.jsonl when the rate exceeds
    OVERRIDE_LIMIT; None when the ledger is absent, too short, or overrides are rare. Report-only."""
    path = Path(vault) / "Meta" / "run-ledger.jsonl"
    if not path.exists():
        return None
    passes = []
    for line in read(path).splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("event") == "gate" and rec.get("decision") == "pass":
            # an override only counts when something was actually waived; "unmet": [] means --force changed nothing,
            # entries without the field (written before it existed) fall back to the forced flag
            passes.append(bool(rec.get("forced")) and rec.get("unmet") != [])
    recent = passes[-OVERRIDE_WINDOW:]
    if len(recent) < OVERRIDE_MIN:
        return None
    forced = sum(recent)
    return (forced, len(recent)) if forced / len(recent) > OVERRIDE_LIMIT else None


def leftovers(vault):
    """Vault-relative paths of leftover old versions / intermediates (a flagged directory is reported once)."""
    out = [p.name for p in vault.iterdir() if p.is_file() and LEFTOVER_RE.search(p.name)]
    for d in LEFTOVER_SCOPE:
        base = vault / d
        for root, dirs, files in os.walk(base) if base.is_dir() else ():
            r = Path(root)
            keep = []
            for x in sorted(dirs):
                if x.startswith((".", "_erc")):
                    continue
                if LEFTOVER_DIR_RE.match(x):
                    out.append((r / x).relative_to(vault).as_posix())
                else:
                    keep.append(x)
            dirs[:] = keep
            out += [(r / f).relative_to(vault).as_posix() for f in sorted(files) if LEFTOVER_RE.search(f)]
    return sorted(set(out))


def _load_mounts(vault):
    """Parse optional Meta/workspace.yaml `mounts:` mapping (SOP.md logical mount primitive)."""
    ws = vault / "Meta" / "workspace.yaml"
    if not ws.exists():
        return {}, {}
    mounts = {}
    in_mounts = False
    for raw in read(ws).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw.startswith((" ", "\t")):
            in_mounts = raw.strip().startswith("mounts:")
            continue
        if in_mounts:
            m = re.match(r"^\s+([A-Za-z0-9_.-]+)\s*:\s*(.+)$", raw)
            if m:
                alias = m.group(1).strip()
                val = _fm_value(m.group(2))
                mp = Path(val)
                if not mp.is_absolute():
                    mp = (vault / mp).resolve()
                if mp.is_dir():
                    mounts[alias] = mp
    mount_stems = {}
    for alias, root in mounts.items():
        try:
            for p in md_files(root):
                mount_stems.setdefault(p.stem.lower(), []).append((alias, root, p))
        except OSError:
            pass
    return mounts, mount_stems


def _source_exists_in_mounts(src, mounts):
    if not mounts:
        return False
    if src.startswith("@") and "/" in src:
        alias, rest = src[1:].split("/", 1)
        root = mounts.get(alias)
        return bool(root and (root / rest).exists())
    return any((root / src).exists() for root in mounts.values())


def _wikilink_in_mounts(raw, mount_stems):
    if not mount_stems:
        return False
    cleaned = raw.strip().replace("\\", "/")
    if cleaned.startswith("@") and "/" in cleaned:
        _, cleaned = cleaned[1:].split("/", 1)
    no_ext = cleaned[:-3].lower() if cleaned.lower().endswith(".md") else cleaned.lower()
    hits = mount_stems.get(_target(cleaned), [])
    if not hits:
        return False
    if "/" in no_ext:
        return any(
            h.relative_to(root).as_posix()[:-3].lower() == no_ext
            or h.relative_to(root).as_posix()[:-3].lower().endswith("/" + no_ext)
            for _, root, h in hits
        )
    return True


def _updated_date(fm, key="updated"):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str((fm or {}).get(key, "")))
    try:
        return datetime.date(*map(int, m.groups())) if m else None
    except ValueError:
        return None


def _domain_drift(vault, read_cached, add):
    """Meta/domains/*.md and DOMAIN.md kept beside the data or project they describe: warn when a covered
    data/script file is missing or newer than 'checked'. A DOMAIN.md without 'covers' covers its own folder."""
    near = [p for p in vault.rglob("DOMAIN.md") if not any(s.startswith((".", "_erc")) for s in p.relative_to(vault).parts[:-1])]
    for p in sorted((vault / "Meta" / "domains").glob("*.md")) + sorted(near):
        fm = parse_frontmatter(read_cached(p))[0] or {}
        covers = fm.get("covers") or []
        if isinstance(covers, str):
            covers = [covers]
        covers = [c for c in covers if c and c != "[]"]
        if not covers and p.name == "DOMAIN.md":
            covers = [p.parent.relative_to(vault).as_posix()]
        if not covers:
            continue
        rel, checked = p.relative_to(vault).as_posix(), _updated_date(fm, "checked")
        if not checked:
            add("warning", rel, "domain-drift", "has 'covers' but no 'checked: YYYY-MM-DD'")
            continue
        for c in covers:
            t = vault / c
            files = [f for f in t.rglob("*") if f.is_file() and f != p
                     and not (p.name == "DOMAIN.md" and {"paper", "versions"} & set(f.relative_to(t).parts[:-1]))] if t.is_dir() else [t] if t.is_file() else []
            if not files:
                if not t.is_dir():
                    add("warning", rel, "domain-drift", "covered path not found: %s" % c)
            elif datetime.date.fromtimestamp(max(f.stat().st_mtime for f in files)) > checked:
                add("warning", rel, "domain-drift", "%s changed after checked %s; re-check this file" % (c, checked))


def lint(vault, strict=False, against=None):
    findings = []

    def add(level, page, check, msg):
        findings.append({"level": level, "file": str(page), "check": check, "msg": msg})

    text_cache = {}

    def read_cached(p):
        t = text_cache.get(p)
        if t is None:
            t = read(p)
            text_cache[p] = t
        return t

    _domain_drift(vault, read_cached, add)
    scope_pages = sorted(md_files(vault, SCOPE))
    all_pages = list(md_files(vault))
    non_sub_pages = [p for p in all_pages if not _is_project_subartifact(p.relative_to(vault))]
    stems = _stem_index(all_pages)
    wiki_stems = _stem_index(non_sub_pages)
    mounts, mount_stems = _load_mounts(vault)
    known_sources = _known_source_ids(vault, scope_pages, read_cached)

    index = vault / "Meta" / "index.md"
    index_text = read_cached(index) if index.exists() else None
    if index_text is None:
        add("warning", "Meta/index.md", "index", "Meta/index.md not found; index coverage not checked")
    elif len(index_text.splitlines()) > 200:
        add("warning", "Meta/index.md", "index-size",
            "Meta/index.md has %d lines (>200); prefer kb_search.py orient/search over reading index.md whole"
            % len(index_text.splitlines()))

    wiki_scope_pages = [p for p in scope_pages if not _is_project_subartifact(p.relative_to(vault))]
    inbound = {p: set() for p in wiki_scope_pages}
    index_stems, index_rels = _index_targets(index_text) if index_text else (set(), set())

    for p in scope_pages:
        rel_path = p.relative_to(vault)
        rel = rel_path.as_posix()
        subartifact = _is_project_subartifact(rel_path)
        text = read_cached(p)
        fm, err = parse_frontmatter(text)
        if err:
            add("error", rel, "frontmatter", err)
        if not subartifact:
            if fm is None:
                add("warning", rel, "frontmatter", "no frontmatter")
            elif not err:
                ptype = str(fm.get("type", "")).lower()
                if not ptype:
                    add("warning", rel, "frontmatter", "missing 'type'")
                if ptype in NEEDS_SOURCES:
                    if "sources" not in fm:
                        add("warning", rel, "sources", "type '%s' requires a 'sources' field" % ptype)
                    if "verification" not in fm:
                        add("warning", rel, "verification", "missing 'verification' (verified|unverified)")
                    checked = str(fm.get("checked") or "").strip().strip("\"'")
                    seen = _updated_date(fm, "checked")
                    if checked and not seen:
                        add("warning", rel, "freshness", "'checked' is not a YYYY-MM-DD date: %s" % checked)
                    last = seen or _updated_date(fm)
                    if last and (datetime.date.today() - last).days > STALE_DAYS:
                        add("warning", rel, "freshness", "not %s for %d days; re-check against newer sources"
                            % ("checked" if seen else "updated", (datetime.date.today() - last).days))
                srcs = fm.get("sources", [])
                if isinstance(srcs, str):
                    srcs = [srcs]
                mine, newer = _updated_date(fm), []
                for s in srcs:
                    if looks_like_path(s):
                        if not ((vault / s).exists() or (p.parent / s).exists() or _source_exists_in_mounts(s, mounts)):
                            add("error", rel, "sources", "source path not found: %s" % s)
                        elif mine:
                            sp = next((q for q in (vault / s, p.parent / s) if q.is_file() and q.suffix.lower() == ".md"), None)
                            sd = _updated_date(parse_frontmatter(read_cached(sp))[0]) if sp else None
                            if sd and sd > mine:
                                newer.append("%s (updated %s)" % (s, sd))
                if newer:
                    add("warning", rel, "source-drift", "newer source(s): %s; this page updated %s; re-check this page against the newer source"
                        % ("; ".join(newer), mine))
        for m in WIKILINK.finditer(_strip_code_spans(text)):
            target = _target(m.group(1))
            if (not _resolve_wikilink(m.group(1), stems, vault)
                    and not _wikilink_in_mounts(m.group(1), mount_stems)
                    and not target.endswith(NON_PAGE_EXT)):
                add("error", rel, "link", "broken wikilink [[%s]]" % m.group(1).strip())
        if not subartifact:
            if index_text is not None:
                if _is_project_entry(rel_path):
                    proj_name = rel_path.parts[1].lower()
                    in_idx = (proj_name in index_stems or (proj_name + "/project") in index_rels
                              or rel[:-3].lower() in index_rels)
                else:
                    in_idx = p.stem.lower() in index_stems
                if not in_idx:
                    add("warning", rel, "index", "not listed in Meta/index.md")
            same = wiki_stems.get(p.stem.lower(), [])
            if len(same) > 1 and not all(_is_project_entry(x.relative_to(vault)) for x in same):
                add("warning", rel, "duplicate", "file name is not unique in the vault, so [[%s]] is ambiguous" % p.stem)
            # optional fact-line lifecycle tags: [source: <id> | as-of: YYYY-MM-DD | ...]
            in_fence = False
            for lno, raw_ln in enumerate(text.splitlines(), 1):
                if raw_ln.lstrip().startswith(("```", "~~~")):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                clean_ln = INLINE_CODE.sub("", raw_ln)
                if SOURCE_TAG_START.search(clean_ln):
                    good, bad = parse_source_tags(clean_ln)
                    for snip in bad:
                        add("error", rel, "source-tag", "line %d: malformed source tag %r" % (lno, snip[:80]))
                    for t in good:
                        for dk in ("as_of", "valid_from", "valid_to", "retracted"):
                            if t.get(dk) and not _valid_iso_date(t[dk]):
                                add("error", rel, "source-tag", "line %d: invalid date %r in %s" % (lno, t[dk], dk))
                        if known_sources and t["source"].lower() not in known_sources:
                            add("warning", rel, "source-tag",
                                "line %d: source %r not found in literature notes, citation-map or source-registry" % (lno, t["source"]))
            # optional <!-- current-picture:start/end --> block hygiene
            if PIC_START in text:
                i0 = text.find(PIC_START)
                i1 = text.find(PIC_END, i0 + len(PIC_START))
                if i1 < 0:
                    add("error", rel, "current-picture", "unclosed %s block" % PIC_START)
                else:
                    pic_lines = [ln for ln in text[i0 + len(PIC_START):i1].splitlines() if ln.strip()]
                    if len(pic_lines) > PIC_MAX_LINES:
                        add("warning", rel, "current-picture",
                            "current-picture has %d lines (max %d)" % (len(pic_lines), PIC_MAX_LINES))
                    plain = [ln for ln in pic_lines if not ln.lstrip().startswith(("- ", "* "))]
                    if plain:
                        add("warning", rel, "current-picture",
                            "current-picture has %d non-bullet line(s), e.g. %r" % (len(plain), plain[0].strip()[:60]))
            # page size hygiene
            nbytes = len(text.encode("utf-8"))
            if nbytes > PAGE_MAX_BYTES:
                add("warning", rel, "size", "%d bytes (>100 KB); split or summarize to keep context lean" % nbytes)
            elif nbytes > PAGE_WARN_BYTES:
                add("warning", rel, "size", "%d bytes (>20 KB); consider trimming or splitting" % nbytes)

    # inbound links may come from any page in the vault (index, MOC, notes), not only scope pages
    wiki_scope_set = set(wiki_scope_pages)
    for src in all_pages:
        try:
            src_text = read_cached(src)
        except OSError:
            continue
        for m in WIKILINK.finditer(_strip_code_spans(src_text)):
            for h in _resolve_wikilink(m.group(1), stems, vault):
                if h in wiki_scope_set and h != src:
                    inbound[h].add(src)

    # aliases.csv (canonical,alias): silent when absent or empty
    ali = vault / "Meta" / "aliases.csv"
    if ali.exists():
        for line in read(ali).splitlines()[1:]:
            parts = [x.strip() for x in line.split(",")]
            if len(parts) < 2 or not parts[0] or not parts[1]:
                continue
            canon, alias = parts[0].lower(), parts[1].lower()
            if canon != alias and canon in wiki_stems and alias in wiki_stems:
                add("warning", wiki_stems[alias][0].relative_to(vault).as_posix(), "alias",
                    "page [[%s]] is an alias of [[%s]] (Meta/aliases.csv); merge or link them" % (parts[1], parts[0]))

    # Meta/memory: no credentials; index stays an index
    mem = vault / "Meta" / "memory"
    if mem.is_dir():
        for p in sorted(mem.glob("*.md")):
            if SECRET_RE.search(read(p)):
                add("error", p.relative_to(vault).as_posix(), "memory-secret",
                    "looks like a credential; memory files must not hold keys, passwords or tokens")
        idx = mem / "MEMORY.md"
        if idx.exists() and len(read(idx).splitlines()) > MEMORY_INDEX_MAX:
            add("warning", "Meta/memory/MEMORY.md", "memory-size",
                "index longer than %d lines; move detail into the linked files" % MEMORY_INDEX_MAX)
        les = mem / "lessons.md"
        if les.exists():  # its header rule: every lesson carries [verified: YYYY-MM] + a source link, <= 12 per domain
            per_domain = {}
            for line in read(les).splitlines():
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if not line.lstrip().startswith("|") or len(cells) < 4 or cells[0] == "日期" or not cells[2].replace("-", "").replace(":", ""):
                    continue
                per_domain[cells[1]] = per_domain.get(cells[1], 0) + 1
                if not re.search(r"\[verified:\s*\d{4}-\d{2}\]", line) or not WIKILINK.search(line):
                    add("warning", "Meta/memory/lessons.md", "memory-unverified",
                        "lesson lacks [verified: YYYY-MM] or a [[source]] link: %s" % cells[2][:60])
            for dom, n in sorted(per_domain.items()):
                if n > 12:
                    add("warning", "Meta/memory/lessons.md", "memory-cap",
                        "%d lessons in domain '%s' (soft cap 12); merge mature rules into their documents" % (n, dom))

    for p, srcs in inbound.items():
        if not srcs:
            add("warning", p.relative_to(vault).as_posix(), "orphan", "no inbound links from any page (index, MOC or notes)")

    try:
        if cmd_map(vault, check=True, embed=False, quiet=True, graph=build_graph(vault, text_cache=text_cache)):
            add("warning", "Meta/link-map.md", "map", "folder-map / link-map missing or out of date; run: wiki_lint.py map --vault .")
    except OSError:
        pass

    ov = override_rate(vault)
    if ov:
        add("warning", "Meta/run-ledger.jsonl", "override",
            "%d of the last %d gate passes were forced (--force); overrides should be the exception: revisit the exit conditions or the analysis plan" % ov)

    for rel in leftovers(vault):
        add("warning", rel, "leftover", "old version or intermediate file left in place: move old versions to "
            "paper/versions/, keep intermediates in _erc-tmp/ and delete them when the task ends")

    if against:
        findings.extend(check_against_ref(vault, against, read_cached))

    errors = sum(1 for f in findings if f["level"] == "error")
    warnings = sum(1 for f in findings if f["level"] == "warning")
    return findings, len(scope_pages), errors, warnings


# ---------------------------------------------------------------- maps (folder map + wikilink map)
MAP_BEGIN = "<!-- ERC:MAP:BEGIN (generated by wiki_lint.py map; do not edit by hand) -->"
MAP_END = "<!-- ERC:MAP:END -->"
GRAPH_DIRS = SCOPE + ["04-MOC", "Meta"]
MAP_HIDDEN = {".obsidian", ".claude", ".agents", ".codex", ".git", ".agentero", "node_modules", "_vendor"}
GENERATED_MAPS = {"folder-map.md", "link-map.md"}
ROOT_RULE_FILES = {"claude.md", "claude.local.md", "agents.md", "gemini.md"}
ROLES = {
    "00-Inbox": "待整理（含既有资料）",
    "01-Research-Projects": "研究项目（每项目一目录；PROJECT.md 为入口，论文在 paper/）",
    "05-Areas": "长期职责与主题领域",
    "02-Literature": "文献笔记与证据矩阵",
    "06-Theories": "理论与机制笔记",
    "07-Methods": "计量与识别方法笔记",
    "03-Data": "数据（raw 只读）",
    "09-Code": "分析脚本",
    "08-Research-Notes": "研究笔记与综合页",
    "10-Writing": "独立文稿（政策简报/评论/讲义，非项目主线）",
    "11-Archive": "已完成项目",
    "Meta": "规范、账本与机读状态",
    "04-MOC": "主题索引",
    "Templates": "模板",
}
READ_ONLY = {"03-Data/raw", "02-Literature/_sources"}
COMPACT_HUBS = 8
FULL_HUBS = 15
ADJ_CAP = 12


def _map_pages(vault):
    """(graph_pages, legacy_pages, all_pages) for the maps. Generated maps, root rule files
    (CLAUDE.md / CLAUDE.local.md / AGENTS.md) and project-internal sub-artifacts (paper drafts/worklogs/logs under
    01-Research-Projects/<proj>/) are left out so regenerating never changes the graph and
    multi-project manuscripts do not pollute the cross-project wikilink graph."""
    def keep(p):
        rel = p.relative_to(vault)
        if any(part in MAP_HIDDEN for part in rel.parts):
            return False
        if len(rel.parts) == 1 and p.name.lower() in ROOT_RULE_FILES:
            return False
        if rel.parts[0] == "Meta" and len(rel.parts) == 2 and p.name in GENERATED_MAPS:
            return False
        if rel.parts[0] == "Meta" and len(rel.parts) > 1 and rel.parts[1] in ("backups", "extras"):
            return False
        if _is_project_subartifact(rel):
            return False
        return True
    graph = sorted(p for p in md_files(vault, GRAPH_DIRS) if keep(p))
    gset = set(graph)
    allp = sorted(p for p in md_files(vault) if keep(p))
    legacy = [p for p in allp if p not in gset]
    return graph, legacy, allp


def build_graph(vault, text_cache=None):
    graph, legacy, allp = _map_pages(vault)
    stems = _stem_index(allp)
    gset = set(graph)
    rel = lambda p: p.relative_to(vault).as_posix()
    out_edges = {p: [] for p in graph}      # resolved links to other graph pages
    inbound_any = {p: set() for p in graph}  # from any page
    inbound_res = {p: set() for p in graph}  # from research pages + MOC (not Meta)
    broken = []
    legacy_stat = {}
    for src in allp:
        try:
            text = text_cache[src] if (text_cache is not None and src in text_cache) else read(src)
        except OSError:
            continue
        in_graph = src in gset
        for m in WIKILINK.finditer(_strip_code_spans(text)):
            key = _target(m.group(1))
            if key.endswith(NON_PAGE_EXT):
                continue
            hits = _resolve_wikilink(m.group(1), stems, vault)
            if not hits:
                if in_graph:
                    broken.append((rel(src), m.group(1).strip()))
                continue
            for h in hits:
                if h == src:
                    continue
                if h in gset:
                    inbound_any[h].add(src)
                    if in_graph and rel(src).split("/")[0] != "Meta":
                        inbound_res[h].add(src)
                    if in_graph and h not in out_edges[src]:
                        out_edges[src].append(h)
                if not in_graph:
                    top = rel(src).split("/")[0]
                    st = legacy_stat.setdefault(top, {"links": 0, "to_graph": 0})
                    st["links"] += 1
                    if h in gset:
                        st["to_graph"] += 1
    dups = sorted((k, sorted(rel(p) for p in v)) for k, v in stems.items()
                  if len(v) > 1 and not all(_is_project_entry(p.relative_to(vault)) for p in v))
    dups = [(k, v) for k, v in dups if any((vault / x) in gset for x in v)]
    orphans = sorted(rel(p) for p in graph if not inbound_any[p] and rel(p).split("/")[0] not in ("Meta", "04-MOC"))
    return {"graph": graph, "legacy": legacy, "rel": rel, "out": out_edges, "in_any": inbound_any,
            "in_res": inbound_res, "broken": sorted(set(broken)), "dups": dups, "orphans": orphans,
            "legacy_stat": legacy_stat}


def _hubs(g, n):
    cand = [p for p in g["graph"] if g["rel"](p).split("/")[0] != "Meta"]
    cand.sort(key=lambda p: (-len(g["in_res"][p]), -len(g["out"][p]), g["rel"](p)))
    return [p for p in cand[:n] if g["in_res"][p] or g["out"][p]]


def _count_files(path, meta_dir_str):
    n_md = n_all = 0
    for root, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if d not in MAP_HIDDEN and not d.startswith("_erc"))
        is_meta = os.path.normcase(root) == meta_dir_str
        for f in files:
            if is_meta and f in GENERATED_MAPS:
                continue
            n_all += 1
            if f.lower().endswith(".md"):
                n_md += 1
    return n_md, n_all


def folder_entries(vault):
    """[(relpath, depth, n_md, n_all, role, flags)] for top-level dirs and their direct subdirs.
    Walks each subdirectory once and aggregates counts bottom-up into its top-level parent."""
    rows = []
    meta_dir_str = os.path.normcase(str(vault / "Meta"))
    tops = sorted(d for d in vault.iterdir()
                  if d.is_dir() and d.name not in MAP_HIDDEN and not d.name.startswith(".") and not d.name.startswith("_erc"))
    legacy_scope = set(SCOPE) | {"04-MOC", "Meta", "Templates"}
    for d in tops:
        is_meta = os.path.normcase(str(d)) == meta_dir_str
        n_md = n_all = 0
        subs = []
        for entry in sorted(d.iterdir(), key=lambda x: x.name):
            if entry.is_dir():
                if entry.name not in MAP_HIDDEN and not entry.name.startswith("_erc"):
                    subs.append(entry)
            else:
                if is_meta and entry.name in GENERATED_MAPS:
                    continue
                n_all += 1
                if entry.name.lower().endswith(".md"):
                    n_md += 1
        sub_rows = []
        for s in subs:
            sm, sa = _count_files(s, meta_dir_str)
            n_md += sm
            n_all += sa
            if not s.name.startswith("."):
                rp = d.name + "/" + s.name
                sub_rows.append((rp, 2, sm, sa, "", ["只读"] if rp in READ_ONLY else []))
        flags = []
        if d.name in READ_ONLY:
            flags.append("只读")
        if d.name not in legacy_scope and n_md:
            flags.append("旧资料：目录级汇总")
        rows.append((d.name, 1, n_md, n_all, ROLES.get(d.name, ""), flags))
        rows.extend(sub_rows)
    return rows


def render_folder_map(vault, entries=None):
    rows = folder_entries(vault) if entries is None else entries
    lines = ["---", "type: map", "status: generated", "---", "",
             "# 文件夹地图（自动生成）", "",
             "> 由 `python .claude/scripts/wiki_lint.py map` 生成，请勿手改；目录变化后重新运行。只统计磁盘上的实际目录；隐藏目录、`_erc*`、`_vendor` 不列出。", "",
             "| 路径 | 用途 | Markdown 页（磁盘） | 全部文件 | 标记 |", "|---|---|---|---|---|"]
    for rp, depth, nm, na, role, flags in rows:
        name = ("`%s/`" % rp) if depth == 1 else ("&nbsp;&nbsp;`%s/`" % rp)
        lines.append("| %s | %s | %d | %d | %s |" % (name, role, nm, na, "、".join(flags)))
    lines += ["", "## 检索约定",
              "- `只读`：不得修改；`旧资料：目录级汇总`：库内既有笔记，不逐页进双链图，只在目录一级汇总，按文件夹检索。",
              "- 检索既有笔记时排除 `03-Data`、`09-Code`、`.claude`、`.agents`、`_vendor`、`_erc-*`。",
              "- 论文工作在 `01-Research-Projects/<项目>/paper/`（outline.md、draft.md、versions/、reviews.json、final.md）；`Meta/citation-map.json` 与 `Meta/results-ledger.json` 只由 `paper_tools.py` 维护。", ""]
    return "\n".join(lines)


def _folder_summary(g):
    agg = {}
    for p in g["graph"]:
        top = g["rel"](p).split("/")[0]
        a = agg.setdefault(top, {"pages": 0, "out": 0, "in": 0, "orphans": 0})
        a["pages"] += 1
        a["out"] += len(g["out"][p])
        a["in"] += len(g["in_any"][p])
    for o in g["orphans"]:
        agg[o.split("/")[0]]["orphans"] += 1
    return agg


def render_link_map(vault, g=None):
    g = g or build_graph(vault)
    rel = g["rel"]
    n_links = sum(len(v) for v in g["out"].values())
    lines = ["---", "type: map", "status: generated", "---", "",
             "# 双链地图（自动生成）", "",
             "> 由 `python .claude/scripts/wiki_lint.py map` 生成，请勿手改。图只含研究库页面（研究文件夹、`04-MOC/`、`Meta/`）；既有笔记只在末尾做目录级汇总。页面名用反引号，避免这张图自己产生入链。", "",
             "## 概况",
             "- 图内页面 %d，页间链接 %d；断链 %d；无入链页 %d；重名主干名 %d。" % (len(g["graph"]), n_links, len(g["broken"]), len(g["orphans"]), len(g["dups"])),
             "- 用法：先读枢纽页，再沿“邻接表”展开；回答时注明来源页。", "",
             "## 枢纽页（被研究页与 MOC 链入最多）", "| 页面 | 路径 | 入链 | 出链 |", "|---|---|---|---|"]
    for p in _hubs(g, FULL_HUBS):
        lines.append("| `%s` | `%s` | %d | %d |" % (_page_label(p, vault), rel(p), len(g["in_res"][p]), len(g["out"][p])))
    lines += ["", "## 按文件夹", "| 文件夹 | 页数 | 出链 | 入链 | 无入链 |", "|---|---|---|---|---|"]
    for top, a in sorted(_folder_summary(g).items()):
        lines.append("| `%s` | %d | %d | %d | %d |" % (top, a["pages"], a["out"], a["in"], a["orphans"]))
    lines += ["", "## 邻接表（研究页 → 它链向的页面）"]
    for p in g["graph"]:
        if rel(p).split("/")[0] == "Meta" or not g["out"][p]:
            continue
        outs = sorted(_page_label(q, vault) for q in g["out"][p])
        more = "" if len(outs) <= ADJ_CAP else " …（另 %d 条）" % (len(outs) - ADJ_CAP)
        lines.append("- `%s` → %s%s" % (_page_label(p, vault), "、".join("`%s`" % o for o in outs[:ADJ_CAP]), more))
    lines += ["", "## 无入链页"] + (["- `%s`" % o for o in g["orphans"]] or ["- 无"])
    lines += ["", "## 断链"] + (["- `%s` → [%s]" % (a, b) for a, b in g["broken"]] or ["- 无"])
    lines += ["", "## 重名主干名（`[[链接]]` 指向不明，建议改名）"]
    lines += (["- `%s`：%s" % (k, "；".join("`%s`" % x for x in v)) for k, v in g["dups"]] or ["- 无"])
    lines += ["", "## 旧资料（目录级汇总，不进图）", "| 文件夹 | Markdown 页 | 页内链接 | 其中指向研究页 |", "|---|---|---|---|"]
    leg = Counter(rel(p).split("/")[0] for p in g["legacy"])
    for top in sorted(leg):
        st = g["legacy_stat"].get(top, {"links": 0, "to_graph": 0})
        lines.append("| `%s` | %d | %d | %d |" % (top, leg[top], st["links"], st["to_graph"]))
    if not leg:
        lines.append("| （无） | 0 | 0 | 0 |")
    lines.append("")
    return "\n".join(lines)


def render_compact(vault, g=None, entries=None):
    g = g or build_graph(vault)
    rows = [r for r in (folder_entries(vault) if entries is None else entries) if r[1] == 1]
    n_links = sum(len(v) for v in g["out"].values())
    L = [MAP_BEGIN, "## 知识地图（自动生成；完整版：`Meta/folder-map.md`、`Meta/link-map.md`）",
         "### 文件夹地图（实际磁盘）"]
    for rp, _, nm, na, role, flags in rows:
        tag = ("〔%s〕" % "、".join(flags)) if flags else ""
        L.append("- `%s/`%s：%d 页%s" % (rp, (" " + role) if role else "", nm, tag))
    L += ["### 双链地图（研究库）",
          "- 规模：%d 页、%d 条页间链接；断链 %d、无入链 %d、重名 %d。" % (len(g["graph"]), n_links, len(g["broken"]), len(g["orphans"]), len(g["dups"])),
          "- 枢纽页（入链/出链）：" + ("、".join("`%s`（%d/%d）" % (_page_label(p, vault), len(g["in_res"][p]), len(g["out"][p])) for p in _hubs(g, COMPACT_HUBS)) or "暂无"),
          "- 检索顺序：`Meta/index.md` 与枢纽页 → 沿 `[[链接]]` 展开（邻接表见 `Meta/link-map.md`）→ 回答注明来源页；既有笔记按文件夹检索，不进图。",
          MAP_END]
    return "\n".join(L)


def _rw(path):
    raw = path.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    s = raw.decode("utf-8-sig")
    crlf = "\r\n" in s
    return bom, crlf, s.replace("\r\n", "\n")


def _write(path, bom, crlf, s):
    if crlf:
        s = s.replace("\n", "\r\n")
    path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + s.encode("utf-8"))


def embed_block(path, block, check, limit=None):
    """Replace the marked map section in path. Returns 'unchanged' | 'updated' | 'drift' | 'no-markers' | 'too-big'."""
    if not path.exists():
        return "missing"
    bom, crlf, s = _rw(path)
    i, j = s.find(MAP_BEGIN), s.find(MAP_END)
    if i < 0 or j < i:
        return "no-markers"
    new = s[:i] + block + s[j + len(MAP_END):]
    if new == s:
        return "unchanged"
    if check:
        return "drift"
    size = len((new.replace("\n", "\r\n") if crlf else new).encode("utf-8")) + (3 if bom else 0)
    if limit and size > limit:
        return "too-big"
    _write(path, bom, crlf, new)
    return "updated"


def cmd_map(vault, check=False, embed=True, quiet=False, graph=None):
    g = graph if graph is not None else build_graph(vault)
    entries = folder_entries(vault)
    meta = vault / "Meta"
    if not check:
        meta.mkdir(exist_ok=True)
    drift = False
    say = (lambda *_a: None) if quiet else print
    for name, text in (("folder-map.md", render_folder_map(vault, entries)), ("link-map.md", render_link_map(vault, g))):
        p = meta / name
        cur = p.read_text(encoding="utf-8-sig").replace("\r\n", "\n") if p.exists() else None
        if cur == text:
            say("%s: unchanged" % name)
        elif check:
            say("%s: drift" % name)
            drift = True
        else:
            p.write_text(text, encoding="utf-8", newline="\n")
            say("%s: written" % name)
    if embed:
        block = render_compact(vault, g, entries)
        targets = [("CLAUDE.local.md", None), ("AGENTS.md", 24000)]
        if (vault / "GEMINI.md").exists():
            targets.append(("GEMINI.md", 24000))
        for fname, limit in targets:
            r = embed_block(vault / fname, block, check, limit)
            if fname == "CLAUDE.local.md" and r in ("missing", "no-markers"):
                r_old = embed_block(vault / "CLAUDE.md", block, check, limit)  # legacy vault: map markers still in CLAUDE.md
                if r_old not in ("missing", "no-markers"):
                    fname, r = "CLAUDE.md", r_old
            say("%s: %s" % (fname, r))
            if r == "drift":
                drift = True
            if r == "too-big":
                say("  AGENTS.md would exceed %d bytes; shorten the map or CLAUDE.md" % limit)
    return 1 if drift else 0


def cmd_hash(vault, file):
    path = Path(file)
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    digest = h.hexdigest()
    print("sha256: " + digest)
    reg = vault / "Meta" / "source-registry.md"
    if reg.exists() and digest in read(reg).lower():
        print("status: ALREADY REGISTERED in Meta/source-registry.md")
        return 10
    print("status: new")
    return 0


# ---------------------------------------------------------------- read-only document inspector (stdlib-first)
class _HtmlText(HTMLParser):
    SKIP = {"script", "style", "head"}
    BLOCK = {"p", "div", "tr", "table", "br", "h1", "h2", "h3", "h4", "li", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.skip = 0
        if tag in self.SKIP:
            self.skip += 1
        elif tag in ("td", "th"):
            self.out.append(" | ")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)

    def text(self):
        raw = re.sub(r"[ \t]+", " ", "".join(self.out).replace("\xa0", " "))
        raw = re.sub(r" ?\| (?:\| )+", " | ", raw)
        lines = [ln.strip(" |") for ln in raw.split("\n")]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(ln for ln in lines if ln))


def _decode_bytes(data):
    """Decode UTF-16 BOM, UTF-8 (with/without BOM), or GB18030 fallback (Windows Stata/Excel CSV)."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace").replace("\r\n", "\n").replace("\r", "\n"), "utf-16"
    try:
        return data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("gb18030", errors="replace").replace("\r\n", "\n").replace("\r", "\n"), "gb18030"


def _xml_text_nodes(xml_bytes, tag_suffix):
    root = ET.fromstring(xml_bytes)
    return [el.text for el in root.iter() if el.tag.endswith(tag_suffix) and el.text]


def _docx_text(path):
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
    parts = []
    for p in root.iter():
        if p.tag.endswith("}p"):
            txt = "".join(t.text for t in p.iter() if t.tag.endswith("}t") and t.text).strip()
            if txt:
                parts.append(txt)
    return "\n\n".join(parts)


def _xlsx_text(path):
    with zipfile.ZipFile(path) as zf:
        shared = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot.iter():
                if si.tag.endswith("}si"):
                    shared.append("".join(t.text for t in si.iter() if t.tag.endswith("}t") and t.text))
        sheets = sorted(n for n in zf.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        parts = []
        for sname in sheets:
            parts.append("## " + Path(sname).stem)
            sroot = ET.fromstring(zf.read(sname))
            for row in sroot.iter():
                if not row.tag.endswith("}row"):
                    continue
                cells = []
                for c in row:
                    if not c.tag.endswith("}c"):
                        continue
                    ctype = c.attrib.get("t", "")
                    v = next((ch.text for ch in c if ch.tag.endswith("}v") and ch.text), "")
                    if ctype == "s" and v.isdigit() and int(v) < len(shared):
                        cells.append(shared[int(v)])
                    elif ctype == "inlineStr":
                        cells.append("".join(t.text for t in c.iter() if t.tag.endswith("}t") and t.text))
                    else:
                        cells.append(v)
                if any(x.strip() for x in cells):
                    parts.append(" | ".join(cells))
        return "\n".join(parts)


def _pptx_text(path):
    with zipfile.ZipFile(path) as zf:
        slides = sorted(n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n))
        parts = []
        for idx, sname in enumerate(slides, 1):
            txts = _xml_text_nodes(zf.read(sname), "}t")
            if txts:
                parts.append("## Slide %d\n%s" % (idx, "\n".join(txts)))
        return "\n\n".join(parts)


def _eml_text(path):
    msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
    hdr = "\n".join("%s: %s" % (k, msg.get(k, "")) for k in ("From", "To", "Date", "Subject"))
    body = msg.get_body(preferencelist=("plain", "html"))
    content = ""
    if body is not None:
        try:
            content = body.get_content()
        except LookupError:
            content = (body.get_payload(decode=True) or b"").decode("utf-8", errors="replace")
        if body.get_content_type() == "text/html":
            hp = _HtmlText()
            hp.feed(content)
            content = hp.text()
    return hdr + "\n\n" + content


def _html_table_to_md(html_str):
    """Best-effort stdlib conversion of an HTML <table> fragment to Markdown rows."""
    rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", html_str, flags=re.I | re.S)
    if not rows:
        hp = _HtmlText()
        hp.feed(html_str)
        return hp.text()
    out = []
    for i, r in enumerate(rows):
        cells = re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", r, flags=re.I | re.S)
        clean = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip().replace("|", "\\|") for c in cells]
        if not clean:
            continue
        out.append("| " + " | ".join(clean) + " |")
        if i == 0:
            out.append("| " + " | ".join("---" for _ in clean) + " |")
    return "\n".join(out)


def _find_multimodal_sidecar(p):
    """Discover optional pre-parsed MinerU/Docling sidecars next to a source file (zero mandatory deps)."""
    stem, parent = p.stem, p.parent
    candidates = [
        ("json", parent / "_parsed" / stem / (stem + "_content_list.json")),
        ("json", parent / "_parsed" / stem / "content_list.json"),
        ("json", parent / (stem + "_content_list.json")),
        ("md", parent / "_parsed" / stem / (stem + ".md")),
        ("md", parent / (stem + ".parsed.md")),
    ]
    for kind, cand in candidates:
        if cand.is_file() and cand.resolve() != p.resolve():
            return kind, cand
    return None, None


def _load_multimodal_sidecar(kind, sidecar):
    """Parse a MinerU/RAG-Anything content_list.json or pre-parsed Markdown into structured text + modality counts."""
    counts = {"text": 0, "table": 0, "equation": 0, "image": 0}
    if kind == "md":
        text, _ = _decode_bytes(sidecar.read_bytes())
        counts["table"] = len(re.findall(r"(?m)^\|?[\s:]*-{3,}[\s:]*\|", text))
        counts["equation"] = len(re.findall(r"\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\begin\{(?:equation|align)", text))
        counts["image"] = len(re.findall(r"!\[[^\]]*\]\([^)]+\)|!\[\[[^\]]+\]\]", text))
        counts["text"] = max(1, len([b for b in text.split("\n\n") if b.strip()]))
        return text, counts, None
    items = json.loads(sidecar.read_text(encoding="utf-8-sig"))
    if not isinstance(items, list):
        raise ValueError("content_list.json must be a JSON list")
    parts, max_page = [], 0
    for it in items:
        if not isinstance(it, dict):
            continue
        t = str(it.get("type") or "text").lower()
        pg = it.get("page_idx")
        pg_num = (int(pg) + 1) if isinstance(pg, int) else None
        if pg_num and pg_num > max_page:
            max_page = pg_num
        pg_tag = (" | Page %d" % pg_num) if pg_num else ""
        if t == "table":
            counts["table"] += 1
            cap = " ".join(it.get("table_caption") or []) if isinstance(it.get("table_caption"), list) else str(it.get("table_caption") or "")
            body = str(it.get("table_body") or "")
            if "<tr" in body.lower():
                body = _html_table_to_md(body)
            fn = " ".join(it.get("table_footnote") or []) if isinstance(it.get("table_footnote"), list) else str(it.get("table_footnote") or "")
            seg = ["[TABLE%s] %s".strip() % (pg_tag, cap.strip())] if cap.strip() else ["[TABLE%s]" % pg_tag]
            if body.strip():
                seg.append(body.strip())
            if fn.strip():
                seg.append("Footnote: " + fn.strip())
            parts.append("\n".join(seg))
        elif t == "equation":
            counts["equation"] += 1
            eq = str(it.get("text") or it.get("latex") or "").strip()
            if eq:
                parts.append("[EQUATION%s]\n$$\n%s\n$$" % (pg_tag, eq.strip("$")))
        elif t == "image":
            counts["image"] += 1
            cap = " ".join(it.get("img_caption") or it.get("image_caption") or []) if isinstance(it.get("img_caption") or it.get("image_caption"), list) else str(it.get("img_caption") or it.get("image_caption") or "")
            img_p = str(it.get("img_path") or "").strip()
            meta = " — ".join(x for x in (cap.strip(), ("path: " + img_p) if img_p else "") if x)
            parts.append("[FIGURE%s] %s" % (pg_tag, meta or "(image)"))
        else:
            txt = str(it.get("text") or "").strip()
            if txt:
                counts["text"] += 1
                parts.append(("<!-- page: %d -->\n%s" % (pg_num, txt)) if pg_num else txt)
    return "\n\n".join(parts), counts, (max_page or None)


ODK_EXT = (".pdf", ".docx", ".pptx", ".hwp", ".hwpx", ".odt", ".ods", ".odp", ".rtf", ".epub",
           ".doc", ".ppt", ".xls", ".mht", ".mhtml", ".mbox")
ODK_FALLBACK = (".pdf", ".docx", ".pptx")  # formats the stdlib/pypdf parsers can still read if the engine fails
ODK_INSTALL = ("uv venv ~/.erc/opendockit-venv --python 3.14 && "
               "uv pip install --python ~/.erc/opendockit-venv opendockit==0.4.4")


def _odk_engine():
    """Path of the optional OpenDocKit CLI: $ERC_OPENDOCKIT (off = disabled), ~/.erc/opendockit-venv, PATH."""
    env = os.environ.get("ERC_OPENDOCKIT", "").strip()
    if env:
        return None if env.lower() == "off" or not os.path.isfile(env) else env
    venv = Path.home() / ".erc" / "opendockit-venv"
    for rel in ("Scripts/opendockit.exe", "bin/opendockit"):
        if (venv / rel).is_file():
            return str(venv / rel)
    return shutil.which("opendockit")


def _odk_run(engine, p):
    """Run the engine as an offline subprocess; returns (data, None) or (None, reason). Never passes paid flags."""
    try:
        r = subprocess.run([engine, str(p.resolve()), "--json", "--max-chars", "none"], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=300)
        if r.returncode != 0:
            msg = r.stderr.decode("utf-8", "replace").strip().splitlines()
            return None, "opendockit failed (exit %d): %s" % (r.returncode, (msg[-1] if msg else "no message")[:300])
        data = json.loads(r.stdout.decode("utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("JSON object expected")
        return data, None
    except subprocess.TimeoutExpired:
        return None, "opendockit timed out after 300 s"
    except Exception as exc:
        return None, "opendockit unusable: %s: %s" % (type(exc).__name__, exc)


def inspect_file(path):
    """Read-only document inspection (stdlib-first; optional MinerU/Docling sidecar or pypdf)."""
    p = Path(path)
    if not p.is_file():
        return {"file": str(p), "status": "not_found", "error": "file not found"}, "", 1
    ext = p.suffix.lower()
    size = p.stat().st_size
    info = {"file": p.name, "ext": ext or "(none)", "bytes": size, "encoding": "binary",
            "pages": None, "chars": 0, "status": "ok", "suggested_chunks": 1}
    try:
        sc_kind, sc_path = _find_multimodal_sidecar(p) if ext in (".pdf", ".docx", ".pptx") else (None, None)
        odk = None
        engine = _odk_engine() if ext in ODK_EXT and not sc_kind else None
        if engine:
            odk, why = _odk_run(engine, p)
            if odk is None and ext in ODK_FALLBACK:
                info["fallback"] = why + "; used the built-in parser instead"
            elif odk is None:
                info["status"], info["error"] = "error", why
                return info, "", 1
        if sc_kind:
            text, mods, sc_pages = _load_multimodal_sidecar(sc_kind, sc_path)
            info["encoding"] = "multimodal-" + sc_kind
            info["sidecar"] = sc_path.name
            info["modalities"] = mods
            if sc_pages:
                info["pages"] = sc_pages
        elif odk is not None:
            text = str(odk.get("text") or "")
            info["encoding"] = "opendockit"
            if odk.get("warnings"):
                info["warnings"] = [str(w) for w in odk["warnings"]]
            if ext in (".xls", ".ods"):
                info["note"] = "numbers are display values (e.g. $120k, 46.4%) and hidden sheets are omitted; read the original file for calculations"
            if ext == ".pdf":
                secs = [str(s.get("text") or "").strip() for s in (odk.get("sections") or []) if isinstance(s, dict)]
                npg = len(secs) or int(str((odk.get("metadata") or {}).get("page_count") or 0) or 0)
                chars = sum(len(t) for t in secs)
                info["pages"], info["chars"] = npg, chars
                if not npg or chars < MIN_PDF_CHARS_PER_PAGE * npg:
                    info["status"] = "scanned_pdf"
                    info["note"] = "looks like a scanned PDF (~%d chars/page); run OCR or MinerU/Docling into _parsed/<stem>/ before ingesting" % (chars // max(1, npg))
                    return info, "", 2
        elif ext in (".txt", ".md", ".csv"):
            text, enc = _decode_bytes(p.read_bytes())
            info["encoding"] = enc
        elif ext in (".html", ".htm"):
            raw, enc = _decode_bytes(p.read_bytes())
            hp = _HtmlText()
            hp.feed(raw)
            text, info["encoding"] = hp.text(), enc
        elif ext == ".eml":
            text, info["encoding"] = _eml_text(p), "eml"
        elif ext == ".docx":
            text, info["encoding"] = _docx_text(p), "ooxml"
        elif ext == ".xlsx":
            text, info["encoding"] = _xlsx_text(p), "ooxml"
        elif ext == ".pptx":
            text, info["encoding"] = _pptx_text(p), "ooxml"
        elif ext == ".pdf":
            try:
                import pypdf  # optional; zero mandatory deps
            except ImportError:
                info["status"] = "pdf_no_extractor"
                info["note"] = "pypdf not installed; install OpenDocKit (%s), read PDF natively in Claude Code, or place MinerU/Docling output under _parsed/<stem>/" % ODK_INSTALL
                return info, "", 0
            reader = pypdf.PdfReader(str(p))
            pages = [(pg.extract_text() or "").strip() for pg in reader.pages]
            info["pages"] = len(pages)
            chars = sum(len(t) for t in pages)
            info["chars"] = chars
            if not pages or chars < MIN_PDF_CHARS_PER_PAGE * len(pages):
                info["status"] = "scanned_pdf"
                info["note"] = "looks like a scanned PDF (~%d chars/page); run OCR or MinerU/Docling into _parsed/<stem>/ before ingesting" % (chars // max(1, len(pages)))
                return info, "", 2
            text = "\n\n".join("## Page %d\n%s" % (i, t) for i, t in enumerate(pages, 1) if t)
            info["encoding"] = "pdf-text"
        else:
            info["status"] = "unsupported"
            info["note"] = "unsupported extension %s" % (ext or "(none)")
            if ext in ODK_EXT:
                info["note"] += "; the optional OpenDocKit engine reads it: " + ODK_INSTALL
            return info, "", 1
    except Exception as exc:
        info["status"] = "error"
        info["error"] = "%s: %s" % (type(exc).__name__, exc)
        return info, "", 1
    info["chars"] = len(text)
    if len(text) > LONG_DOC_CHUNK_CHARS:
        info["suggested_chunks"] = (len(text) + LONG_DOC_CHUNK_CHARS - 1) // LONG_DOC_CHUNK_CHARS
        info["note"] = "; ".join(x for x in (info.get("note"), "long document (%d chars); read in ~%d chunks" % (len(text), info["suggested_chunks"])) if x)
    header = "[SOURCE: %s | inspected: %s]\n\n" % (p.name, datetime.date.today().isoformat())
    return info, header + text.strip("\n") + "\n", 0


def _out_refused(dest, src):
    """--out must never overwrite the source or write into the immutable raw/source folders."""
    d = dest.resolve()
    parts = [x.lower() for x in d.parts]
    return d == src.resolve() or any(parts[i:i + 2] in (["03-data", "raw"], ["02-literature", "_sources"])
                                     for i in range(len(parts) - 1))


def cmd_inspect(file, extract=False, max_chars=0, as_json=False, out=None):
    dest = Path(out) if out else None
    if dest is not None:
        extract = True
        if _out_refused(dest, Path(file)):
            print("refused: --out may not be the source file or inside 03-Data/raw or 02-Literature/_sources", file=sys.stderr)
            return 1
    info, text, rc = inspect_file(file)
    if dest is not None:
        if text:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with open(dest, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text[:max_chars] if max_chars > 0 else text)
            info["out"] = str(dest.resolve())
        else:
            info["out"] = "(not written: no text extracted)"
    if as_json:
        out_d = dict(info)
        if extract and text and dest is None:
            out_d["text"] = text[:max_chars] if max_chars > 0 else text
        print(json.dumps(out_d, ensure_ascii=False, indent=2))
    else:
        for k in ("file", "ext", "bytes", "encoding", "sidecar", "modalities", "pages", "chars", "suggested_chunks", "status", "note", "fallback", "error", "out"):
            if info.get(k) is not None:
                print("%s: %s" % (k, info[k]))
        for w in info.get("warnings") or []:
            print("warning: %s" % w)
        if extract and text and dest is None:
            print("\n--- EXTRACTED TEXT ---")
            print(text[:max_chars] if max_chars > 0 else text)
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("lint")
    pl.add_argument("--vault", default=".")
    pl.add_argument("--json", action="store_true")
    pl.add_argument("--strict", action="store_true")
    pl.add_argument("--against", help="git ref: verify every [source: ...] fact line at REF survives unchanged or with only valid_to/retracted added")
    pm = sub.add_parser("map")
    pm.add_argument("--vault", default=".")
    pm.add_argument("--check", action="store_true")
    pm.add_argument("--no-embed", action="store_true")
    ph = sub.add_parser("hash")
    ph.add_argument("file")
    ph.add_argument("--vault", default=".")
    pi = sub.add_parser("inspect")
    pi.add_argument("file")
    pi.add_argument("--extract", action="store_true", help="print extracted text with [SOURCE: ...] header")
    pi.add_argument("--out", help="write the extracted text to FILE (implies --extract; prints only the path)")
    pi.add_argument("--max-chars", dest="max_chars", type=int, default=0, help="truncate extracted text to N chars")
    pi.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "inspect":
        return cmd_inspect(a.file, a.extract, a.max_chars, a.json, a.out)
    vault = Path(a.vault).resolve()
    if a.cmd == "hash":
        return cmd_hash(vault, a.file)
    if a.cmd == "map":
        return cmd_map(vault, a.check, not a.no_embed)
    findings, n, errors, warnings = lint(vault, a.strict, against=a.against)
    if a.json:
        print(json.dumps({"pages": n, "errors": errors, "warnings": warnings, "findings": findings}, ensure_ascii=False, indent=2))
    else:
        for f in findings:
            print("[%s] %s (%s): %s" % (f["level"].upper(), f["file"], f["check"], f["msg"]))
        print("scanned %d pages: %d error(s), %d warning(s)" % (n, errors, warnings))
    return 1 if errors or (a.strict and warnings) else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
