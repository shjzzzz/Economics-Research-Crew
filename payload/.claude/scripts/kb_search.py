#!/usr/bin/env python3
"""Local full-text retrieval over the research vault. No embeddings, no models, no network.

    python kb_search.py search QUERY... [--vault PATH] [--scope wiki|legacy|raw|project|meta|all]
                        [--type T[,T]] [--year Y|Y1-Y2] [--cite-key K] [--limit DOCS]
                        [--mode any|all] [--expand-links HOPS]
                        ERC_SEARCH_LOG=1 appends one JSON line per query (ts, query, scope, hit count,
                        top-5 paths; no text) to <vault>/.erc-index/search-log.jsonl (off by default)
    python kb_search.py orient QUERY... [--vault PATH] [--scope S] [--limit DOCS]
                        pre-query orientation map: matched aliases, MOC hubs, and hits sorted
                        chronologically (oldest -> newest) so later amendments/papers stand out
    python kb_search.py check-cites FILE [--vault PATH]
                        verify every [source: <id> ...] and [@key] cited in FILE exists in the vault
    python kb_search.py index  [--vault PATH] [--rebuild]
    python kb_search.py stats  [--vault PATH]
    python kb_search.py context TASK... [--vault PATH] [--limit N] [--engine fts|cognee]
                        [--section background|literature|theory|empirical|results|rebuttal]
                        evidence pack for a hand-off or paper paragraph: path#line refs + excerpts
                        read from the files; --section enables section-aware Agentic RAG routing
    python kb_search.py cognee-index [--vault PATH] [--scope wiki[,meta]]
                        optional local semantic index (cognee, CPU models, no LLM, no telemetry) in
                        .erc-index/cognee; then search/context --engine cognee. Never indexes raw sources
    python kb_search.py eval QRELS.json [--vault PATH] [--k 5,10] [--scope S]
                        retrieval benchmark: QRELS = [{"q": question, "expect": [cite_key or file stem]}];
                        supports trap/no-answer cases ("expect": [] or "trap": true) and reports
                        recall@k, MRR, misses, and trap_refusal_rate; hop cases ("hop": true: no shared
                        word with the expected page) are scored apart, with and without --expand-links 1;
                        also reports ndcg@k, and recall/MRR per "category" when cases carry one
    python kb_search.py eval-draft [--vault PATH] [--out FILE] [--min-hits N]
                        draft QRELS from the search log: one needs_review case per distinct query seen
                        at least N times (default 1), expect = most frequent first hit; zero-hit
                        queries become trap candidates. Review every case before using it with eval

Every command first brings <vault>/.erc-index/kb.sqlite up to date (stat-based, incremental), so
results never lag behind the notes. Notes are split into heading-level chunks; Chinese is indexed as
character bigrams, English as lowercase words. Ranking is BM25 (title/heading 5, keywords/tags/authors 4,
body 1). Freshness rerank: a hit whose page is superseded (frontmatter superseded_by: [[new]], status:
superseded|retracted|deprecated, or another page lists it under supersedes:) or whose [source: ...] fact lines
are all retracted / past valid_to keeps its order but moves after current hits, with a "stale" reason.
Meta/aliases.csv (canonical,alias) is expanded both ways at query time. --expand-links adds
wikilink neighbours of the hits. Hits carry cite_key, path, heading path, line range and coverage (share of query terms found); they are leads,
never conclusions: re-read the page before citing. No hit -> {"hits": [], "note": "no match"}, exit 0.
Use keywords rather than sentences; Chinese terms need >= 2 characters; "quotes" keep a phrase together.
Scopes: wiki (default: Tier 1 folders, MOC, PROJECT.md), legacy (other notes), raw (02-Literature/_sources),
project (project drafts/logs), meta (Meta/, including the results and specification ledgers, indexed as one
section per entry so "which specification produced this number" is searchable). Never indexed: dot-folders, _erc*, _vendor, node_modules,
Templates, 03-Data, 09-Code, paper/versions, root CLAUDE.md/CLAUDE.local.md/AGENTS.md.
"""
import argparse
import csv
import datetime
import json
import math
import os
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wiki_lint as wl  # parse_frontmatter, WIKILINK, CODE_FENCE, INLINE_CODE, SCOPE, project helpers

VERSION = 6  # bump when schema or tokenizer changes (stored in PRAGMA user_version)
DB = ".erc-index/kb.sqlite"
WIKI_DIRS = set(wl.SCOPE) | {"04-MOC"}
SKIP_DIRS, TOP_SKIP = {"node_modules", "_vendor", "Templates"}, {"03-Data", "09-Code"}
TIERS = ("wiki", "legacy", "raw", "project", "meta")
BODY_FIELDS = ("claim_scope", "locator")  # long frontmatter text: searchable as a "(frontmatter)" chunk
KEYWORD_FIELDS = ("keywords", "tags", "method", "focus", "research_field", "authors", "journal", "type")
LEDGER_NAMES = {"results-ledger.json": "结果登记簿 results ledger", "spec-ledger.json": "规格账本 specification ledger"}
LEDGERS = {"Meta/" + k: v for k, v in LEDGER_NAMES.items()}


def _is_ledger(rel):
    p = rel.as_posix()
    if p in LEDGERS:
        return True
    parts = rel.parts
    return len(parts) == 3 and parts[0] == "01-Research-Projects" and parts[2] in LEDGER_NAMES
CHUNK = 1500
CJK = "[㐀-䶿一-鿿豈-﫿]+"
CJK_RE = re.compile(CJK)
WORD = re.compile("[0-9A-Za-zÀ-ɏ]+|" + CJK)
HEAD = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCES = ("\x60\x60\x60", "~~~")
STOP = {"the", "an", "of", "in", "on", "and", "or", "to", "for", "is", "are", "was", "were", "what", "how",
        "why", "which", "with", "by", "at", "from", "that", "this", "be", "as", "do", "does"}
SCHEMA = """
CREATE TABLE docs(id INTEGER PRIMARY KEY, path TEXT UNIQUE, stamp TEXT, tier TEXT, type TEXT, cite_key TEXT,
                  title TEXT, year INTEGER, verification TEXT, stem TEXT, kw TEXT, superseded TEXT);
CREATE TABLE chunks(id INTEGER PRIMARY KEY, doc_id INTEGER, heading TEXT, l1 INTEGER, l2 INTEGER, text TEXT,
                    modalities TEXT DEFAULT '');
CREATE TABLE links(doc_id INTEGER, target TEXT);
CREATE TABLE supersedes(doc_id INTEGER, target TEXT);
CREATE INDEX ix_chunks ON chunks(doc_id);
CREATE INDEX ix_links ON links(doc_id);
CREATE INDEX ix_stem ON docs(stem);
CREATE VIRTUAL TABLE fts USING fts5(title, keywords, body, tokenize='unicode61 remove_diacritics 2');
"""
COLS = ("d.path, d.tier, d.type, d.cite_key, d.title, d.year, d.verification, d.kw, d.stem, d.superseded, "
        "c.heading, c.l1, c.l2, c.text, c.modalities")
MODALITIES = ("table", "equation", "figure")
MOD_TABLE_RE = re.compile(r"(?m)^\|?[\s:]*-{3,}[\s:]*\|")
MOD_EQ_RE = re.compile(r"\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\begin\{(?:equation|align|gather|multline)")
MOD_FIG_RE = re.compile(r"!\[[^\]]*\]\([^)]+\)|!\[\[[^\]]+\.(?:png|jpe?g|svg|webp|pdf)\]\]", re.I)


def detect_modalities(text):
    """Return sorted comma-separated multimodal tags present in a markdown chunk (stdlib only)."""
    found = []
    if MOD_TABLE_RE.search(text):
        found.append("table")
    if MOD_EQ_RE.search(text):
        found.append("equation")
    if MOD_FIG_RE.search(text):
        found.append("figure")
    return ",".join(found)
STALE_STATUS = {"superseded", "retracted", "deprecated"}
JOIN = " JOIN chunks c ON c.id = fts.rowid JOIN docs d ON d.id = c.doc_id"


def tokenize(text):
    out = []
    for w in WORD.findall(text):
        if CJK_RE.fullmatch(w):
            out += [w] if len(w) == 1 else [w[i:i + 2] for i in range(len(w) - 1)]
        else:
            out.append(w.lower())
    return out


def as_list(v):
    return [str(x) for x in (v if isinstance(v, list) else [v]) if x and str(x).strip()]


# ---------------------------------------------------------------- index
def connect(vault, rebuild=False):
    path = vault / DB
    path.parent.mkdir(exist_ok=True)
    if rebuild:
        path.unlink(missing_ok=True)
    gi = path.parent / ".gitignore"
    if not gi.exists():
        gi.write_text("*\n", encoding="utf-8")
    con = sqlite3.connect(str(path), timeout=60)
    con.row_factory = sqlite3.Row
    return con


def tier_of(rel):
    top = rel.parts[0]
    if top == "Meta":
        return "meta"
    if top == "02-Literature" and "_sources" in rel.parts:
        return "raw"
    if top == "01-Research-Projects":
        return "wiki" if wl._is_project_entry(rel) else "project"
    return "wiki" if top in WIKI_DIRS else "legacy"


def notes(vault):
    for root, dirs, files in os.walk(str(vault)):
        top = Path(root) == vault
        dirs[:] = sorted(d for d in dirs if not (d.startswith((".", "_erc")) or d in SKIP_DIRS
                                                  or (top and d in TOP_SKIP)))
        if "manifest.csv" in files and Path(root).relative_to(vault).parts[:1] == ("11-Archive",):
            dirs[:] = []  # superseded files moved by cleanup --archive; finished projects stay searchable
            continue
        for f in sorted(files):
            p = Path(root) / f
            rel = p.relative_to(vault)
            if ((f.lower().endswith(".md") and not wl._is_paper_version(rel)
                    and not (top and f.lower() in ("claude.md", "claude.local.md", "agents.md", "gemini.md"))) or _is_ledger(rel)):
                yield rel, p


def ledger_md(rel, raw):
    """A JSON ledger as markdown: one "## id" section per entry, "field: value" lines (hashes dropped)."""
    try:
        entries = json.loads(raw).get("entries", {})
    except (ValueError, AttributeError):
        entries = {}
    base = LEDGER_NAMES.get(rel.name, rel.name)
    title = "%s (%s)" % (base, rel.parts[1]) if len(rel.parts) == 3 and rel.parts[0] == "01-Research-Projects" else base
    out = ["---", "title: " + title, "type: ledger", "---"]
    for k, e in entries.items():
        out += ["", "## " + k] + ["%s: %s" % (f, v) for f, v in (e.items() if isinstance(e, dict) else [])
                                  if v not in (None, "", []) and not f.endswith("sha256")]
    return "\n".join(out)


def make_chunks(lines, start):
    """Heading-level sections, long ones cut at blank lines -> (heading_path, l1, l2, text), 1-based lines."""
    sections, stack, heading, a, fenced = [], [], "(top)", start, False
    for i in range(start, len(lines)):
        fenced ^= lines[i].lstrip().startswith(FENCES)
        m = None if fenced else HEAD.match(lines[i])
        if m:
            sections.append((heading, a, i))
            stack = [s for s in stack if s[0] < len(m[1])] + [(len(m[1]), m[2].strip())]
            heading, a = " > ".join(t for _, t in stack), i
    sections.append((heading, a, len(lines)))
    out = []
    for heading, a, b in sections:
        s, size = a, 0
        for i in range(a, b):
            size += len(lines[i]) + 1
            if i == b - 1 or size >= 2 * CHUNK or (size >= CHUNK and not lines[i].strip()):
                seg = lines[s:i + 1]
                nz = [k for k, ln in enumerate(seg) if ln.strip()]
                if nz and tokenize("\n".join(ln for ln in seg if not HEAD.match(ln))):
                    out.append((heading, s + nz[0] + 1, s + nz[-1] + 1, "\n".join(seg[nz[0]:nz[-1] + 1])))
                s, size = i + 1, 0
    return out


def link_targets(text):
    text = wl.INLINE_CODE.sub("", wl.CODE_FENCE.sub("", text))
    names = (re.sub(r"\.md$", "", raw.strip().replace("\\", "/").split("/")[-1], flags=re.I).lower()
             for raw in wl.WIKILINK.findall(text))
    return set(names) - {""}


def drop_doc(con, doc_id):
    con.execute("DELETE FROM fts WHERE rowid IN (SELECT id FROM chunks WHERE doc_id = ?)", (doc_id,))
    for t, col in (("chunks", "doc_id"), ("links", "doc_id"), ("docs", "id")):
        con.execute("DELETE FROM %s WHERE %s = ?" % (t, col), (doc_id,))


def add_doc(con, rel, tier, stamp, text):
    fm = wl.parse_frontmatter(text)[0] or {}
    lines = text.lstrip("﻿").splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        start = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    stem, cite_key = rel.stem, str(fm.get("cite_key") or "").strip()
    title = str(fm.get("title") or "").strip() or stem
    year = re.search(r"\d{4}", str(fm.get("year", "")))
    kw_raw = " ".join([x for f in KEYWORD_FIELDS for x in as_list(fm.get(f))] + [cite_key, str(fm.get("year", ""))])
    keywords = " ".join(tokenize(kw_raw))
    # supersession: this page names its replacement (superseded_by / status), or names the pages it replaces
    by = [page_name(x) for x in as_list(fm.get("superseded_by"))]
    status = str(fm.get("status") or "").strip().lower()
    superseded = ", ".join(x for x in by if x) or (("status: " + status) if status in STALE_STATUS else None)
    doc_id = con.execute(
        "INSERT INTO docs(path, stamp, tier, type, cite_key, title, year, verification, stem, kw, superseded) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (rel.as_posix(), stamp, tier, str(fm.get("type") or "").strip().lower(), cite_key, title,
         int(year[0]) if year else None, str(fm.get("verification") or "").strip().lower(), stem.lower(),
         kw_raw.lower(), superseded)).lastrowid
    con.executemany("INSERT INTO supersedes VALUES(?,?)",
                    [(doc_id, t) for t in sorted({page_name(x).lower() for x in as_list(fm.get("supersedes"))} - {""})])
    fm_text = "\n".join(str(fm[k]) for k in BODY_FIELDS if fm.get(k))
    for heading, l1, l2, body in ([("(frontmatter)", 1, max(start, 1), fm_text)] if fm_text else []) + make_chunks(lines, start):
        cid = con.execute("INSERT INTO chunks(doc_id, heading, l1, l2, text, modalities) VALUES(?,?,?,?,?,?)",
                          (doc_id, heading, l1, l2, body, detect_modalities(body))).lastrowid
        con.execute("INSERT INTO fts(rowid, title, keywords, body) VALUES(?,?,?,?)",
                    (cid, " ".join(tokenize(title + " " + heading)), keywords, " ".join(tokenize(body))))
    con.executemany("INSERT INTO links VALUES(?,?)",
                    [(doc_id, t) for t in sorted(link_targets("\n".join(lines[start:])))])


def page_name(v):
    """[[Page|alias]] / [[Page#h]] / Page.md -> Page (a note stem)."""
    s = re.sub(r"^\[\[|\]\]$", "", str(v or "").strip()).split("|")[0].split("#")[0].strip()
    return Path(s).stem if s.lower().endswith(".md") else s


def update_index(vault, rebuild=False):
    """Bring the index up to date (a file is re-read only when its size/mtime/tier changed)."""
    con = connect(vault, rebuild)
    con.execute("BEGIN IMMEDIATE")  # one writer at a time: concurrent searches queue instead of colliding
    if con.execute("PRAGMA user_version").fetchone()[0] != VERSION:
        for t in ("fts", "links", "supersedes", "chunks", "docs"):
            con.execute("DROP TABLE IF EXISTS " + t)
        for stmt in filter(str.strip, SCHEMA.split(";")):
            con.execute(stmt)
        con.execute("PRAGMA user_version = %d" % VERSION)
    known = {r["path"]: (r["id"], r["stamp"]) for r in con.execute("SELECT id, path, stamp FROM docs")}
    keep, changed = set(), 0
    for rel, p in notes(vault):
        key, tier, st = rel.as_posix(), tier_of(rel), p.stat()
        stamp = "%d:%d:%s" % (st.st_size, st.st_mtime_ns, tier)
        keep.add(key)
        if key in known and known[key][1] == stamp:
            continue
        if key in known:
            drop_doc(con, known[key][0])
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        add_doc(con, rel, tier, stamp, ledger_md(rel, text) if rel.suffix == ".json" else text)
        changed += 1
    gone = [v[0] for k, v in known.items() if k not in keep]
    for doc_id in gone:
        drop_doc(con, doc_id)
    con.commit()
    return con, changed, len(keep) - changed, len(gone)


# ---------------------------------------------------------------- query
def load_aliases(vault):
    """Synonym groups from Meta/aliases.csv; rows sharing a term are merged (transitive)."""
    p, groups = vault / "Meta" / "aliases.csv", []
    for row in (csv.reader(p.open(encoding="utf-8-sig", newline="")) if p.exists() else []):
        pair = {x.strip().lower() for x in row[:2] if x.strip()}
        if len(pair) == 2 and pair != {"canonical", "alias"}:
            hit = [g for g in groups if g & pair]
            groups = [g for g in groups if g not in hit] + [pair.union(*hit)]
    return groups


def term_in(term, text):
    if CJK_RE.search(term):
        return term in text
    return re.search(r"(?<![0-9a-z])%s(?![0-9a-z])" % re.escape(term), text) is not None


def phrase(s):
    toks = tokenize(s)
    if len(toks) <= 6:
        return '"%s"' % " ".join(toks) if toks else None
    return "(" + " OR ".join('"%s"' % t for t in dict.fromkeys(toks)) + ")"


def build_match(q, alias_groups, mode):
    """FTS5 MATCH expression, the query-term groups (alternative spellings each) and the aliases that were added."""
    qlow = q.lower()
    words = [w.lower() for w in WORD.findall(re.sub(r'"[^"]*"', " ", q))]
    units = [s.strip().lower() for s in re.findall(r'"([^"]+)"', q)]
    units += [w for w in words if CJK_RE.fullmatch(w) or (len(w) > 1 and w not in STOP)] or words
    groups, added = [[u] for u in dict.fromkeys(units)], []
    for g in alias_groups:
        if any(len(t) > 1 and term_in(t, qlow) for t in g):
            groups = [x for x in groups if not (len(x) == 1 and x[0] in g)] + [sorted(g)]
            added += [t for t in sorted(g) if not term_in(t, qlow)]
    clauses = [c for c in ("(" + " OR ".join(filter(None, map(phrase, g))) + ")" for g in groups) if c != "()"]
    return (" AND " if mode == "all" else " OR ").join(clauses), groups, added


def filters(a):
    tiers = TIERS if a.scope == "all" else [t.strip() for t in a.scope.split(",")]
    if any(t not in TIERS for t in tiers):
        raise SystemExit("bad --scope %r (use %s or all)" % (a.scope, "|".join(TIERS)))
    where, args = ["d.tier IN (%s)" % ",".join("?" * len(tiers))], list(tiers)
    if a.type:
        types = [t.strip().lower() for t in a.type.split(",")]
        where.append("d.type IN (%s)" % ",".join("?" * len(types)))
        args += types
    if a.year:
        m = re.fullmatch(r"(\d{4})?(-(\d{4})?)?", a.year.strip())
        if not m or not (m[1] or m[3]):
            raise SystemExit("bad --year %r (use 2020 or 2015-2020)" % a.year)
        lo, hi = m[1], (m[3] if m[2] else m[1])
        for col, v in (("d.year >= ?", lo), ("d.year <= ?", hi)):
            if v:
                where.append(col)
                args.append(int(v))
    if a.cite_key:
        where.append("d.cite_key = ?")
        args.append(a.cite_key)
    mod = getattr(a, "modality", None)
    if mod:
        if mod not in MODALITIES:
            raise SystemExit("bad --modality %r (use %s)" % (mod, "|".join(MODALITIES)))
        where.append("instr(',' || COALESCE(c.modalities, '') || ',', ',' || ? || ',') > 0")
        args.append(mod)
    return " AND ".join(where), args


def snippet(text, terms):
    flat = re.sub(r"\s+", " ", text).strip()
    pos = min((i for i in (flat.lower().find(t) for t in terms) if i >= 0), default=-1)
    if pos < 0:
        return flat[:180]
    a = max(0, pos - 70)
    return ("…" if a else "") + flat[a:a + 190] + ("…" if a + 190 < len(flat) else "")


def hit(r, groups, score=0.0, origin=None):
    """One result. coverage = share of the query terms (any spelling) found in title/heading/keywords/chunk."""
    hay = " ".join((r["title"], r["heading"], r["kw"] or "", r["text"])).lower()
    terms = [t for g in groups for t in g]
    return {"coverage": round(sum(any(term_in(t, hay) for t in g) for g in groups) / max(len(groups), 1), 2), **{"stem": r["stem"], "superseded": r["superseded"], "_text": r["text"], "cite_key": r["cite_key"], "title": r["title"], "path": r["path"], "heading_path": r["heading"],
            "line_start": r["l1"], "line_end": r["l2"], "score": round(score, 3), "tier": r["tier"],
            "type": r["type"], "year": r["year"], "verification": r["verification"],
            "modalities": [m for m in (r["modalities"] or "").split(",") if m],
            "via": "link" if origin else "match", "via_path": origin, "snippet": snippet(r["text"], terms)}}


NEIGHBOURS = ("SELECT d2.id FROM links l JOIN docs d2 ON d2.stem = l.target WHERE l.doc_id = ?1 "
              "UNION SELECT l.doc_id FROM links l JOIN docs d1 ON d1.stem = l.target WHERE d1.id = ?1")


def expand_links(con, hits, hops, where, args, groups):
    """Wikilink neighbours (in or out, up to hops) of the hits that pass the same filters."""
    paths = sorted({h["path"] for h in hits})
    seen = {r["id"]: r["path"] for r in con.execute(
        "SELECT id, path FROM docs WHERE path IN (%s)" % ",".join("?" * len(paths)), paths)}
    frontier, out = dict(seen), []
    for _ in range(hops):
        nxt = {}
        for did, origin in frontier.items():
            nxt.update({r[0]: origin for r in con.execute(NEIGHBOURS, (did,)) if r[0] not in seen})
        seen.update(nxt)
        for did, origin in nxt.items():
            r = con.execute("SELECT %s FROM chunks c JOIN docs d ON d.id = c.doc_id WHERE d.id = ? AND %s "
                            "ORDER BY c.id LIMIT 1" % (COLS, where), [did] + args).fetchone()
            out += [hit(r, groups, origin=origin)] if r else []
        frontier = nxt
    return out


def stale_reason(h, replaced, today):
    """Why a hit should rank below current evidence, or None: its page is superseded, or every [source: ...] fact
    line in the chunk is retracted or past valid_to."""
    if h["superseded"]:
        return "page superseded (%s)" % h["superseded"]
    if h["stem"] in replaced:
        return "page superseded by " + ", ".join(sorted(replaced[h["stem"]]))
    tags = wl.SOURCE_TAG_ANY.findall(h["_text"])
    if tags and all(re.search(r"retracted:\s*\d{4}-\d{2}-\d{2}", t) or
                    any(d < today for d in re.findall(r"valid_to:\s*(\d{4}-\d{2}-\d{2})", t)) for t in tags):
        return "fact lines retracted or past valid_to"
    return None


def demote_stale(con, hits):
    """Freshness rerank: keep BM25 order, but move stale hits after current ones and label them."""
    replaced = {}
    for r in con.execute("SELECT s.target, d.stem FROM supersedes s JOIN docs d ON d.id = s.doc_id"):
        replaced.setdefault(r[0], set()).add(r[1])
    today = datetime.date.today().isoformat()
    for h in hits:
        why = stale_reason(h, replaced, today)
        if why:
            h["stale"] = why
        for k in ("superseded", "_text"):
            h.pop(k, None)
    return [h for h in hits if "stale" not in h] + [h for h in hits if "stale" in h]


def find(vault, a):
    con = update_index(vault)[0]
    q = " ".join(a.query).strip()
    match, groups, added = build_match(q, load_aliases(vault), a.mode)
    where, args = filters(a)
    hits, per_doc = [], Counter()
    if match:
        sql = ("SELECT %s, bm25(fts, 5.0, 4.0, 1.0) AS s FROM fts%s WHERE fts MATCH ? AND %s ORDER BY s LIMIT ?"
               % (COLS, JOIN, where))
        for r in con.execute(sql, [match] + args + [a.limit * 10]):
            if per_doc[r["path"]] >= 2 or (r["path"] not in per_doc and len(per_doc) >= a.limit):
                continue  # at most 2 chunks per document, at most --limit documents
            per_doc[r["path"]] += 1
            hits.append(hit(r, groups, -r["s"]))
        hits = demote_stale(con, hits)
        if hits and a.expand_links:
            hits += demote_stale(con, expand_links(con, hits, a.expand_links, where, args, groups)[:a.limit])
    res = {"query": q, "mode": a.mode, "scope": a.scope, "expanded": added, "total": len(hits), "hits": hits}
    if not hits:
        res["note"] = "no match"
    elif max(h["coverage"] for h in hits if h["via"] == "match") < 0.5:
        res["note"] = "weak match: no hit contains half of the query terms; treat as no evidence unless the page itself confirms"
    return res


def orient(vault, a):
    """Pre-query orientation map: matched alias groups, MOC hubs, and candidate sources sorted chronologically."""
    con = update_index(vault)[0]
    q = " ".join(a.query).strip()
    qlow = q.lower()
    alias_groups = load_aliases(vault)
    matched_aliases = []
    for g in alias_groups:
        if any(len(t) > 1 and term_in(t, qlow) for t in g):
            matched_aliases.append({"group": sorted(g), "added": [t for t in sorted(g) if not term_in(t, qlow)]})
    mocs = [{"path": r["path"], "title": r["title"]}
            for r in con.execute("SELECT path, title FROM docs WHERE path LIKE '04-MOC/%' ORDER BY path")]
    ns = argparse.Namespace(query=a.query, scope=a.scope, type=None, year=None, cite_key=None,
                            limit=a.limit, mode="any", expand_links=1)
    res = find(vault, ns)
    seen = {}
    for h in res["hits"]:
        p = h["path"]
        if p not in seen or h["coverage"] > seen[p]["coverage"]:
            seen[p] = {
                "year": h["year"], "cite_key": h["cite_key"], "path": p, "title": h["title"],
                "type": h["type"], "verification": h["verification"], "coverage": h["coverage"],
                "via": h["via"],
            }
    timeline = sorted(seen.values(), key=lambda x: (x["year"] if x["year"] is not None else 9999, x["path"]))
    out = {"query": q, "scope": a.scope, "matched_aliases": matched_aliases, "mocs": mocs,
           "timeline": timeline, "total_sources": len(timeline)}
    if "note" in res:
        out["note"] = res["note"]
    return out


def check_cites(vault, file_path):
    """Verify every [source: <id> ...] tag and [@cite_key] in FILE resolves to a known vault source."""
    con = update_index(vault)[0]
    known = set()
    for r in con.execute("SELECT cite_key, stem FROM docs WHERE tier = 'wiki'"):
        if r["cite_key"]:
            known.add(r["cite_key"].lower())
        if r["stem"]:
            known.add(r["stem"].lower())
    cmap = vault / "Meta" / "citation-map.json"
    if cmap.exists():
        try:
            data = json.loads(cmap.read_text(encoding="utf-8-sig", errors="replace"))
            entries = data.get("entries", data) if isinstance(data, dict) else {}
            if isinstance(entries, dict):
                known.update(k.lower() for k in entries.keys())
        except ValueError:
            pass
    reg = vault / "Meta" / "source-registry.md"
    if reg.exists():
        for m in re.finditer(r"\b([A-Za-z0-9][A-Za-z0-9._-]{2,})\b", reg.read_text(encoding="utf-8-sig", errors="replace")):
            tok = m.group(1).lower()
            known.add(tok)
            if "." in tok:
                known.add(tok.rsplit(".", 1)[0])
    text = Path(file_path).read_text(encoding="utf-8-sig", errors="replace")
    cited, malformed = [], []
    in_fence = False
    for lno, raw_ln in enumerate(text.splitlines(), 1):
        if raw_ln.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        clean = wl.INLINE_CODE.sub("", raw_ln)
        if wl.SOURCE_TAG_START.search(clean):
            good, bad = wl.parse_source_tags(clean)
            for b in bad:
                malformed.append({"line": lno, "snippet": b[:80]})
            for t in good:
                cited.append(t["source"])
        for m in re.finditer(r"\[@([A-Za-z0-9][A-Za-z0-9._-]*)", clean):
            cited.append(m.group(1))
    uniq = list(dict.fromkeys(cited))
    valid = [c for c in uniq if c.lower() in known]
    unknown = [c for c in uniq if c.lower() not in known]
    return {"file": str(file_path), "cited": uniq, "valid": valid, "unknown": unknown,
            "malformed_tags": malformed, "ok": not unknown and not malformed}


def log_search(vault, a, res, latency_ms=None):
    """Opt-in (ERC_SEARCH_LOG=1): one line per query in .erc-index/search-log.jsonl; paths only, never text. Never raises."""
    if os.environ.get("ERC_SEARCH_LOG") != "1":
        return
    try:
        top_cov = max((float(h.get("coverage")) for h in res.get("hits", []) if h.get("coverage") is not None), default=0.0)
        rec = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "query": res["query"], "scope": a.scope,
               "engine": res.get("engine", getattr(a, "engine", "fts")), "hits": res["total"],
               "top_coverage": round(top_cov, 3),
               "top": list(dict.fromkeys(h["path"] for h in res["hits"]))[:5]}
        if latency_ms is not None:
            rec["latency_ms"] = round(latency_ms, 2)
        d = vault / ".erc-index"
        d.mkdir(exist_ok=True)
        with open(d / "search-log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except (OSError, KeyError, TypeError, ValueError):
        pass


def eval_draft(vault, a):
    """Draft QRELS from the search log: one case per distinct query, needs_review, zero-hit queries as traps."""
    log = vault / ".erc-index" / "search-log.jsonl"
    recs = []
    for ln in (log.read_text(encoding="utf-8", errors="replace").splitlines() if log.is_file() else []):
        try:
            recs.append(json.loads(ln))
        except ValueError:
            pass
    by_q = {}
    for r in recs:
        by_q.setdefault(r.get("query", ""), []).append(r)
    cases = []
    for q, rs in by_q.items():
        if not q or len(rs) < a.min_hits:
            continue
        firsts = Counter(Path(r["top"][0]).stem for r in rs if r.get("top"))
        c = {"q": q, "expect": [firsts.most_common(1)[0][0]] if firsts else [], "needs_review": True}
        if rs[-1].get("scope") not in (None, "wiki"):
            c["scope"] = rs[-1]["scope"]
        cases.append(c)
    return cases


def ndcg(rel, n, k):
    """Binary-relevance NDCG@k; the ideal ranking puts min(n, k) relevant documents first."""
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(n, k) + 1))
    return sum(1 / math.log2(i + 1) for i, r in enumerate(rel[:k], 1) if r) / ideal if ideal else 0.0


def evaluate(vault, a):
    """Retrieval benchmark: QRELS is a JSON list of {"q": question, "expect": [cite_key or file stem, ...], "scope"?, "trap"?, "category"?}.
    A positive question counts as found at k when any expected source is among the first k documents returned.
    A trap/no-answer question ("expect": [] or "trap": true) counts as refused when hits is empty or note starts with 'weak match'.
    A hop question ("hop": true) shares no content word with its expected page, so only a wikilink step can reach it;
    it is scored apart, with and without --expand-links 1, and left out of the main recall."""
    cases = json.loads(Path(a.qrels).read_text(encoding="utf-8-sig"))
    ks = sorted({int(k) for k in a.k.split(",")})
    rows, traps, hops = [], [], []

    def rank_of(c, expand):
        ns = argparse.Namespace(query=[c["q"]], scope=c.get("scope", a.scope), type=None, year=None, cite_key=None,
                                limit=ks[-1], mode="any", expand_links=expand)
        res = find(vault, ns)
        want = {str(x).lower() for x in c.get("expect", [])}
        docs = list(dict.fromkeys((h["cite_key"].lower(), Path(h["path"]).stem.lower()) for h in res["hits"]))
        return res, next((i for i, d in enumerate(docs, 1) if want & set(d)), None), [bool(want & set(d)) for d in docs]

    for c in cases:
        if c.get("hop") and c.get("expect"):
            hops.append({"q": c["q"], "plain": rank_of(c, 0)[1], "expand1": rank_of(c, 1)[1]})
            continue
        res, rank, rel = rank_of(c, 0)
        is_trap = bool(c.get("trap")) or len(c.get("expect", [])) == 0
        if is_trap:
            refused = (not res["hits"]) or res.get("note", "").startswith("weak match")
            traps.append({"q": c["q"], "refused": refused})
            continue
        rows.append({"q": c["q"], "rank": rank, "rel": rel, "n": len(c["expect"]), "cat": c.get("category")})
    n = max(len(rows), 1)
    out = {"cases": len(rows),
           "recall": {"@%d" % k: round(sum(1 for r in rows if r["rank"] and r["rank"] <= k) / n, 3) for k in ks},
           "mrr": round(sum(1.0 / r["rank"] for r in rows if r["rank"]) / n, 3),
           "ndcg": {"@%d" % k: round(sum(ndcg(r["rel"], r["n"], k) for r in rows) / n, 3) for k in ks},
           "misses": [r["q"] for r in rows if not r["rank"]]}
    cats = sorted({r["cat"] for r in rows if r["cat"]})
    if cats:
        out["by_category"] = {}
        for ct in cats:
            rs = [r for r in rows if r["cat"] == ct]
            out["by_category"][ct] = {
                "cases": len(rs),
                "recall": {"@%d" % k: round(sum(1 for r in rs if r["rank"] and r["rank"] <= k) / len(rs), 3) for k in ks},
                "mrr": round(sum(1.0 / r["rank"] for r in rs if r["rank"]) / len(rs), 3)}
    if traps:
        ref = sum(1 for t in traps if t["refused"])
        out["trap_cases"] = len(traps)
        out["trap_refused"] = ref
        out["trap_refusal_rate"] = round(ref / len(traps), 3)
        out["trap_leaks"] = [t["q"] for t in traps if not t["refused"]]
    if hops:
        # with expansion the hit list holds up to 2x --limit documents, so "found" means anywhere in it
        out["hop_cases"] = len(hops)
        out["hop_recall_plain"] = {"@%d" % k: round(sum(1 for h in hops if h["plain"] and h["plain"] <= k) / len(hops), 3) for k in ks}
        out["hop_found_expand1"] = round(sum(1 for h in hops if h["expand1"]) / len(hops), 3)
        out["hop_misses_expand1"] = [h["q"] for h in hops if not h["expand1"]]
    return out


def stats(vault):
    con = update_index(vault)[0]
    count = lambda sql: {r[0] or "(none)": r[1] for r in con.execute(sql)}
    print(json.dumps({
        "docs": con.execute("SELECT COUNT(*) FROM docs").fetchone()[0],
        "chunks": con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
        "by_tier": count("SELECT tier, COUNT(*) FROM docs GROUP BY tier"),
        "by_type": count("SELECT type, COUNT(*) FROM docs GROUP BY type")}, ensure_ascii=False, indent=2))

# ------------------------------------------------------------------ optional cognee engine (local only)
COGNEE_DIR = ".erc-index/cognee"
COGNEE_DATASET = "erc_vault"
COGNEE_TIERS = ("wiki", "meta")  # never raw (Tier 0 _sources), legacy notes or project drafts
COGNEE_PIECE = 400  # characters per record: stays under the local embedder's 512-token input cap
COGNEE_LOCAL = {"GRAPH_EXTRACTOR": "gliner_demo", "EMBEDDING_PROVIDER": "fastembed",
                "EMBEDDING_MODEL": "perplexity-ai/pplx-embed-v1-0.6b", "TELEMETRY_DISABLED": "1",
                "RUNTIME__DLTHUB_TELEMETRY": "false"}
REMOTE_ENV = re.compile(r"(API_KEY|AUTH_TOKEN|_ENDPOINT|_URL|_HOST|_PASSWORD|_USERNAME|_TRANSPORT)$", re.I)
ANCHOR = re.compile(r"\u27e6erc:(.+?)#L(\d+)-L(\d+)\u27e7")
VENV_PY = Path.home() / ".erc" / "cognee-venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
COGNEE_HINT = ('cognee 未安装（可选，默认引擎 fts 不受影响）。一次性安装，Python 固定 3.14，PyTorch 只装一个：\n'
               '  uv venv ~/.erc/cognee-venv --python 3.14\n'
               '  有 NVIDIA GPU（nvidia-smi 可用）：先装 GPU 版，再装 cognee（不要装 CPU 版）\n'
               '    uv pip install --python <venv> "torch" --index-url https://download.pytorch.org/whl/cu130\n'
               '  uv pip install --python <venv> "cognee[gliner]" --index-strategy unsafe-best-match\n'
               '  无 GPU：直接装 cognee[gliner]（会带 CPU 版 torch）。\n'
               '或设 ERC_COGNEE_PYTHON 指向已装 cognee 的 Python。')


def cognee_python():
    """'' when cognee imports here, else the interpreter to re-run in, else None."""
    try:
        import importlib.util
        if importlib.util.find_spec("cognee"):
            return ""
    except (ImportError, ValueError):
        pass
    p = os.environ.get("ERC_COGNEE_PYTHON") or str(VENV_PY)
    return p if os.path.isfile(p) and not os.environ.get("ERC_COGNEE_CHILD") else None


def cognee_scrub(vault):
    """Force local mode before cognee is imported: no remote keys or endpoints, our own empty .env, no telemetry."""
    root = Path(vault) / COGNEE_DIR
    root.mkdir(parents=True, exist_ok=True)
    envf = root / "local.env"
    envf.write_text("", encoding="utf-8")
    removed = sorted(k for k in os.environ if REMOTE_ENV.search(k) and not k.upper().startswith(("HF_", "HUGGINGFACE")))
    for k in removed:
        os.environ.pop(k, None)
    os.environ.update(COGNEE_LOCAL, COGNEE_ENV_FILE=str(envf))
    os.environ.setdefault("GLINER_INFERENCE_THREADS", "1")  # one batch at a time: concurrent CUDA batches segfaulted
    return root, removed


def cognee_open(vault):
    root, removed = cognee_scrub(vault)
    import cognee
    cognee.config.system_root_directory(str(root / "system"))
    cognee.config.data_root_directory(str(root / "data"))
    return cognee, root, removed


def cognee_records(vault, tiers):
    """(records, stamps): anchored pieces of the indexed chunks; each record maps back to path#Lx-Ly."""
    con = update_index(vault)[0]
    bad = [t for t in tiers if t not in COGNEE_TIERS]
    if bad:
        raise SystemExit("cognee 只索引 %s；不允许：%s" % ("/".join(COGNEE_TIERS), ", ".join(bad)))
    q = ("SELECT d.path, d.stamp, d.title, c.heading, c.l1, c.text FROM chunks c JOIN docs d ON d.id = c.doc_id "
         "WHERE d.tier IN (%s) AND d.path NOT IN (%s) ORDER BY d.path, c.l1"
         % (",".join("?" * len(tiers)), ",".join("?" * len(LEDGERS))))
    recs, stamps = [], {}
    for path, stamp, title, heading, l1, text in con.execute(q, list(tiers) + list(LEDGERS)):
        stamps[path] = stamp
        buf, a = "", l1
        for i, line in enumerate(text.split("\n")):
            for k in range(0, max(len(line), 1), COGNEE_PIECE):
                part = line[k:k + COGNEE_PIECE]
                if buf and len(buf) + len(part) > COGNEE_PIECE:
                    recs.append("\u27e6erc:%s#L%d-L%d\u27e7 %s \u203a %s\n%s" % (path, a, l1 + i, title, heading, buf.strip()))
                    buf, a = "", l1 + i
                buf += part + "\n"
        if buf.strip():
            recs.append("\u27e6erc:%s#L%d-L%d\u27e7 %s \u203a %s\n%s" % (path, a, l1 + text.count("\n"), title, heading, buf.strip()))
    return recs, stamps


def cognee_index(vault, tiers):
    import asyncio
    import shutil
    recs, stamps = cognee_records(vault, tiers)
    cognee, root, removed = cognee_open(vault)
    for sub in ("system", "data"):  # full rebuild of our own derived store
        if (root / sub).is_dir():
            shutil.rmtree(root / sub)

    docs = {}
    for r in recs:  # one data item per note: a pipeline run per record is ~100x slower
        docs.setdefault(ANCHOR.search(r)[1], []).append(" ".join(r.split()))
    items = ["\n\n".join(v) for v in docs.values()]

    async def run():
        await cognee.remember(items, dataset_name=COGNEE_DATASET, chunk_size=512, self_improvement=False)
        sys.stderr.write("cognee-index: %d notes, %d records\n" % (len(items), len(recs)))
    asyncio.run(run())
    man = {"built": __import__("datetime").datetime.now().isoformat(timespec="seconds"), "tiers": list(tiers),
           "records": len(recs), "docs": len(stamps), "stamps": stamps,
           "cognee": getattr(cognee, "__version__", "?"), "removed_env": removed}
    (root / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return {k: v for k, v in man.items() if k != "stamps"}


def cognee_stale(vault, man):
    con = update_index(vault)[0]
    tiers = man.get("tiers", ["wiki"])
    now = {r[0]: r[1] for r in con.execute("SELECT path, stamp FROM docs WHERE tier IN (%s)" % ",".join("?" * len(tiers)), tiers)
           if r[0] not in LEDGERS}
    old = man.get("stamps", {})
    return sorted(p for p in set(now) | set(old) if now.get(p) != old.get(p))


def anchors_of(results):
    blob = json.dumps(results, default=lambda o: getattr(o, "__dict__", str(o)), ensure_ascii=False)
    seen, out = set(), []
    for m in ANCHOR.finditer(json.loads(json.dumps(blob))):
        key = (m[1], int(m[2]), int(m[3]))
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def file_lines(vault, path, l1, l2):
    try:
        with open(os.path.join(str(vault), path), encoding="utf-8-sig", errors="replace") as fh:
            return fh.read().splitlines()[max(l1 - 1, 0):l2]
    except OSError:
        return []


def cognee_find(vault, a):
    import asyncio
    root = Path(vault) / COGNEE_DIR
    if not (root / "manifest.json").is_file():
        raise SystemExit("还没有 cognee 索引：先运行 kb_search.py cognee-index")
    man = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    cognee, _, _ = cognee_open(vault)
    from cognee import SearchType
    q = " ".join(a.query).strip()
    res = asyncio.run(cognee.recall(q, query_type=SearchType.CHUNKS, datasets=[COGNEE_DATASET],
                                    top_k=a.limit * 3, auto_route=False))
    con = update_index(vault)[0]
    hits = []
    for path, l1, l2 in anchors_of(res)[:a.limit]:
        d = con.execute("SELECT tier, type, cite_key, title, year, verification FROM docs WHERE path = ?", (path,)).fetchone()
        flat = re.sub(r"\s+", " ", " ".join(file_lines(vault, path, l1, l2))).strip()
        hits.append({"cite_key": d["cite_key"] if d else None, "title": d["title"] if d else None, "path": path,
                     "line_start": l1, "line_end": l2, "tier": d["tier"] if d else None,
                     "verification": d["verification"] if d else None, "via": "cognee", "snippet": flat[:190]})
    out = {"query": q, "engine": "cognee", "total": len(hits), "hits": hits}
    stale = cognee_stale(vault, man)
    if stale:
        out["stale"] = {"files": len(stale), "note": "图索引落后于笔记，运行 kb_search.py cognee-index 重建", "sample": stale[:5]}
    if not hits:
        out["note"] = "no match"
    return out


SECTIONS = {
    "background": {"scope": "wiki", "expand_links": 0, "modality": None, "chronological": True,
                   "hint": "按时间线核对制度/政策演变，带 stale 标记的旧口径不可当现行规定。"},
    "literature": {"scope": "wiki", "expand_links": 1, "modality": None, "chronological": False,
                   "hint": "已沿双链扩展 1 跳以暴露争论簇与对立观点；引用前核对定位锚点。"},
    "theory":     {"scope": "wiki", "expand_links": 1, "modality": "equation", "chronological": False,
                   "prefer_dir": "06-Theories/",
                   "hint": "优先命中含方程与理论机制块；正文留关键推导，逐步求导放附录。"},
    "empirical":  {"scope": "wiki,meta", "expand_links": 0, "modality": "table", "chronological": False,
                   "prefer_dir": "07-Methods/",
                   "hint": "联合方法页与规格账本（spec-ledger）；确保设定编号与识别假设一致。"},
    "results":    {"scope": "meta,wiki", "expand_links": 0, "modality": "table", "chronological": False,
                   "hint": "联合结果/规格账本（{{res:id}}）与已有文献定量表，便于经济量级横向对比。"},
    "rebuttal":   {"scope": "meta,wiki", "expand_links": 1, "modality": None, "chronological": False,
                   "hint": "先查规格账本中已跑但未进主表的稳健性与库内文献依据，再决定是否补跑回归。"},
}


def _section_hits(vault, a, sec_name):
    """Run section-aware Agentic RAG routing over FTS5 (modality-prioritized with graceful fallback)."""
    spec = SECTIONS[sec_name]
    base_ns = lambda mod, lim: argparse.Namespace(
        query=a.query, scope=spec["scope"], type=None, year=None, cite_key=None,
        limit=lim, mode="any", expand_links=spec["expand_links"], modality=mod)
    hits, added = [], []
    seen = set()
    if spec["modality"]:
        r_mod = find(vault, base_ns(spec["modality"], a.limit))
        added = r_mod.get("expanded") or []
        for h in r_mod["hits"]:
            k = (h["path"], h["line_start"], h["line_end"])
            if k not in seen:
                seen.add(k)
                hits.append(h)
    if len(hits) < a.limit:
        r_all = find(vault, base_ns(None, a.limit))
        if not added:
            added = r_all.get("expanded") or []
        for h in r_all["hits"]:
            k = (h["path"], h["line_start"], h["line_end"])
            if k not in seen:
                seen.add(k)
                hits.append(h)
    pref = spec.get("prefer_dir")
    if pref:
        hits.sort(key=lambda h: (1 if "stale" in h else 0, 0 if h["path"].startswith(pref) else 1))
    if spec.get("chronological"):
        hits.sort(key=lambda h: (1 if "stale" in h else 0, h["year"] is None, h["year"] or 9999))
    hits = hits[:a.limit]
    return {"hits": hits, "expanded": added, "scope": spec["scope"], "hint": spec["hint"]}


def rrf_fuse(fts_hits, sem_hits, k=60, limit=8):
    """Reciprocal Rank Fusion over BM25 (fts) and semantic (cognee) hit lists. Pure stdlib."""
    scores, items, sources = {}, {}, {}
    for src_name, hits in (("fts", fts_hits), ("cognee", sem_hits)):
        for rank, h in enumerate(hits, 1):
            key = (h.get("path"), h.get("line_start"), h.get("line_end"))
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
            if key not in items:
                items[key] = dict(h)
            sources.setdefault(key, set()).add(src_name)
    ranked = sorted(scores.keys(), key=lambda x: -scores[x])[:limit]
    out = []
    for key in ranked:
        it = items[key]
        it["rrf_score"] = round(scores[key], 6)
        it["via"] = "hybrid" if len(sources[key]) > 1 else next(iter(sources[key]))
        out.append(it)
    return out


def hybrid_find(vault, a):
    """BM25 + optional cognee fused via RRF; degrades cleanly to fts when cognee index/env is absent."""
    fts_res = find(vault, a)
    root = Path(vault) / COGNEE_DIR
    if not (root / "manifest.json").is_file() or cognee_python() not in ("",):
        return dict(fts_res, engine="hybrid", fallback="fts",
                    note="cognee 索引或环境不可用，已自动退回纯 BM25（fts）")
    try:
        sem_res = cognee_find(vault, a)
    except (SystemExit, Exception):
        return dict(fts_res, engine="hybrid", fallback="fts",
                    note="cognee 检索失败，已自动退回纯 BM25（fts）")
    fused = rrf_fuse(fts_res.get("hits", []), sem_res.get("hits", []), limit=a.limit)
    return {"query": fts_res["query"], "engine": "hybrid", "total": len(fused), "hits": fused}


def context_pack(vault, a):
    """Evidence pack for a hand-off or paper section: source paths + line ranges + excerpts read from files."""
    sec = getattr(a, "section", None)
    if a.engine == "cognee":
        res = cognee_find(vault, a)
    elif a.engine == "hybrid":
        res = hybrid_find(vault, a)
    elif sec:
        res = _section_hits(vault, a, sec)
    else:
        res = find(vault, a)
    items = []
    for h in res["hits"]:
        lines = file_lines(vault, h["path"], h["line_start"], h["line_end"])
        text = "\n".join(lines).strip()
        it = {"path": h["path"], "lines": "L%d-L%d" % (h["line_start"], h["line_end"]),
              "ref": "%s#L%d-L%d" % (h["path"], h["line_start"], h["line_end"]),
              "heading": h.get("heading_path"), "cite_key": h.get("cite_key"),
              "tier": h.get("tier"), "year": h.get("year"), "modalities": h.get("modalities") or [],
              "coverage": h.get("coverage"), "verification": h.get("verification"),
              "excerpt": text[:800] + ("…" if len(text) > 800 else "")}
        if h.get("stale"):
            it["stale"] = h["stale"]
        items.append(it)
    matched = [h for h in res["hits"] if h.get("via", "match") == "match"]
    max_cov = max((h.get("coverage") or 0.0 for h in matched), default=0.0)
    if not items:
        ev_status = "missing"
    elif matched and max_cov < 0.5:
        ev_status = "weak"
    else:
        ev_status = "sufficient"
    out = {"task": " ".join(a.query).strip(), "engine": a.engine, "section": sec,
           "evidence_status": ev_status, "items": items,
           "note": "线索不是结论：引用前回到原文核对；交接时只传 ref（路径#行号），不传摘要。"}
    if res.get("hint"):
        out["section_hint"] = res["hint"]
    if res.get("expanded"):
        out["expanded"] = res["expanded"]
    if ev_status == "missing":
        out["note"] = "no match（missing）：知识库里没有相关证据，请换词重查 1 轮或标 ⟦问：…⟧，不要编造。"
    elif ev_status == "weak":
        out["note"] = "weak match（coverage < 0.5）：证据较弱，请核对原文或换词重查，不足则标 ⟦问：…⟧。"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("index", "search", "orient", "check-cites", "stats", "eval", "eval-draft", "context", "cognee-index"):
        p = sub.add_parser(name)
        p.add_argument("--vault", default=".")
        if name == "index":
            p.add_argument("--rebuild", action="store_true")
        if name in ("search", "context"):
            p.add_argument("--engine", choices=("fts", "cognee", "hybrid"), default="fts")
        if name == "cognee-index":
            p.add_argument("--scope", default="wiki", help="comma list of wiki,meta (never raw/legacy/project)")
        if name == "context":
            p.add_argument("query", nargs="+")
            p.add_argument("--scope", default="wiki")
            p.add_argument("--section", choices=tuple(SECTIONS), default=None,
                           help="paper section routing: background|literature|theory|empirical|results|rebuttal")
            p.add_argument("--limit", type=int, default=8)
            p.set_defaults(type=None, year=None, cite_key=None, mode="any", expand_links=0)
        if name == "search":
            p.add_argument("query", nargs="+")
            p.add_argument("--scope", default="wiki")
            p.add_argument("--type")
            p.add_argument("--year")
            p.add_argument("--cite-key", dest="cite_key")
            p.add_argument("--limit", type=int, default=10)
            p.add_argument("--mode", choices=("any", "all"), default="any")
            p.add_argument("--expand-links", dest="expand_links", type=int, default=0)
            p.add_argument("--modality", choices=MODALITIES, default=None, help="filter chunks containing table/equation/figure")
        if name == "orient":
            p.add_argument("query", nargs="+")
            p.add_argument("--scope", default="wiki")
            p.add_argument("--limit", type=int, default=12)
        if name == "check-cites":
            p.add_argument("file")
        if name == "eval":
            p.add_argument("qrels")
            p.add_argument("--k", default="5,10")
            p.add_argument("--scope", default="wiki")
        if name == "eval-draft":
            p.add_argument("--out")
            p.add_argument("--min-hits", dest="min_hits", type=int, default=1)
    a = ap.parse_args(argv)
    vault = Path(a.vault).resolve()
    if a.cmd == "cognee-index" or getattr(a, "engine", "fts") == "cognee":
        py = cognee_python()
        if py is None:
            sys.stderr.write(COGNEE_HINT + "\n")
            return 3
        if py:  # cognee lives in its own environment: re-run this command there
            import subprocess
            env = dict(os.environ, ERC_COGNEE_CHILD="1")
            return subprocess.run([py, os.path.abspath(__file__)] + list(argv if argv is not None else sys.argv[1:]),
                                  env=env).returncode
    try:
        if a.cmd == "cognee-index":
            print(json.dumps(cognee_index(vault, [t.strip() for t in a.scope.split(",") if t.strip()]), ensure_ascii=False, indent=2))
        elif a.cmd == "context":
            print(json.dumps(context_pack(vault, a), ensure_ascii=False, indent=2))
        elif a.cmd == "search":
            import time as _time
            t0 = _time.perf_counter()
            if a.engine == "cognee":
                res = cognee_find(vault, a)
            elif a.engine == "hybrid":
                res = hybrid_find(vault, a)
            else:
                res = find(vault, a)
            log_search(vault, a, res, latency_ms=(_time.perf_counter() - t0) * 1000.0)
            print(json.dumps(res, ensure_ascii=False, indent=2))
        elif a.cmd == "orient":
            print(json.dumps(orient(vault, a), ensure_ascii=False, indent=2))
        elif a.cmd == "check-cites":
            res = check_cites(vault, a.file)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res["ok"] else 1
        elif a.cmd == "eval":
            print(json.dumps(evaluate(vault, a), ensure_ascii=False, indent=2))
        elif a.cmd == "eval-draft":
            cases = eval_draft(vault, a)
            if not cases:
                sys.stderr.write("eval-draft: no search log (set ERC_SEARCH_LOG=1 and run some searches first)\n")
            elif a.out:
                Path(a.out).write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                print(json.dumps(cases, ensure_ascii=False, indent=2))
        elif a.cmd == "stats":
            stats(vault)
        else:
            con, new, same, gone = update_index(vault, a.rebuild)
            print("indexed %d, unchanged %d, removed %d | %d docs, %d chunks" % (
                new, same, gone, con.execute("SELECT COUNT(*) FROM docs").fetchone()[0],
                con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]))
    except sqlite3.OperationalError as e:
        sys.stderr.write("kb_search: SQLite error (%s); FTS5 is required\n" % e)
        return 2
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.exit(main())
