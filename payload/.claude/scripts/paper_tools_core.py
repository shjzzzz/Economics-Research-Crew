#!/usr/bin/env python3
"""Paper-writing support: citation table, results ledger, refinement decisions, checks, report.

Standard library only. Inspired by the idea (not the code) of PaperOrchestra: the writer may only
cite keys that exist in a verified citation table, and every number must trace to registered results.

  cite add --key K --title T [--authors "A; B"] [--year Y] [--doi D] [--venue V]
           [--type article|book|chinese|legal] [--doc-no NO --effective DATE] [--offline]
  cite from-note NOTE.md... [--offline] [--replace]
                                              bridge 02-Literature/*.md frontmatter into citation-map.json
  cite verify [--key K | --all] [--offline]   re-check unverified/mismatch entries against Crossref
  cite retraction [--key K]                   re-ask Crossref whether works with a DOI were retracted / reinstated /
                                              flagged since they were added; a retracted key is an error in cite check
                                              until the researcher confirms it with a note
  cite confirm --key K --note TEXT            the researcher confirms a source by hand (asks for permission)
  cite check DRAFT.md...                      unknown keys (error), unverified keys (warning), unused entries
  cite bib [-o refs.bib]                      BibTeX of the table
  cite ris [-o refs.ris] | cite csl [-o refs.json]   export for EndNote / Zotero / Word
  cite import FILE... [--format auto|ris|bibtex|csl] [--no-notes] [--attach] [--pdf-dir DIR] [--verify] [--replace] [--dry-run]
                                              import an EndNote/Zotero export (RIS, BibTeX, CSL-JSON): entries start
                                              unverified, literature notes are created, PDFs copied to _sources with --attach
  cite zotero [--user ID | --group ID | --base-url URL] [--collection KEY] [--limit N] [...]
                                              pull from the local Zotero API (default) or the Zotero web API (GET only;
                                              API key only from env ZOTERO_API_KEY); --query Q [--list] searches, --item KEY pulls one,
                                              --notes appends the item's Zotero notes to its literature note
  cite open KEY [--print]                     open the PDF kept in 02-Literature/_sources with the system viewer
  cite zotero-note KEY [--zotero-key K] [--user ID|--group ID] [--yes]
                                              write the literature note back as a NEW child note in Zotero (preview unless --yes;
                                              needs a write-enabled ZOTERO_API_KEY; never edits or deletes existing items)
  cite evidence DRAFT.md [--file E.json] [--strict]
                                              sentences whose citation carries a number, comparison or causal verb need a
                                              verbatim quote; checks each quote against its source text; advisory
  cite stance STANCE.csv [-o OUT.md]          align many papers claim by claim: who supports, opposes, finds conditions
                                              or nothing (columns topic,claim,key,stance,finding,design,condition,locator,source)
  cite list
  results register --id ID --value V [--label L --se S --n N --source FILE --script FILE --no-source-reason T --note T]
                   [--spec SPEC_ID]           --spec links the number to the specification it came from
  results import CSV --prefix P --source FILE [--script FILE] [--spec SPEC_ID] [--data FILE]... [--software S] [--seed N]
                                              register every cell as P.<row>.<col>, with its run recipe (output file,
                                              cell, input data SHA256, software, seed) so it can be verified later
  results verify (--id ID | --prefix P | --all) [--rerun [--yes]] [--rtol 1e-6] [--atol 0] [--timeout S] [--json]
                                              re-read each number from its output file (and check data SHA256); --rerun
                                              re-runs the scripts first (.do Stata via ERC_STATA/PATH, .R Rscript, .py);
                                              without --yes it only prints the commands. Status: reproduced (re-run) |
                                              matches_output (same as the output file, not re-run) | within_tolerance |
                                              different | unverifiable; exit 1 if any different
  results link DRAFT.md [-o MAP.csv] [--prefix P]...
  results link DRAFT.md --apply MAP.csv       turn hand-written numbers into {{res:id}}: first a review table with candidate
                                              ids ("choice" is filled only when coefficient and standard error both match
                                              one estimate), then --apply writes the rows whose choice is set (backup in
                                              versions/; refused unless the rendered text stays identical)
  results confirm --id ID --note TEXT         the researcher vouches for a hand-entered number (asks for permission)
  results waive --id ID --reason TEXT         the researcher exempts a number that cannot be re-run (confidential data)
  results render DRAFT.md [-o OUT.md]         fill {{res:id}} / {{res:id:3}} / {{res:id:pct}} placeholders from the ledger
                                              (:se3 = its standard error; :pct = log points as a percentage, (e^b-1)*100, 1 decimal; :pct2 = 2 decimals)
  spec log --id ID --purpose baseline|robustness|heterogeneity|mechanism|placebo|exploration [--planned]
           [--outcome Y --treatment D --controls C --fe F --cluster G --sample S --estimator E
            --estimate B --se S --p P --n N --script FILE --note T]
                                              log EVERY specification that was run, reported or not
  spec summary [--json]                       tried vs reported, unplanned specs reported, selective-reporting signal
  results check DRAFT.md...                   unknown ids, stale sources, bare statistics not linked to results
  results refresh [--mark] [--prefix P] [--outputs DIR...] [--dry-run] [--json]
                                              --mark before a full run of the scripts; afterwards re-read every
                                              registered output: changed numbers updated (old value kept in history),
                                              new cells added, vanished cells deleted or, if a draft cites them, flagged
                                              stale (exit 1); outdated table/figure files moved to _erc-trash/<time>/
  layout check [--project NAME] [--json]     scripts outside <project>/code/<lang>/, data outside <project>/data or 03-Data, tables
                                              and figures outside <project>/output/{tables,figures}/, version-suffixed
                                              names (error, exit 1); figure missing its PDF/PNG twin, PNG under 300 dpi
                                              (warning); report only, never moves files
  review verify --review R.md --manuscript M.md [--offline] [--strict] [--json]
                                              verify reviewer quotes against manuscript (NFC) & suggested references
  refine start DRAFT.md                       snapshot paper/versions/v0.md
  refine record --version vN --fatal F --major M --minor m --scores a=5,b=6
                                              record a review and get the accept / revert decision
  refine status
  polish scan DRAFT.md... [--strict]          list AI-writing tells (patterns from Meta/ai-tells.json); advisory
  polish check --before A.md --after B.md     a language pass must leave citation keys, {{res}} placeholders,
                                              claim tags, question markers, every number and every negation unchanged;
                                              fewer hedges or more boosters ("证明", "clearly") is a warning
  translate check --source A.md --target B.md [--terms T.tsv] [--strict]
                                              Chinese-English translation: numbers (万/million folded), citations, formulas,
                                              table and figure numbers, negations, agreed terms; advisory
  data status [FILE...]                       is there an archived diagnosis of this exact raw file? (exit 1: something to do)
  data record FILE... --report R.md --scope S archive it (report under 03-Data/metadata/, keyed by the file's SHA256)
  format check DRAFT.md...                    errors: prose set as a heading, stars in prose, significance in brackets,
                                              numbered citations, broken footnotes, footnote mark at line start,
                                              brackets in headings, non-canonical or repeated significance legend in notes,
                                              → or 本节/第X节 in prose, merged reference entries; warnings: p values,
                                              a legend without （下同）, significance-level wording outside table paragraphs
  package check DIR [--fix]                   replication package: README sections (data availability, software,
                                              instructions, tables/figures), master script, absolute paths, hidden
                                              characters, Office author metadata, ledger scripts outside the package
  questions DRAFT.md...                       unanswered researcher questions (marker for researcher: see below)
  report                                      metrics: citations verified, numbers linked, open questions, rounds

Markers: AI asks the researcher with  ⟦问：...⟧ ; the researcher answers with  ⟦答：...⟧ right after it.
Citations in drafts use pandoc keys: [@key] or [@a; @b]. Numbers use {{res:id}}.
Network: Crossref public API only, sending the title/DOI of the CITED work (never project content),
generic User-Agent, no credentials. Disable with --offline or ERC_OFFLINE=1.
"""
import argparse
import copy
import csv
import datetime
import decimal
import difflib
import hashlib
import html
import json
import math
import os
import re
import shutil
import sys
import time
import unicodedata
import zlib
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import orchestrator as orc  # noqa: E402

MAP_REL = os.path.join("Meta", "citation-map.json")
RES_REL = os.path.join("Meta", "results-ledger.json")
OK_STATUS = {"verified", "confirmed"}
KEY_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_:\-]*$")
ID_RE = re.compile(r"^[A-Za-z0-9_.\-:]+$")  # results-ledger and spec-ledger ids
CITE_GROUP = re.compile(r"\[([^\[\]]*@[^\[\]]*)\]")
CITE_KEY = re.compile(r"@([A-Za-z][A-Za-z0-9_:\-]*)")
PLACEHOLDER = re.compile(r"\{\{res:([A-Za-z0-9_.\-:]+?)(?::(\d+|pct\d?|c\d?|se\d?|sig))?\}\}")
STARS_RE = re.compile(r"\s*(\*{1,3})\s*$")  # significance stars at the end of a registered value
SIG_TEXT = {1: "在1%水平上显著", 5: "在5%水平上显著", 10: "在10%水平上显著", 0: "不显著"}
Q_RE = re.compile(r"⟦问：(.*?)⟧", re.S)
A_RE = re.compile(r"⟦答：(.*?)⟧", re.S)
STAT_RE = re.compile(r"(?<![A-Za-z0-9_.])(\d+\.\d+|\d+(?:\.\d+)?\s*%)")
SAFE_DECIMALS = {"0.01", "0.05", "0.1", "0.10", "0.001"}
TABLE_INT_RE = re.compile(r"(?<![A-Za-z0-9_.,])(\d{1,3}(?:,\d{3})+|\d{4,})(?![A-Za-z0-9_.,])")  # N, counts: only checked in table rows


# ------------------------------------------------------------------ io helpers
def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def vault_of(args):
    v = orc.find_vault(getattr(args, "vault", None))
    if not v:
        sys.exit("找不到研究库根目录（需要 Meta/ 和 01-Research-Projects/）；请在库根目录运行或加 --vault。")
    return v


def load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    return default


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    orc.wjson(path, obj)


def read_text(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def relpath(path, vault):
    try:
        return os.path.relpath(path, vault).replace("\\", "/")
    except ValueError:  # another drive (Windows)
        return os.path.abspath(path).replace("\\", "/")


def in_vault(vault, path):
    return os.path.abspath(path if os.path.isabs(path) else os.path.join(vault, path))


def print_findings(errors, warns):
    for x in errors:
        print("错误  " + x)
    for x in warns:
        print("警告  " + x)


def strip_code(text):
    return re.sub(r"```.*?```", "", text, flags=re.S)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_title(t):
    # markup and entities from Crossref (<i>, &amp;) out; full-width forms folded; every punctuation mark,
    # including typeset dashes and quotes, becomes a space
    t = html.unescape(re.sub(r"<[^>]+>", " ", t or ""))
    t = unicodedata.normalize("NFKC", t).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t)).strip()


def similar(a, b):
    a, b = norm_title(a), norm_title(b)
    if not a or not b:  # two empty titles are not a match
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def family_name(name):
    """Family name of one author string ("Given Family" or "Family, Given"), folded for comparison."""
    name = (name or "").strip()
    if not name:
        return ""
    fam = name.split(",")[0] if "," in name else (name if has_cjk(name) else name.split()[-1])
    fam = "".join(ch for ch in unicodedata.normalize("NFKD", fam) if not unicodedata.combining(ch))
    return re.sub(r"[^\w]", "", fam.lower())


def has_cjk(s):
    return any("一" <= ch <= "鿿" for ch in (s or ""))


def _year_int(v):
    m = re.search(r"\b(\d{4})\b", str(v or ""))
    return int(m.group(1)) if m else None


def _safe_stem(key):
    return re.sub(r"[^\w.\-]", "_", key)


def _note_file(vault, e):
    if e.get("note_path"):
        return in_vault(vault, e["note_path"])
    return os.path.join(vault, "02-Literature", _safe_stem(e["key"]) + ".md")


def _pdf_file(vault, e):
    if e.get("pdf"):
        return in_vault(vault, e["pdf"])
    return os.path.join(vault, "02-Literature", "_sources", _safe_stem(e["key"]) + ".pdf")


def _strip_frontmatter(text):
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "\n".join([""] * (i + 1) + lines[i + 1:])
    return text


# ------------------------------------------------------------------ Crossref
def offline(args=None):
    return bool(getattr(args, "offline", False)) or os.environ.get("ERC_OFFLINE") == "1"


def _get_json(url, timeout):
    """GET JSON; a rate-limited answer (429/503) is retried twice after the wait the server asks for (at most 10 s)."""
    import urllib.error, urllib.parse, urllib.request  # slow to import; most commands never go online
    req = urllib.request.Request(url, headers={"User-Agent": "EconomicsResearchCrew/1.0 (citation check)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as ex:
            if ex.code not in (429, 503) or attempt == 2:
                raise
            wait = str((ex.headers or {}).get("Retry-After") or "")
            time.sleep(min(int(wait) if wait.isdigit() else 2 ** attempt, 10))


def crossref_agency(doi):
    """Query Crossref DOI registration agency (e.g. crossref, datacite, medra, cnki).
    Returns agency id string, "" if unknown/404, or None on network error. Supports ERC_CROSSREF_MOCK."""
    import urllib.error, urllib.parse, urllib.request  # slow to import; most commands never go online
    if not doi:
        return ""
    mock = os.environ.get("ERC_CROSSREF_MOCK")
    if mock:
        data = load(mock, {})
        val = data.get("agency:" + doi.lower(), "")
        return val if val is None else str(val).strip().lower()
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/") + "/agency"
    try:
        payload = _get_json(url, 10)
        ag = ((payload.get("message") or {}).get("agency") or {}).get("id") or ""
        return str(ag).strip().lower()
    except urllib.error.HTTPError as ex:
        return "" if ex.code == 404 else None
    except Exception:
        return None


def crossref_fetch(doi=None, title=None):
    """Candidate dicts {doi,title,subtitle,year,venue,authors,families,updates}.
    [] means Crossref answered and has no such work (a DOI 404 or no search hits); None means Crossref
    could not be used (network error, bad status, a body that is not a work record), so the caller must
    not read it as "does not exist". ERC_CROSSREF_MOCK=<json file> replaces the network (tests); a key
    mapped to null there stands for an unavailable Crossref."""
    import urllib.error, urllib.parse, urllib.request  # slow to import; most commands never go online
    mock = os.environ.get("ERC_CROSSREF_MOCK")
    if mock:
        data = load(mock, {})
        return data.get("doi:" + (doi or "").lower(), []) if doi else data.get("title:" + norm_title(title), [])
    if not doi and not norm_title(title):
        return []  # nothing to search for
    if doi:
        url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/")
    else:
        url = "https://api.crossref.org/works?" + urllib.parse.urlencode(
            {"query.bibliographic": title, "rows": 3,
             "select": "DOI,title,subtitle,issued,container-title,author,updated-by"})
    try:
        payload = _get_json(url, 15)
    except urllib.error.HTTPError as ex:
        return [] if (doi and ex.code == 404) else None
    except Exception:
        return None
    msg = payload.get("message") if isinstance(payload, dict) else None
    if not isinstance(msg, dict):
        return None
    items = [msg] if doi else msg.get("items")
    if not isinstance(items, list) or not all(isinstance(it, dict) for it in items):
        return None
    if doi and "title" not in msg:
        return None  # an error object served with status 200, not a work record
    import refmgr  # same folder, standard library only
    out = []
    for it in items:
        authors = [a for a in (it.get("author") or []) if isinstance(a, dict)]
        yr = _year_int(refmgr.issued_year(it.get("issued")))
        out.append({"doi": it.get("DOI"), "title": (it.get("title") or [""])[0],
                    "subtitle": (it.get("subtitle") or [""])[0], "year": yr,
                    "venue": (it.get("container-title") or [""])[0],
                    "authors": [" ".join(filter(None, [a.get("given"), a.get("family")])) for a in authors],
                    "families": [a.get("family") or a.get("name") or "" for a in authors],
                    "refs": [refmgr.norm_doi(str(r["DOI"])) for r in (it.get("reference") or []) if isinstance(r, dict) and r.get("DOI")],
                    "updates": [{"type": u.get("type") or u.get("label"), "doi": u.get("DOI"),
                                 "date": refmgr.date_parts(u.get("updated"))}
                                for u in (it.get("updated-by") or []) if isinstance(u, dict)]})
    return out


_UPDATE_KIND = {"retraction": "retraction", "retracted": "retraction", "withdrawal": "retraction",
                "reinstatement": "reinstatement", "reinstated": "reinstatement",
                "expression_of_concern": "concern", "expression-of-concern": "concern",
                "expression of concern": "concern"}


def _date_range(parts):
    """(earliest, latest) possible day of a Crossref date-parts list; an undated notice could be any day.
    A missing or impossible part makes the date only as precise as the parts before it."""
    parts = [parts] if isinstance(parts, int) else parts if isinstance(parts, list) else []
    p = (parts + [None] * 3)[:3]

    def ok(x, hi):
        return isinstance(x, int) and not isinstance(x, bool) and 1 <= x <= hi
    if not ok(p[0], 9998):
        return datetime.date.min, datetime.date.max
    y, m = p[0], p[1]
    if not ok(m, 12):
        return datetime.date(y, 1, 1), datetime.date(y, 12, 31)
    last = (datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)).day
    if not ok(p[2], last):
        return datetime.date(y, m, 1), datetime.date(y, m, last)
    d = datetime.date(y, m, p[2])
    return d, d


def retraction_state(updates):
    """None when Crossref lists no retraction, reinstatement or expression of concern for the work.
    Otherwise {state, notices, date}. state is retracted / reinstated only when one kind of notice is surely
    later than every notice of the other kind; dates too coarse (year only, month only, undated) to order
    them give disputed. date is published only when the deciding notice is known to the day."""
    ev = [(_UPDATE_KIND.get(str(u.get("type") or "").strip().lower()), u) for u in updates or []]
    ret = [u for k, u in ev if k == "retraction"]
    rei = [u for k, u in ev if k == "reinstatement"]
    con = [u for k, u in ev if k == "concern"]
    if not (ret or rei or con):
        return None

    def surely_after(a, others):
        return [u for u in a if all(_date_range(u["date"])[0] > _date_range(o["date"])[1] for o in others)]

    if ret and rei:
        last_ret, last_rei = surely_after(ret, rei), surely_after(rei, ret)
        state, deciding = ("retracted", last_ret) if last_ret else ("reinstated", last_rei) if last_rei else ("disputed", [])
    elif ret:
        state, deciding = "retracted", ret
    elif rei:
        state, deciding = "reinstated", rei
    else:
        state, deciding = "concern", con
    days = [_date_range(u["date"]) for u in deciding]
    exact = [lo for lo, hi in days if lo == hi]
    return {"state": state, "notices": sorted({u.get("doi") for k, u in ev if k and u.get("doi")}),
            "date": max(exact).isoformat() if exact and len(exact) == len(days) else None}


def _record_retraction(e, cand):
    st = retraction_state((cand or {}).get("updates"))
    if st:
        st["checked"] = now()
        e["retraction"] = st
    else:
        e.pop("retraction", None)
    return st


def verify_entry(e, off):
    """Update status/verified_by on entry e in place; returns the status."""
    manual = e.get("type") in ("chinese", "legal")
    if manual or off:
        if e.get("status") not in OK_STATUS:
            e["status"] = "manual" if manual else "unverified"
        return e["status"]
    if not norm_title(e.get("title")):
        e["status"] = "unverified"
        e["note_verify"] = "登记标题为空，无法核验"
        return e["status"]
    cands = crossref_fetch(doi=e["doi"]) if e.get("doi") else crossref_fetch(title=e["title"])
    if cands is None:
        e["status"] = "unverified"
        e["note_verify"] = "Crossref 暂不可用（网络或返回异常），不代表文献不存在；稍后再运行 cite verify"
        return e["status"]
    if not cands:
        e["status"] = "unverified"
        if e.get("doi"):
            ag = crossref_agency(e["doi"])
            if ag and ag != "crossref":
                e["doi_agency"] = ag
                e["note_verify"] = "DOI 由 %s 注册（非 Crossref 覆盖范围，不代表不存在）；请核对原文后运行 cite confirm" % ag
            else:
                e["note_verify"] = "Crossref 查无此 DOI"
        else:
            e["note_verify"] = "Crossref 没有找到同名文献"
        return e["status"]

    want = norm_title(e["title"])

    def title_ok(c):
        # exact after normalization; similar-looking titles ("…: Evidence from China" vs "… India") are
        # different papers. Crossref keeps subtitles in a separate field.
        t = norm_title(c.get("title"))
        # publishers prefix a retracted work's title with "RETRACTED:"; the retraction itself is reported separately
        bare = re.sub(r"^(retracted|withdrawn) ", "", t)
        return bool(t) and want in (t, bare, norm_title("%s %s" % (c.get("title") or "", c.get("subtitle") or "")))

    def year_ok(c):
        y1, y2 = _year_int(e.get("year")), _year_int(c.get("year"))
        return (y1 is None) or (y2 is None) or abs(y1 - y2) <= 1

    def author_ok(c):
        mine = family_name((e.get("authors") or [""])[0])
        theirs = [family_name(f) for f in (c.get("families") or [])] or [family_name(x) for x in c.get("authors") or []]
        return (not mine) or (not theirs) or (not theirs[0]) or mine == theirs[0]

    def sim(c):
        return max(similar(c["title"], e["title"]),
                   similar("%s %s" % (c.get("title") or "", c.get("subtitle") or ""), e["title"]))

    # the same title often has several records (working paper vs journal version): take one that passes
    # every check; otherwise report the closest title and say which check failed
    passing = [c for c in cands if title_ok(c) and year_ok(c) and author_ok(c)]
    best = passing[0] if passing else max(cands, key=sim)
    ratio = sim(best)
    if passing:
        e["status"], e["verified_by"] = "verified", "crossref"
        e["doi"] = e.get("doi") or best.get("doi")
        for fld in ("year", "venue", "authors"):
            if not e.get(fld) and best.get(fld):
                e[fld] = best[fld]
        e["note_verify"] = "标题一致" + ("" if e.get("authors") else "（未登记作者，没有核对第一作者）")
    elif e.get("doi") and ratio < 0.7:
        e["status"] = "mismatch"
        e["note_verify"] = "该 DOI 对应的标题是《%s》（%s），与登记标题不符" % (best["title"], best.get("year"))
    else:
        why = ("标题不完全一致（相似度 %.2f）" % ratio if not title_ok(best) else
               "年份相差超过 1 年" if not year_ok(best) else
               "第一作者姓氏不同（Crossref：%s）" % ((best.get("families") or best.get("authors") or ["?"])[0]))
        e["status"] = "mismatch" if e.get("doi") else "unverified"
        e["note_verify"] = "最接近的结果《%s》（%s）：%s，不足以确认" % (best["title"], best.get("year"), why)
    _record_retraction(e, best if (passing or e.get("doi")) else None)
    e["checked"] = now()
    return e["status"]


# ------------------------------------------------------------------ cite
def cmap(vault, for_write=False):
    path = os.path.join(vault, MAP_REL)
    if for_write:
        orc.hold_lock(path)
    return path, load(path, {"version": 1, "entries": {}})


def update_entry(vault, key, fn):
    """Run fn(entry), which may ask Crossref, without holding the lock; then save only the fields it changed. Saving per entry
    keeps the finished ones when a long check is interrupted. An entry edited or confirmed meanwhile is left alone."""
    old = cmap(vault)[1]["entries"].get(key)
    if not old:
        sys.exit("没有这个 key：%s" % key)
    e = copy.deepcopy(old)
    out = fn(e)
    if e != old:
        path, m = cmap(vault, for_write=True)
        cur = m["entries"].get(key)
        if cur and all(cur.get(f) == old.get(f) for f in ("title", "doi", "year", "authors", "status")):
            for f in set(old) | set(e):
                if e.get(f) != old.get(f):
                    if f in e:
                        cur[f] = e[f]
                    else:
                        cur.pop(f, None)
            save(path, m)
        else:
            print("%-24s 检查期间被另一个会话改动，未写入，请重跑" % key)
        orc.release_lock(path)
    return out


def verify_keys(vault, keys, off):
    for k in keys:
        if (cmap(vault)[1]["entries"].get(k) or {}).get("status") not in OK_STATUS:
            print("%-24s %s" % (k, update_entry(vault, k, lambda e: verify_entry(e, off))))


def cmd_cite_add(a):
    vault = vault_of(a)
    path, m = cmap(vault, for_write=True)
    if not KEY_RE.match(a.key):
        sys.exit("key 只能含字母数字、下划线、冒号、连字符，且以字母开头：%s" % a.key)
    if a.key in m["entries"] and not a.replace:
        sys.exit("key 已存在：%s（要覆盖请加 --replace）" % a.key)
    e = {"key": a.key, "title": a.title, "authors": [x.strip() for x in (a.authors or "").split(";") if x.strip()],
         "year": a.year, "doi": (a.doi or "").strip() or None, "venue": a.venue or "", "type": a.type,
         "status": "unverified", "added": now()}
    for fld in ("locator", "claim_scope"):
        val = (getattr(a, fld, None) or "").strip()
        if val:
            e[fld] = val
    if a.type == "legal":
        if not (a.doc_no and a.effective):
            sys.exit("法规文件必须提供 --doc-no（文号）和 --effective（生效日期）。")
        e["doc_no"], e["effective"] = a.doc_no, a.effective
    st = verify_entry(e, offline(a))
    m["entries"][a.key] = e
    save(path, m)
    orc.ledger_append(vault, "cite_add", key=a.key, status=st)
    print("%s -> %s%s" % (a.key, st, "（%s）" % e["note_verify"] if e.get("note_verify") else ""))
    if st in ("manual", "unverified", "mismatch"):
        print("  需要人工核对后由研究者运行：paper_tools.py cite confirm --key %s --note \"…\"" % a.key)


def cmd_cite_verify(a):
    vault = vault_of(a)
    verify_keys(vault, list(cmap(vault)[1]["entries"]) if a.all or not a.key else [a.key], offline(a))


def cmd_cite_retraction(a):
    """Re-ask Crossref whether cited works were retracted since they were added (status is not touched)."""
    vault = vault_of(a)
    _, m = cmap(vault)
    keys = [a.key] if a.key else sorted(m["entries"])
    if offline(a):
        sys.exit("--offline 下无法查询撤稿状态。")
    found = skipped = missing = unavailable = 0
    for k in keys:
        e = m["entries"].get(k)
        if not e:
            sys.exit("没有这个 key：%s" % k)
        if not e.get("doi"):
            skipped += 1
            continue
        cands = crossref_fetch(doi=e["doi"])
        if cands is None:
            unavailable += 1
            print("%-24s Crossref 不可用，未检查" % k)
            continue
        if not cands:
            missing += 1
            print("%-24s Crossref 无此 DOI 记录，未判定撤稿状态（请核对 DOI）" % k)
            continue
        before = (e.get("retraction") or {}).get("state")

        def record(x):
            st = _record_retraction(x, cands[0])
            if st and st["state"] != before:
                x.pop("retraction_ack", None)
            return st
        st = update_entry(vault, k, record)
        if st:
            found += 1
            print("%-24s %s%s" % (k, st["state"], "（新发现）" if st["state"] != before else ""))
    checked = len(keys) - skipped - missing - unavailable
    print("检查 %d 条有 DOI 的引文：撤稿/恢复/关注声明 %d 条，未见撤稿 %d 条；Crossref 无此 DOI 记录 %d 条、不可用 %d 条（均未判定）；"
          "无 DOI 跳过 %d 条（中文与法规文献请人工核对）。" % (checked, found, checked - found, missing, unavailable, skipped))


def cmd_cite_confirm(a):
    vault = vault_of(a)
    path, m = cmap(vault, for_write=True)
    e = m["entries"].get(a.key)
    if not e:
        sys.exit("没有这个 key：%s" % a.key)
    if not (a.note or "").strip():
        sys.exit("必须用 --note 写明研究者如何核对（例如：已在知网/官网核对原文，页码 …）。")
    e["status"], e["verified_by"], e["confirm_note"], e["checked"] = "confirmed", "researcher", a.note, now()
    if e.get("retraction"):
        e["retraction_ack"] = a.note  # the researcher cites it knowingly
    save(path, m)
    orc.ledger_append(vault, "cite_confirm", key=a.key, note=a.note)
    print("%s 已由研究者确认。" % a.key)


def draft_keys(text):
    keys = []
    for grp in CITE_GROUP.findall(strip_code(text)):
        keys += CITE_KEY.findall(grp)
    return keys


def cite_problems(vault, files, strict, entries=None):
    """(errors, warnings, used_keys) for the given draft files."""
    if entries is None:
        _, m = cmap(vault)
        entries = m["entries"]
    errors, warns, used = [], [], set()
    for f in files:
        rel = relpath(f, vault)
        for k in draft_keys(read_text(f)):
            used.add(k)
            e = entries.get(k)
            if e is None:
                errors.append("%s：引用键 @%s 不在引文表中" % (rel, k))
            elif e.get("status") not in OK_STATUS:
                # keep the reason: "Crossref did not answer" calls for a re-run, "no such work" for reading the original
                (errors if strict else warns).append("%s：@%s 状态为 %s（未核验）%s" % (
                    rel, k, e.get("status"), "：" + e["note_verify"] if e.get("note_verify") else ""))
            rt = (e or {}).get("retraction")
            if rt and not e.get("retraction_ack"):
                notice = "，通知 " + ", ".join(rt.get("notices") or []) if rt.get("notices") else ""
                if rt["state"] == "retracted":
                    errors.append("%s：@%s 已被撤稿%s%s；确需引用（如讨论该文）由研究者 cite confirm 说明" % (
                        rel, k, "（%s）" % rt["date"] if rt.get("date") else "", notice))
                elif rt["state"] in ("disputed", "concern"):
                    (errors if strict else warns).append("%s：@%s %s%s，请核对出版方页面" % (
                        rel, k, "撤稿与恢复通知的先后无法确定" if rt["state"] == "disputed" else "有关注声明（expression of concern）", notice))
    return sorted(set(errors)), sorted(set(warns)), used


def cmd_cite_check(a):
    vault = vault_of(a)
    _, m = cmap(vault)
    errors, warns, used = cite_problems(vault, a.files, a.strict, m["entries"])
    print_findings(errors, warns)
    unused = sorted(set(m["entries"]) - used)
    if unused:
        print("提示  引文表中未被引用：" + ", ".join(unused))
    print("引用键 %d 个；错误 %d，警告 %d。" % (len(used), len(errors), len(warns)))
    sys.exit(1 if errors else 0)


def bibtex(e):
    typ = {"book": "book", "legal": "misc"}.get(e.get("type"), "article")
    f = [("title", e["title"]), ("author", " and ".join(e.get("authors", []))), ("year", e.get("year")),
         ("journal" if typ == "article" else "publisher", e.get("venue")), ("doi", e.get("doi")),
         ("url", e.get("url")), ("volume", e.get("volume")), ("number", e.get("issue")),
         ("pages", re.sub(r"-+", "--", e["pages"]) if e.get("pages") else None),
         ("abstract", e.get("abstract")), ("keywords", ", ".join(e.get("keywords", [])))]
    if e.get("type") == "legal":
        f.append(("note", "%s，%s 生效" % (e.get("doc_no"), e.get("effective"))))
    f.append(("note" if e.get("type") != "legal" else "annote", "核验状态：%s" % e.get("status")))
    body = ",\n".join("  %s = {%s}" % (k, v) for k, v in f if v)
    return "@%s{%s,\n%s\n}\n" % (typ, e["key"], body)


def cmd_cite_bib(a):
    vault = vault_of(a)
    _, m = cmap(vault)
    out = "\n".join(bibtex(e) for e in m["entries"].values())
    if a.output:
        with open(a.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(out)
        print("已写入 %s（%d 条）" % (a.output, len(m["entries"])))
    else:
        print(out)


def cmd_cite_list(a):
    vault = vault_of(a)
    _, m = cmap(vault)
    for k, e in sorted(m["entries"].items()):
        print("%-24s %-11s %s (%s)" % (k, e.get("status"), e.get("title", "")[:60], e.get("year")))
    print("共 %d 条。" % len(m["entries"]))


def sample_keys(entries, n, seed):
    """Reproducible random pick for researcher spot checks; returns (seed, keys)."""
    import random
    if seed is None:
        seed = random.SystemRandom().randrange(10 ** 6)
    keys = sorted(entries)
    return seed, random.Random(seed).sample(keys, min(n, len(keys)))


def cmd_cite_sample(a):
    _, m = cmap(vault_of(a))
    if not m["entries"]:
        print("引文表为空，无可抽查。")
        return
    seed, keys = sample_keys(m["entries"], a.n, a.seed)
    print("随机抽查 %d 条引文（seed=%d，可复现）。请研究者打开原文，逐条核对作者、年份、页码与它支撑的论断：" % (len(keys), seed))
    for k in keys:
        e = m["entries"][k]
        print("- %s [%s] %s (%s) locator=%s claim_scope=%s" % (k, e.get("status"), e.get("title", "")[:60], e.get("year"),
                                                            e.get("locator") or "-", e.get("claim_scope") or "-"))


def cmd_cite_from_note(a):
    """Bridge one or more 02-Literature/*.md notes into Meta/citation-map.json via frontmatter."""
    import wiki_lint as wl  # same folder, standard library only
    vault = vault_of(a)
    path, m = cmap(vault, for_write=True)
    added = 0
    for raw in a.files:
        np = in_vault(vault, raw)
        if not os.path.isfile(np):
            sys.exit("找不到文献笔记：%s" % raw)
        fm, err = wl.parse_frontmatter(read_text(np))
        if err or not fm:
            sys.exit("文献笔记缺少有效 frontmatter：%s（%s）" % (raw, err or "无 frontmatter"))
        key = str(fm.get("cite_key") or "").strip()
        if not key:
            stem = os.path.splitext(os.path.basename(np))[0]
            if KEY_RE.match(stem):
                key = stem
            else:
                sys.exit("%s 缺少 frontmatter 字段 cite_key（且文件名不能直接作为英文 key）。" % raw)
        if not KEY_RE.match(key):
            sys.exit("cite_key 格式非法：%s（仅允许字母开头及字母数字下划线冒号连字符）" % key)
        if key in m["entries"] and not a.replace:
            print("%s -> 跳过（已存在；要更新请加 --replace）" % key)
            continue
        title = str(fm.get("title") or "").strip()
        if not title:
            sys.exit("%s 缺少 frontmatter 字段 title。" % raw)
        authors = fm.get("authors") or []
        if isinstance(authors, str):
            authors = [x.strip() for x in re.split(r"[;,]", authors) if x.strip()]
        year = str(fm.get("year") or "").strip() or None
        doi = str(fm.get("doi") or "").strip() or None
        venue = str(fm.get("journal") or fm.get("venue") or "").strip()
        ctype = str(fm.get("cite_type") or "").strip().lower()
        if ctype not in ("article", "book", "chinese", "legal"):
            ctype = "chinese" if has_cjk(title) else "article"
        e = {"key": key, "title": title, "authors": authors, "year": year, "doi": doi, "venue": venue,
             "type": ctype, "status": "unverified", "note_path": relpath(np, vault), "added": now()}
        for fld in ("locator", "claim_scope"):
            val = str(fm.get(fld) or "").strip()
            if val:
                e[fld] = val
        if ctype == "legal":
            doc_no = str(fm.get("doc_no") or "").strip()
            eff = str(fm.get("effective") or "").strip()
            if not (doc_no and eff):
                sys.exit("%s 为法规条目，frontmatter 需包含 doc_no 与 effective。" % raw)
            e["doc_no"], e["effective"] = doc_no, eff
        if str(fm.get("url") or "").strip():
            e["url"] = str(fm["url"]).strip()
        old = m["entries"].get(key)
        if old:  # keep bibliographic extras that a note's frontmatter does not carry (e.g. imported abstract)
            for fld in ("abstract", "keywords", "volume", "issue", "pages", "imported_from", "pdf", "sha256", "zotero_key"):
                if old.get(fld) and not e.get(fld):
                    e[fld] = old[fld]
        st = verify_entry(e, offline(a))
        m["entries"][key] = e
        orc.ledger_append(vault, "cite_add", key=key, status=st, from_note=e["note_path"])
        print("%s -> %s（来自 %s）" % (key, st, e["note_path"]))
        added += 1
    if added:
        save(path, m)
    print("共桥接登记 %d 条。" % added)


# ------------------------------------------------------------------ reference managers (EndNote / Zotero)
def _import_records(a, vault, path, m, recs, label, base_dir=None, reserved=None):
    import refmgr  # same folder, standard library only
    unverified_only = (not getattr(a, "verify", False)) or offline(a)
    taken = set(m["entries"])
    reserved = reserved or {r["id"] for r in recs if r.get("id")}
    dup_index = refmgr.build_dup_index(m["entries"])
    pdf_index = refmgr.build_pdf_index(a.pdf_dir) if (a.attach and a.pdf_dir) else None
    tpl_path = os.path.join(vault, "Templates", "literature-note.md")
    template = read_text(tpl_path) if os.path.isfile(tpl_path) else ""
    tag = "[dry-run] " if a.dry_run else ""
    st_n = {"new": 0, "dup": 0, "skip": 0, "notes": 0, "pdf": 0}
    new_notes, new_keys = [], []
    for rec in recs:
        title = rec.get("title") or ""
        if not title:
            print("%s跳过：缺少标题" % tag)
            st_n["skip"] += 1
            continue
        typ = refmgr.decide_type(rec)
        if typ is None:
            print("%s跳过《%s》：法规类条目需要文号与生效日期，请用 cite add --type legal 手动登记" % (tag, title[:30]))
            st_n["skip"] += 1
            continue
        dup = refmgr.find_duplicate(rec, m["entries"], dup_index)
        if dup and not a.replace:
            print("%s%s -> 跳过（与已有条目 %s 重复；要覆盖请加 --replace）" % (tag, title[:30], dup))
            st_n["dup"] += 1
            continue
        key = dup or refmgr.make_key(rec, taken, reserved)
        e = refmgr.to_entry(rec, key, typ, now(), label)
        if dup:
            old = m["entries"][dup]
            e["added"] = old.get("added", e["added"])
            for fld in ("note_path", "locator", "claim_scope", "pdf", "sha256", "zotero_key"):
                if old.get(fld) and not e.get(fld):
                    e[fld] = old[fld]
        st = verify_entry(e, True)
        src_rel = sha = None
        if a.attach:
            pdf = refmgr.resolve_pdf(rec.get("files", []), base_dir, a.pdf_dir, pdf_index)
            if pdf and a.dry_run:
                src_rel = "(将复制 %s)" % os.path.basename(pdf)
            elif pdf:
                src_rel, sha, how = refmgr.attach_pdf(vault, key, pdf)
                if how == "conflict":
                    print("警告  %s：02-Literature/_sources 里已有内容不同的同名 PDF，未复制" % key)
                    src_rel = sha = None
                else:
                    e["pdf"], e["sha256"] = src_rel, sha
                    st_n["pdf"] += 1
            elif rec.get("files"):
                print("提示  %s：找不到 PDF 文件（可用 --pdf-dir 指向 EndNote 的 .Data/PDF 或 Zotero 的 storage 目录）" % key)
        if not a.no_notes and not e.get("note_path"):
            rel = refmgr.note_rel(key)
            np = os.path.join(vault, rel)
            if os.path.exists(np):
                print("提示  笔记已存在，未改动：%s" % rel)
            else:
                e["note_path"] = rel
                if not a.dry_run:
                    os.makedirs(os.path.dirname(np), exist_ok=True)
                    with open(np, "w", encoding="utf-8", newline="\n") as fh:
                        fh.write(refmgr.note_text(e, template, src_rel, sha, now()[:10]))
                st_n["notes"] += 1
                new_notes.append((key, os.path.splitext(os.path.basename(rel))[0], title, 1 if (src_rel and sha) else 0))
        m["entries"][key] = e
        taken.add(key)
        new_keys.append(key)
        refmgr.index_entry(dup_index, key, e)
        st_n["new"] += 1
        if not a.dry_run:
            orc.ledger_append(vault, "cite_add", key=key, status=st, from_import=label)
        print("%s%s -> %s（%s%s）" % (tag, key, st, typ, "，已覆盖" if dup else ""))
    if st_n["new"] and not a.dry_run:
        save(path, m)
        if new_notes:
            _index_and_log(vault, label, new_notes, st_n)
        if not unverified_only:
            orc.release_lock(path)
            verify_keys(vault, new_keys, False)
    print("%s导入 %d 条（跳过重复 %d、无效 %d）；新建文献笔记 %d 篇；复制 PDF %d 个。" % (
        tag, st_n["new"], st_n["dup"], st_n["skip"], st_n["notes"], st_n["pdf"]))
    if st_n["new"]:
        print("  导入的条目一律为 unverified/manual；核对后用 cite verify 或由研究者 cite confirm，写稿前不要直接引用。")


def _write_keep_eol(path, text):
    with open(path, "rb") as fh:
        crlf = b"\r\n" in fh.read()
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text.replace("\n", "\r\n") if crlf else text)


def _index_and_log(vault, label, notes, st_n):
    """Register new literature notes in Meta/index.md (文献 table) and append a Meta/log.md entry,
    the same ledger bookkeeping /ingest-source does, so lint does not flag the imported notes."""
    today = now()[:10]
    ip = os.path.join(vault, "Meta", "index.md")
    if os.path.isfile(ip):
        text = read_text(ip)
        lines = text.split("\n")
        rows = ["| [[%s]] | %s（导入，未核实） | %s | %d | %s |" % (stem, t.replace("|", "/")[:60], k, n, today)
                for k, stem, t, n in notes if "[[%s]]" % stem not in text]
        h = next((i for i, ln in enumerate(lines) if ln.startswith("### 文献")), None)
        if rows and h is not None:
            j = h + 1
            while j < len(lines) and not lines[j].startswith(("|", "#")):
                j += 1
            if j < len(lines) and lines[j].startswith("|"):
                while j < len(lines) and lines[j].startswith("|"):
                    j += 1
                lines[j:j] = rows
                _write_keep_eol(ip, "\n".join(lines))
            else:
                print("提示  Meta/index.md 的“文献”表格不完整，未登记；请由 /ingest-source 或 /wiki-lint 补登。")
    lp = os.path.join(vault, "Meta", "log.md")
    if os.path.isfile(lp):
        text = read_text(lp)
        entry = ("\n## [%s] ingest | 参考文献软件导入（%s）\n- 项目 / 页面：02-Literature/（新建 %d 篇文献笔记，均为 unverified）\n"
                 "- Agent / Skill：paper_tools.py cite import\n- 输入：%s\n- 输出：citation-map.json 新增 %d 条；复制 PDF %d 个\n"
                 "- 核验：全部 unverified / manual；核对原文后运行 cite verify，或由研究者 cite confirm\n- 研究者决定：\n") % (
            today, label, st_n["notes"], label, st_n["new"], st_n["pdf"])
        _write_keep_eol(lp, text.rstrip("\n") + "\n" + entry)
    print("  已登记到 Meta/index.md 与 Meta/log.md；建议运行 python .claude/scripts/wiki_lint.py map --vault . 刷新地图。")


def cmd_cite_import(a):
    import refmgr
    vault = vault_of(a)
    path, m = cmap(vault, for_write=True)
    parsed = []  # read every file first: a key supplied in a later file must not be given away by an earlier one
    for raw in a.files:
        fp = raw if os.path.isfile(raw) else in_vault(vault, raw)
        if not os.path.isfile(fp):
            sys.exit("找不到文件：%s" % raw)
        with open(fp, "rb") as fh:
            text = refmgr.decode_bytes(fh.read())
        try:
            fmt = refmgr.detect_format(fp, text) if a.format == "auto" else a.format
            recs = refmgr.parse_text(fmt, text)
        except (refmgr.RefError, ValueError) as ex:
            sys.exit("%s 解析失败：%s" % (raw, ex))
        parsed.append((fp, fmt, recs))
    reserved = {r["id"] for _, _, recs in parsed for r in recs if r.get("id")}
    for fp, fmt, recs in parsed:
        print("%s：%s，%d 条记录" % (os.path.basename(fp), fmt, len(recs)))
        _import_records(a, vault, path, m, recs, "%s:%s" % (fmt, os.path.basename(fp)), os.path.dirname(os.path.abspath(fp)), reserved)


def _znote_html(vault, e):
    import html as _h
    p = _note_file(vault, e)
    if not os.path.isfile(p):
        sys.exit("没有文献笔记 %s，无可回写内容。" % relpath(p, vault))
    text = re.sub(r"<!--.*?-->", "", read_text(p), flags=re.S)
    text = re.sub(r"^---\n.*?\n---\n", "", text.replace("\r\n", "\n"), count=1, flags=re.S)
    parts, head, body = [], None, []
    def flush():
        t = "\n".join(body).strip()
        if head and t and not t.startswith("导入信息"):
            parts.append((head, t))
    for ln in text.split("\n"):
        if ln.startswith("#"):
            flush(); head, body = ln.lstrip("# ").strip(), []
        else:
            body.append(ln)
    flush()
    parts = [(h, t) for h, t in parts if h != "导入信息"]
    if not parts:
        sys.exit("文献笔记还没有实质内容（各节为空），先填写再回写。")
    out = ["<p><b>ERC 文献笔记</b> · cite_key: %s · 核验状态: %s</p>" % (_h.escape(e["key"]), _h.escape(e.get("status", "")))]
    for h, t in parts:
        out.append("<h2>%s</h2><p>%s</p>" % (_h.escape(h), _h.escape(t).replace("\n", "<br/>")))
    out.append("<p><small>erc:cite_key=%s</small></p>" % _h.escape(e["key"]))
    return "".join(out)[:20000]


def _zotero_base(a):
    if a.base_url:
        return a.base_url, "zotero:custom"
    if a.user:
        return "https://api.zotero.org/users/%s" % a.user, "zotero:user/%s" % a.user
    if a.group:
        return "https://api.zotero.org/groups/%s" % a.group, "zotero:group/%s" % a.group
    return "http://127.0.0.1:23119/api/users/0", "zotero:local"


def cmd_cite_zotero(a):
    import refmgr
    vault = vault_of(a)
    path, m = cmap(vault, for_write=True)
    base, label = _zotero_base(a)
    key = os.environ.get("ZOTERO_API_KEY")
    try:
        refmgr.check_base(base, offline(a))
        if a.item:
            items = refmgr.zotero_one(base, key, a.item)
        elif a.query:
            items = refmgr.zotero_search(base, key, a.query, a.limit)
        else:
            items = refmgr.zotero_fetch(base, key, a.collection, a.limit)
        recs = refmgr.parse_csl(json.dumps(items))
    except (refmgr.RefError, ValueError) as ex:
        sys.exit(str(ex))
    print("从 Zotero 取得 %d 条（只发出 GET 请求，未上传任何库内内容）；该方式只含元数据，PDF 请用 BibTeX/RIS 导出配合 --attach。" % len(items))
    for it in items[:20] if a.query and a.list else []:
        print("  [%s] %s (%s)" % (it.get("id", ""), it.get("title", ""), refmgr.issued_year(it.get("issued")) or ""))
    if a.query and a.list:
        return
    _import_records(a, vault, path, m, recs, label, None)
    if a.notes and not a.dry_run:
        ids = {str(it.get("id")) for it in items}
        _, m2 = cmap(vault)
        added = 0
        for e in m2["entries"].values():
            zk = e.get("zotero_key")
            if not zk or zk not in ids:
                continue
            np_ = _note_file(vault, e)
            if not os.path.isfile(np_) or "## Zotero 笔记" in read_text(np_):
                continue
            try:
                notes = [refmgr.html_to_text(h) for h in refmgr.zotero_notes(base, key, zk) if "erc:cite_key=" not in h]
            except refmgr.RefError as ex:
                print("提示  %s 的 Zotero 笔记未取得：%s" % (e["key"], ex)); continue
            if notes:
                body = "\n\n## Zotero 笔记（只读来源，导入于 %s）\n\n" % now()[:10] + "\n\n".join("> " + n.replace("\n", "\n> ") for n in notes) + "\n"
                _write_keep_eol(np_, read_text(np_).rstrip("\n") + body)
                added += 1
        print("已把 %d 篇文献的 Zotero 笔记追加到对应文献笔记。" % added)


def cmd_cite_open(a):
    vault = vault_of(a)
    _, m = cmap(vault)
    e = m["entries"].get(a.key)
    if e is None:
        sys.exit("引文表中没有 %s" % a.key)
    pdf = _pdf_file(vault, e)
    if not os.path.isfile(pdf):
        sys.exit("没有 %s；先用 cite import --attach（或 --pdf-dir）把 PDF 复制进 _sources。" % pdf)
    print(pdf)
    if a.print:
        return
    import subprocess
    if hasattr(os, "startfile"):
        os.startfile(pdf)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", pdf])


def cmd_cite_zotero_note(a):
    import refmgr
    vault = vault_of(a)
    _, m = cmap(vault)
    e = m["entries"].get(a.key) or sys.exit("引文表中没有 %s" % a.key)
    zk = a.zotero_key or e.get("zotero_key") or sys.exit("缺少 Zotero 条目 key：用 --zotero-key 指定（从 Zotero 拉取导入的条目已自动记录）。")
    html_note = _znote_html(vault, e)
    base, _ = _zotero_base(a)
    print("将在 Zotero 条目 %s 下新建一条子笔记（%d 字符，只新增，不改动或删除任何已有条目）：" % (zk, len(html_note)))
    print(refmgr.html_to_text(html_note)[:600])
    if not a.yes:
        print("\n[dry-run] 未写入。确认无误后加 --yes（需 ZOTERO_API_KEY，且为有写权限的密钥）。")
        return
    try:
        refmgr.check_base(base, offline(a))
        key = os.environ.get("ZOTERO_API_KEY")
        if any("erc:cite_key=%s" % a.key in h for h in refmgr.zotero_notes(base, key, zk)):
            print("Zotero 中已有该文献的 ERC 笔记，跳过（避免重复）。"); return
        refmgr.zotero_post_note(base, key, zk, html_note)
    except refmgr.RefError as ex:
        sys.exit(str(ex))
    print("已写入 Zotero（标签 erc-exported）。")


def _export_table(a, render, enc="utf-8"):
    vault = vault_of(a)
    _, m = cmap(vault)
    out = render(list(m["entries"].values()))
    if a.output:
        with open(a.output, "w", encoding=enc, newline="\n") as fh:
            fh.write(out)
        print("已写入 %s（%d 条）" % (a.output, len(m["entries"])))
    else:
        print(out)


def cmd_cite_ris(a):
    import refmgr
    # BOM so that EndNote on Chinese Windows reads the file as Unicode
    _export_table(a, lambda es: "\n".join(refmgr.to_ris(e) for e in es), "utf-8-sig")


def cmd_cite_csl(a):
    import refmgr
    _export_table(a, lambda es: json.dumps([refmgr.to_csl(e) for e in es], ensure_ascii=False, indent=2) + "\n")


# ------------------------------------------------------------------ results
def _project_from_path(vault, p):
    if not p:
        return None
    rel = relpath(in_vault(vault, p), vault)
    parts = rel.split("/")
    if len(parts) >= 2 and parts[0] == orc.PROJECTS_DIR and parts[1]:
        return parts[1]
    return None


def resolve_project(vault, project=None, files=None):
    """Explicit --project, else inferred from file path(s) under 01-Research-Projects/<p>/, else active project."""
    if project:
        return project
    for f in (files or ()):
        p = _project_from_path(vault, f)
        if p:
            return p
    ap = orc.active_project(vault)
    return os.path.basename(os.path.dirname(ap[0])) if ap else None


def project_ledger(vault, rel_name, project=None, files=None, for_write=False):
    """Per-project ledger under 01-Research-Projects/<project>/<basename>, falling back to legacy Meta/<basename>."""
    proj = resolve_project(vault, project, files)
    base = os.path.basename(rel_name)
    global_p = os.path.join(vault, rel_name)
    if proj:
        proj_p = os.path.join(vault, orc.PROJECTS_DIR, proj, base)
        if for_write or os.path.isfile(proj_p):
            return proj_p
    return global_p


def rmap(vault, project=None, files=None, for_write=False):
    path = project_ledger(vault, RES_REL, project, files, for_write)
    if for_write:
        orc.hold_lock(path)
    return path, load(path, {"version": 1, "entries": {}})


def to_float(s):
    try:
        return float(STARS_RE.sub("", str(s)).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


def num_of(e):
    """Numeric value of a ledger entry (also for starred values registered before to_float dropped the stars)."""
    return e["numeric"] if e.get("numeric") is not None else to_float(e["value"])


def star_level(value):
    """1 / 5 / 10 from trailing stars (***, **, *), else None."""
    mo = STARS_RE.search(str(value))
    return {3: 1, 2: 5, 1: 10}[len(mo.group(1))] if mo else None


def sig_level(e, m):
    """1 / 5 / 10, 0 = not significant, None = cannot tell. Stars (*** 1%, ** 5%, * 10%); else no stars in a table that
    uses stars (some cell has them, or results import --stars); else b/se."""
    s = star_level(e["value"])
    if s:
        return s
    b = num_of(e)
    if b is None:
        return None
    table = e["id"].rsplit(".", 2)[0]
    if e.get("starred") or e.get("origin") == "import" and any(star_level(x["value"]) for i, x in m["entries"].items() if i.rsplit(".", 2)[0] == table):
        return 0
    se = None if e.get("refreshed") else to_float(e.get("se"))  # a refreshed value no longer belongs to its old se
    if not se or se <= 0:
        return None
    t = abs(b / se)
    return 1 if t >= 2.576 else 5 if t >= 1.96 else 10 if t >= 1.645 else 0


def is_coef(e, m):
    """The entry is (or was) a starred coefficient, or shares a table row with one; keeps means and N out of the check."""
    row = e["id"].rsplit(".", 1)[0]
    return bool(star_level(e["value"]) or any(star_level(h["value"]) for h in e.get("history") or [])
                or (e["id"].count(".") >= 2 and any(star_level(x["value"]) for i, x in m["entries"].items() if i.rsplit(".", 1)[0] == row)))


def register(vault, m, rid, value, label="", se=None, n=None, source=None, script=None, note="", no_source_reason=None,
             spec=None, origin="manual", output=None, cell=None, data=None, software=None, seed=None,
             project=None, specs=None, sha_cache=None):
    if not ID_RE.match(rid):
        sys.exit("id 只能含字母数字、下划线、点、冒号、连字符：%s" % rid)
    if spec:
        spec_entries = specs if specs is not None else smap(vault, project=project)[1]["entries"]
        if spec not in spec_entries:
            sys.exit("规格 %s 不在规格账本（spec-ledger.json）；请先运行 spec log 登记。" % spec)
    if source and no_source_reason:
        sys.exit("不能同时提供 --source 和 --no-source-reason；有源文件只填 --source，确无源文件才填诚实理由。")
    e = {"id": rid, "value": str(value), "numeric": to_float(value), "label": label, "se": se, "n": n,
         "note": note, "registered": now()}
    if spec:
        e["spec"] = spec
    if no_source_reason:
        e["source"] = None
        e["no_source_reason"] = no_source_reason.strip()
    for fld, p in (("source", source), ("script", script)):
        if p:
            ap = in_vault(vault, p)
            if not orc.inside(ap, vault) or not os.path.isfile(ap):
                sys.exit("%s 必须是库内已存在的文件：%s" % (fld, p))
            e[fld] = relpath(ap, vault)
            if fld == "source":
                if sha_cache is not None:
                    e["source_sha256"] = sha_cache.setdefault(ap, sha256(ap))
                else:
                    e["source_sha256"] = sha256(ap)
    # run recipe: where the number comes from, so results verify can check it again later
    e["origin"] = origin
    if output:
        op = in_vault(vault, output)
        if not orc.inside(op, vault) or not os.path.isfile(op):
            sys.exit("output 必须是库内已存在的文件：%s" % output)
        e["output"] = relpath(op, vault)
        if cell is not None:
            e["cell"] = cell
    if data:
        e["data"] = data
    if software:
        e["software"] = software
    if seed not in (None, ""):
        e["seed"] = str(seed)
    m["entries"][rid] = e


def data_fingerprints(vault, files):
    """[{path, sha256}] for --data files (must exist inside the vault)."""
    out = []
    for p in files or []:
        ap = in_vault(vault, p)
        if not orc.inside(ap, vault) or not os.path.isfile(ap):
            sys.exit("data 必须是库内已存在的文件：%s" % p)
        out.append({"path": relpath(ap, vault), "sha256": sha256(ap)})
    return out


def parse_cell(output, cell):
    """CSV cell 'ROW::COL' (row label in the first column, column header) -> dict; JSON keeps a dotted path."""
    if cell is None:
        return None
    if output and output.lower().endswith(".json"):
        return cell
    if "::" not in cell:
        sys.exit("CSV 的 --cell 写成 行标签::列名，例如 baseline::coef")
    row, col = cell.split("::", 1)
    return {"row": row.strip(), "col": col.strip()}


def cmd_results_register(a):
    vault = vault_of(a)
    proj = resolve_project(vault, getattr(a, "project", None))
    path, m = rmap(vault, project=proj, for_write=True)
    if a.id in m["entries"] and not a.replace:
        sys.exit("id 已存在：%s（要覆盖请加 --replace）" % a.id)
    if a.cell and not a.output:
        sys.exit("--cell 需要同时给出 --output")
    register(vault, m, a.id, a.value, a.label, a.se, a.n, a.source, a.script, a.note or "", a.no_source_reason, a.spec,
             origin="manual", output=a.output, cell=parse_cell(a.output, a.cell),
             data=data_fingerprints(vault, a.data), software=a.software, seed=a.seed, project=proj)
    save(path, m)
    orc.ledger_append(vault, "result_register", id=a.id, project=proj)
    e = m["entries"][a.id]
    if e.get("no_source_reason"):
        suffix = "  （诚实空值：%s）" % e["no_source_reason"]
    elif e.get("source"):
        suffix = ""
    else:
        suffix = "  （警告：没有 --source，无法追溯来源；若确无库内源文件请用 --no-source-reason 说明）"
    if not e.get("output"):
        suffix += "  （手填数值：终检前须由研究者 results confirm，或补 --output 后用 results verify 核对）"
    print("%s = %s%s" % (a.id, e["value"], suffix))
    warn_inputs(vault, e.get("script"), [d["path"] for d in e.get("data") or []] + [e.get("output") or ""])


def _ascii_slug(s, fallback):
    slug = re.sub(r"[^A-Za-z0-9\-]+", "_", (s or "").strip()).strip("_")
    if slug:
        return slug
    return "%s_%s" % (fallback, hashlib.sha1((s or "").encode("utf-8")).hexdigest()[:6])


def csv_cells(rows, prefix):
    """[(id, row_label, col_label, value)] for the non-empty data cells of a result CSV (shared by results import and refresh)."""
    header, seen, out = rows[0], set(), []
    for ri, r in enumerate(rows[1:], 1):
        if not r or not r[0].strip():
            continue
        rowkey = _ascii_slug(r[0], "r%d" % ri)
        for j in range(1, min(len(header), len(r))):
            if r[j].strip() == "":
                continue
            colkey = _ascii_slug(header[j], "c%d" % j)
            base_id = "%s.%s.%s" % (prefix, rowkey, colkey)
            rid, suffix = base_id, 2
            while rid in seen:
                rid = "%s_%d" % (base_id, suffix)
                suffix += 1
            seen.add(rid)
            out.append((rid, r[0].strip(), header[j].strip(), r[j].strip()))
    return out


def cmd_results_import(a):
    vault = vault_of(a)
    proj = resolve_project(vault, getattr(a, "project", None))
    path, m = rmap(vault, project=proj, for_write=True)
    csv_path = in_vault(vault, a.csv)
    if not os.path.isfile(csv_path):
        sys.exit("找不到 %s" % a.csv)
    with open(csv_path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if len(rows) < 2:
        sys.exit("CSV 至少需要表头和一行数据。")
    count = 0
    data = data_fingerprints(vault, a.data)
    specs = smap(vault, project=proj)[1]["entries"] if a.spec else None
    sha_cache = {}
    out_rel = os.path.relpath(csv_path, vault).replace(os.sep, "/")
    for rid, row, col, val in csv_cells(rows, a.prefix):
        register(vault, m, rid, val, "%s / %s / %s" % (a.prefix, row, col),
                 source=a.source or os.path.relpath(csv_path, vault), script=a.script, spec=a.spec,
                 origin="import", output=out_rel, cell={"row": row, "col": col},
                 data=data, software=a.software, seed=a.seed, project=proj, specs=specs, sha_cache=sha_cache)
        if a.stars:
            m["entries"][rid]["starred"] = True
        count += 1
    save(path, m)
    orc.ledger_append(vault, "result_import", prefix=a.prefix, count=count, project=proj)
    print("已登记 %d 个数值（前缀 %s）。" % (count, a.prefix))
    warn_inputs(vault, a.script, [d["path"] for d in data] + [out_rel])


def render_text(text, m):
    missing = []

    def sub(mo):
        e = m["entries"].get(mo.group(1))
        if e is None:
            missing.append(mo.group(1))
            return mo.group(0)
        val, fmt, num = e["value"], mo.group(2), num_of(e)
        if fmt == "sig":
            lv = sig_level(e, m)
            if lv is None:
                missing.append(mo.group(1) + ":sig")
                return mo.group(0)
            return SIG_TEXT[lv]
        if fmt and fmt.startswith("se"):
            se = None if e.get("refreshed") else to_float(e.get("se"))
            if se is None:
                missing.append(mo.group(1) + ":se")
                return mo.group(0)
            return ("%." + fmt[2:] + "f") % se if fmt[2:] else str(e["se"])
        if fmt and num is not None:
            if fmt.startswith("pct"):
                val = ("%." + (fmt[3:] or "1") + "f") % ((math.exp(num) - 1) * 100)
            elif fmt.startswith("c"):
                val = ("{:,.%sf}" % (fmt[1:] or "0")).format(num)  # thousands separator, e.g. c0 -> 28,002
            else:
                val = ("%." + fmt + "f") % num
        return val
    return PLACEHOLDER.sub(sub, text), missing


def cmd_results_render(a):
    vault = vault_of(a)
    _, m = rmap(vault, project=getattr(a, "project", None), files=[a.draft])
    out, missing = render_text(read_text(a.draft), m)
    if missing:
        sys.exit("以下 id 不在结果登记簿中（:sig 为无法判定显著性），未渲染：" + ", ".join(sorted(set(missing))))
    name = os.path.basename(a.draft)
    name = re.sub(r"\.md$", ".rendered.md", name, flags=re.I) if name.lower().endswith(".md") else name + ".rendered"
    # default output is an intermediate: _erc-tmp/ (deletable; never beside the draft in a core directory)
    target = a.output or os.path.join(str(vault), "_erc-tmp", name)
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out)
    print("已写入 %s" % target)


def bare_stats(text):
    t = _strip_frontmatter(strip_code(text))
    t = PLACEHOLDER.sub(" ", t)
    t = CITE_GROUP.sub(" ", t)
    t = re.sub(r"https?://\S+|\b(?:19|20)\d{2}\b", " ", t)
    t = re.sub(r"(?<![\d.])(?:(?:10|5|1)\s*%\s*(?:[、，,和及或]\s*)*)+(?=的?(?:统计|显著性)*水平)", " ", t)  # significance levels
    hits = []
    for i, line in enumerate(t.split("\n"), 1):
        s = line.lstrip()
        if s.startswith("#"):
            continue
        table = s.startswith("|")
        for mo in STAT_RE.finditer(line):
            if mo.group(1).replace(" ", "") not in SAFE_DECIMALS:
                hits.append((i, mo.group(1), table))
        if table:
            hits += [(i, mo.group(1), True) for mo in TABLE_INT_RE.finditer(line)]
    return hits


PCT_RE = re.compile(r"(?<![A-Za-z0-9_.])(\d+(?:\.\d+)?)\s*[%％]")


def log_point_slips(text, m):
    """A log-point coefficient b written as 100*b percent; the percentage change is (e^b-1)*100."""
    out = []
    for para in re.split(r"\r?\n\s*\r?\n", strip_code(text)):
        pcts = PCT_RE.findall(PLACEHOLDER.sub(" ", para))
        for mo in PLACEHOLDER.finditer(para):
            e = m["entries"].get(mo.group(1))
            b = num_of(e) if e else None
            if b is None or abs(b) > 3 or (mo.group(2) or "").startswith("pct") or abs(math.exp(b) - 1 - b) * 100 < 0.5:
                continue
            for s in pcts:
                tol = 0.5 * 10 ** -(len(s.split(".")[1]) if "." in s else 0)
                if abs(float(s) - 100 * abs(b)) <= tol:
                    out.append("{{res:%s}} = %s 被写成 %s%%；若因变量取对数，百分比变化应为 (e^b−1)×100 = %.1f%%，可用 {{res:%s:pct}}" % (
                        mo.group(1), e["value"], s, (math.exp(b) - 1) * 100, mo.group(1)))
    return out


SIG_CLAIM_RE = re.compile(r"(?<![\d.])(10|5|1)\s*[%％]\s*的?(?:统计|显著性)*水平(?:(?!不|未)[^。；，,]){0,6}显著")
NOTE_RE = re.compile(r"\s*(?:\*|_)*(?:注|资料来源|数据来源|Notes?)\s*[:：]", re.I)


def significance_slips(text, m):
    """(errors, warnings): hand-written significance wording against the ledger, sentence by sentence (prose only)."""
    errs, warns = [], []
    for no, para in prose_paragraphs(text):
        if NOTE_RE.match(para):
            continue
        for s in re.split(r"[。；！？]", para):
            phs = [(mo, m["entries"].get(mo.group(1))) for mo in PLACEHOLDER.finditer(s)]
            for mo, e in phs:
                if e is not None and mo.group(2) is None and star_level(e["value"]):
                    errs.append("第 %d 行起的段落：正文的 {{res:%s}} 会带出星号，改写成 {{res:%s:3}} 并用 {{res:%s:sig}} 写显著性" % ((no,) + (mo.group(1),) * 3))
            ents = [e for mo, e in phs if e is not None and mo.group(2) != "sig" and is_coef(e, m)]
            if not ents:
                continue
            real = {sig_level(e, m) for e in ents}
            claims = {int(c.group(1)) for c in SIG_CLAIM_RE.finditer(s) if not re.search(r"(?:未|没有|不)[^，,]{0,6}$", s[:c.start()])}
            ids = "、".join("%s=%s" % (e["id"], e["value"]) for e in ents)
            if claims and "至少" not in s:
                if claims - real:  # the level may belong to something without its own placeholder: then only warn
                    other = None in real or re.search(r"差异|第一阶段|一阶段|\[[^\]]*@", s)
                    (warns if other else errs).append("第 %d 行起的段落写“在%s水平上显著”，与登记值不符（%s）；改用 {{res:id:sig}} 或改正措辞" % (
                        no, "、".join("%d%%" % c for c in sorted(claims - real)), ids))
                elif real - claims - {0, None}:
                    warns.append("第 %d 行起的段落：句中系数的显著性水平不止手写的那一个，请核对（%s）" % (no, ids))
            elif "不显著" in s and all(star_level(e["value"]) for e in ents):
                warns.append("第 %d 行起的段落写“不显著”，但句中系数都带星号，请核对（%s）" % (no, ids))
    return errs, warns


def results_problems(vault, files, project=None):
    _, m = rmap(vault, project=project, files=files)
    errors, warns, sha_cache = [], [], {}
    for f in files:
        text, rel = read_text(f), relpath(f, vault)
        for mo in PLACEHOLDER.finditer(strip_code(text)):
            e = m["entries"].get(mo.group(1))
            if e is not None and e.get("stale"):
                warns.append("%s：%s 的登记值已过期（%s），须在稿件中改正" % (rel, mo.group(1), e["stale"].get("reason", "")))
            if e is None:
                errors.append("%s：{{res:%s}} 不在结果登记簿中" % (rel, mo.group(1)))
                continue
            if mo.group(2) == "sig" and sig_level(e, m) is None:
                errors.append("%s：{{res:%s:sig}} 无法判定显著性；整表都不显著时用 results import --stars 重新登记；手填的系数用 results register --se --replace 补标准误" % (rel, mo.group(1)))
            if e.get("source"):
                sp = os.path.join(vault, e["source"])
                if sp not in sha_cache:
                    sha_cache[sp] = sha256(sp) if os.path.isfile(sp) else None
                if sha_cache[sp] != e.get("source_sha256"):
                    warns.append("%s：%s 的来源文件 %s 已变化或缺失，登记值可能过期" % (rel, mo.group(1), e["source"]))
        warns += [rel + "：" + w for w in log_point_slips(text, m)]
        sig_e, sig_w = significance_slips(text, m)
        errors += [rel + "：" + x for x in sig_e]
        warns += [rel + "：" + x for x in sig_w]
        bs = bare_stats(text)
        tb = [h for h in bs if h[2]]
        if tb:
            errors.append("%s：表格中有 %d 处手写数字没有写成 {{res:id}}（例如第 %d 行的 %s）；表格与正文须引用同一登记 id" % (rel, len(tb), tb[0][0], tb[0][1]))
        bs = [h for h in bs if not h[2]]
        if bs:
            warns.append("%s：有 %d 处统计量没有链接到结果登记簿（例如第 %d 行的 %s）" % (rel, len(bs), bs[0][0], bs[0][1]))
    return sorted(set(errors)), sorted(set(warns))


# ------------------------------------------------------------------ results link (hand-written numbers -> {{res:id}})
LINK_COLS = ["line", "col", "text", "match", "choice", "candidates", "context"]
LINK_SE_RE = re.compile(r"\s*[（(]\s*(\d+\.\d+)\s*[）)]")


def _link_mask(text):
    """Same length and line breaks, with everything that is not a hand-written result blanked out."""
    blank = lambda mo: re.sub(r"[^\n]", " ", mo.group(0))
    t = re.sub(r"\A---\n.*?\n---(?=\n)", blank, text, flags=re.S)
    for rx in (r"`{3}.*?`{3}", r"<!--.*?-->", r"^#+\s*(?:参考文献|References).*", r"\$\$.*?\$\$"):
        t = re.sub(rx, blank, t, flags=re.S | re.M | re.I)
    for rx in (PLACEHOLDER, CITE_GROUP, re.compile(r"^#.*$", re.M), re.compile(r"https?://\S+"), re.compile(r"\$[^$\n]+\$")):
        t = rx.sub(blank, t)
    return t


def _link_numbers(line):
    """[(col, text)] of the results written in one line, sign included; years, percentages and thresholds left out."""
    out = []
    for mo in re.finditer(r"(?<![A-Za-z0-9_.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![A-Za-z0-9_])(?!\s*[%％])", line):
        s, i = mo.group(0), mo.start()
        if not mo.group(2) and "," not in s or s in SAFE_DECIMALS:
            continue
        if i and line[i - 1] in "-−" and not re.match(r"[\d.）)]", line[i - 2:i - 1]):
            i, s = i - 1, line[i - 1] + s
        out.append((i, s))
    return out


def link_rows(text, m, prefixes=None):
    ents = [e for k, e in sorted(m["entries"].items()) if not prefixes or any(k == p or k.startswith(p.rstrip(".") + ".") for p in prefixes)]
    cache = {}

    def index(dec, comma):
        """{text as printed: [(entry, placeholder format)]} at this number of decimals."""
        if (dec, comma) not in cache:
            d = cache[(dec, comma)] = {}
            for e in ents:
                v, se = num_of(e), None if e.get("refreshed") else to_float(e.get("se"))
                if v is not None:
                    d.setdefault((("{:,.%df}" if comma else "{:.%df}") % dec).format(v), []).append((e, "c%s" % (dec or "") if comma else str(dec)))
                if se is not None and not comma:
                    d.setdefault("%.*f" % (dec, se), []).append((e, "se%d" % dec))
        return cache[(dec, comma)]

    def cands(s):
        dec = len(s.split(".")[1]) if "." in s else 0
        return index(dec, "," in s).get(s.replace("−", "-"), []) if dec < 10 else []

    ph = lambda c: "{{res:%s:%s}}" % (c[0]["id"], c[1])
    lines, rows, se_of = _link_mask(text).split("\n"), [], {}
    src = text.split("\n")
    for i, ln in enumerate(lines):
        for col, s in _link_numbers(ln):
            rows.append({"line": i + 1, "col": col + 1, "text": s, "context": src[i][max(0, col - 25):col + len(s) + 15].strip()})
            at = LINK_SE_RE.match(ln, col + len(s))
            if not at and "|" in ln[:col] and i + 1 < len(lines):  # regression table: standard error in the cell below
                k = ln[:col].count("|")
                below = lines[i + 1].split("|")
                mo = LINK_SE_RE.fullmatch(below[k].rstrip()) if k < len(below) else None
                if mo and ln.split("|")[k].strip().startswith(s):
                    se_of[(i + 1, col + 1)] = (mo.group(1), i + 2, sum(len(x) + 1 for x in below[:k]) + mo.start(1) + 1)
            elif at:
                se_of[(i + 1, col + 1)] = (at.group(1), i + 1, at.start(1) + 1)
    at_pos, done = {(r["line"], r["col"]): r for r in rows}, set()
    for r in rows:
        cs = cands(r["text"])
        ln, c0 = lines[r["line"] - 1], r["col"] - 1
        if not re.search(r"[（(]\s*$", ln[:c0]):  # a standard error is written in brackets
            cs = [c for c in cs if not c[1].startswith("se")]
        r["match"] = r.get("match") or ("none" if not cs else "unique" if len(cs) == 1 else "multiple")
        r["candidates"] = " ; ".join("%s = %s" % (ph(c), c[0]["value"]) for c in cs[:8]) + (" ; …共 %d 个" % len(cs) if len(cs) > 8 else "")
        r.setdefault("choice", "")
        se = se_of.get((r["line"], r["col"]))
        if not se:
            continue
        dec = len(se[0].split(".")[1])
        hit = [c for c in cs if not c[1].startswith("se") and to_float(c[0].get("se")) is not None and "%.*f" % (dec, to_float(c[0]["se"])) == se[0]]
        if hit and len({(num_of(c[0]), to_float(c[0]["se"])) for c in hit}) == 1:  # one estimate, possibly registered under several ids
            r["match"], r["choice"] = "pair", ph(hit[0])
            s = at_pos.get(se[1:])
            if s:
                s["match"], s["choice"] = "pair", "{{res:%s:se%d}}" % (hit[0][0]["id"], dec)
    return rows


def link_apply(text, m, rows):
    """(new text, number replaced); exits without a result when a row no longer fits the draft or would change a number."""
    lines, bad, n = text.split("\n"), [], 0
    for r in sorted((r for r in rows if (r.get("choice") or "").strip()), key=lambda r: (int(r["line"]), -int(r["col"]))):
        i, c, s, ch = int(r["line"]) - 1, int(r["col"]) - 1, r["text"], r["choice"].strip()
        if i >= len(lines) or lines[i][c:c + len(s)] != s:
            bad.append("第 %s 行的 %s 已不在原位置（稿件改过，重新生成对照表）" % (r["line"], s))
            continue
        out, miss = render_text(ch, m)
        if miss or not PLACEHOLDER.fullmatch(ch):
            bad.append("第 %s 行：%s 不是台账里的占位符" % (r["line"], ch))
        elif out != s.replace("−", "-"):
            bad.append("第 %s 行：%s 渲染为 %s，与稿中的 %s 不同" % (r["line"], ch, out, s))
        else:
            lines[i] = lines[i][:c] + ch + lines[i][c + len(s):]
            n += 1
    if bad:
        sys.exit("没有写入任何改动：\n" + "\n".join(bad[:20]))
    return "\n".join(lines), n


def cmd_results_link(a):
    vault = vault_of(a)
    _, m = rmap(vault, project=getattr(a, "project", None), files=[a.draft])
    with open(a.draft, encoding="utf-8", newline="") as fh:
        raw = fh.read()
    crlf, text = "\r\n" in raw, raw.replace("\r\n", "\n")
    stem = os.path.splitext(os.path.basename(a.draft))[0]
    if a.apply:
        with open(a.apply, encoding="utf-8-sig", newline="") as fh:
            new, n = link_apply(text, m, list(csv.DictReader(fh)))
        if not n:
            print("对照表的 choice 列是空的，稿件未改。")
            return
        bdir = os.path.join(os.path.dirname(os.path.abspath(a.draft)), "versions")
        os.makedirs(bdir, exist_ok=True)
        bak = os.path.join(bdir, "%s-%s-before-link.md" % (stem, datetime.datetime.now().strftime("%Y%m%d-%H%M%S")))
        shutil.copyfile(a.draft, bak)
        with open(a.draft, "w", encoding="utf-8", newline="") as fh:
            fh.write(new.replace("\n", "\r\n") if crlf else new)
        print("已把 %d 处数字换成占位符（原稿备份 %s）；渲染后的数字与原稿相同。" % (n, bak))
        return
    rows = link_rows(text, m, a.prefix)
    out = a.output or os.path.join(str(vault), "_erc-tmp", stem + ".link.csv")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, LINK_COLS)
        w.writeheader()
        w.writerows(rows)
    c = Counter(r["match"] for r in rows)
    print("共 %d 处手写数字：系数与标准误同时对上、已填 choice 的 %d 处；单个候选 %d 处；多个候选 %d 处；台账里没有 %d 处。" % (
        len(rows), c["pair"], c["unique"], c["multiple"], c["none"]))
    print("已写入 %s。只对上一个数字可能是巧合，请核对后自行填 choice，再运行 results link DRAFT --apply。" % out)


def cmd_results_sample(a):
    _, m = rmap(vault_of(a), project=getattr(a, "project", None))
    nums = {k: e for k, e in m["entries"].items() if e.get("numeric") is not None}
    if not nums:
        print("结果登记簿中没有数值条目，无可抽查。")
        return
    seed, keys = sample_keys(nums, a.n, a.seed)
    skipped = len(m["entries"]) - len(nums)
    print("随机抽查 %d 个结果（seed=%d，可复现）。请研究者回到源文件或输出表，亲自核对数值与口径：" % (len(keys), seed)
          + ("（已跳过 %d 条非数值条目）" % skipped if skipped else ""))
    for k in keys:
        e = nums[k]
        print("- %s = %s %s source=%s cell=%s script=%s" % (k, e.get("value"), e.get("label", ""), e.get("source") or "-",
                                                         e.get("cell") or "-", e.get("script") or "-"))


def cmd_results_check(a):
    vault = vault_of(a)
    errors, warns = results_problems(vault, a.files, project=getattr(a, "project", None))
    print_findings(errors, warns)
    print("错误 %d，警告 %d。" % (len(errors), len(warns)))
    sys.exit(1 if errors else 0)


OUT_EXT = {".csv", ".tex", ".xlsx", ".xls", ".json", ".png", ".pdf", ".svg", ".eps", ".jpg", ".jpeg", ".tif", ".tiff",
           ".gph", ".html", ".rtf", ".docx"}
NO_CLEAN = ("03-data/raw", "meta", "02-literature", ".claude", ".agents")
TRASH_DIR = "_erc-trash"


def draft_scan(vault, project=None):
    """({id: ['rel:line', ...]} cited by {{res:id}}, {rel: text}) over the draft markdown of the project (or vault)."""
    cites, texts = {}, {}
    root = os.path.join(vault, orc.PROJECTS_DIR, project) if project else vault
    if not os.path.isdir(root):
        return cites, texts
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if not d.startswith((".", "_erc")) and d != "Templates"]
        for fn in fns:
            if not fn.lower().endswith(".md"):
                continue
            p = os.path.join(dp, fn)
            rel = relpath(p, vault)
            try:
                text = read_text(p)
            except OSError:
                continue
            texts[rel] = text
            fence = False
            for n, line in enumerate(text.split("\n"), 1):
                if line.lstrip().startswith("\x60" * 3):
                    fence = not fence
                    continue
                if not fence:
                    for mo in PLACEHOLDER.finditer(line):
                        cites.setdefault(mo.group(1), []).append("%s:%d" % (rel, n))
    return cites, texts


def cmd_results_refresh(a):
    """After a run of the analysis scripts: re-read every registered output, update changed numbers (old value kept in
    history), register new cells, drop or flag numbers whose cell is gone, and move outdated table/figure files to
    _erc-trash/<time>/ (only when results refresh --mark recorded the run start)."""
    vault = vault_of(a)
    proj = resolve_project(vault, getattr(a, "project", None))
    path, m = rmap(vault, project=proj, for_write=True)
    ents = m["entries"]
    if a.mark:
        t = time.time()
        m["run_started"] = datetime.datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")
        m["run_started_epoch"] = round(t, 3)
        if not a.dry_run:
            save(path, m)
        print("已记录运行起点 run_started = %s（脚本跑完后运行 results refresh）" % m["run_started"])
        return
    stamp = now()
    sel = lambda i: not a.prefix or i.startswith(a.prefix)
    rep = {"updated": [], "added": [], "unchanged": 0, "stale_deleted": [], "stale_kept": [], "files_moved": [],
           "files_skipped": False, "warnings": []}
    stale = {}
    sha_cache = {}

    def _sha(p):
        if p not in sha_cache:
            sha_cache[p] = sha256(p)
        return sha_cache[p]

    def touch_data(e):
        for d in e.get("data") or []:
            p = os.path.join(vault, d["path"])
            if os.path.isfile(p):
                d["sha256"] = _sha(p)

    def touch_source(e):
        if e.get("source") and os.path.isfile(os.path.join(vault, e["source"])):
            e["source_sha256"] = _sha(os.path.join(vault, e["source"]))

    def seen_cell(i, e, new, sync_source):
        e.pop("stale", None)
        touch_data(e)
        if str(e["value"]).strip() == new:
            rep["unchanged"] += 1
            if sync_source:
                touch_source(e)
            return
        e.setdefault("history", []).append({"value": e["value"], "replaced": stamp})
        o, n = to_float(e["value"]), to_float(new)
        flags = (["符号反转"] if o is not None and n is not None and o * n < 0 else []) + (
            ["显著性变化"] if star_level(e["value"]) != star_level(new) else [])
        rep["updated"].append({"id": i, "old": e["value"], "new": new, "flags": flags})
        e["value"], e["numeric"], e["refreshed"] = new, to_float(new), stamp
        e.pop("repro", None)
        e.pop("confirmed", None)
        touch_source(e)

    # 1. imported numbers: re-read each (output, prefix) group with the same slug logic as results import
    groups = {}
    for i, e in ents.items():
        if e.get("origin") == "import" and e.get("output"):
            groups.setdefault((e["output"], i.rsplit(".", 2)[0]), []).append(i)
    for (out, prefix), ids in sorted(groups.items()):
        p, cells = os.path.join(vault, out), None
        if os.path.isfile(p):
            with open(p, encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh))
            cells = {c[0]: c for c in csv_cells(rows, prefix)} if rows else {}
        sib = ents[ids[0]]
        for i in ids:
            if not sel(i):
                continue
            if cells is None:
                stale[i] = "输出文件不存在：%s" % out
            elif i in cells:
                seen_cell(i, ents[i], cells[i][3], True)
            else:
                stale[i] = "输出文件 %s 中已没有该单元格" % out
        for rid, row, col, val in (cells or {}).values():
            if rid in ids or not sel(rid):
                continue
            if rid in ents:
                rep["warnings"].append("%s 已被其他条目占用，未新增" % rid)
                continue
            n = {"id": rid, "value": val, "numeric": to_float(val), "label": "%s / %s / %s" % (prefix, row, col),
                 "se": None, "n": None, "note": "", "registered": stamp, "origin": "import", "output": out,
                 "cell": {"row": row, "col": col}}
            for k in ("spec", "source", "no_source_reason", "script", "software", "seed", "starred"):
                if k in sib:
                    n[k] = sib[k]
            n["data"] = [dict(d) for d in sib.get("data") or []]
            touch_data(n)
            touch_source(n)
            ents[rid] = n
            rep["added"].append(rid)

    # 2. hand-registered numbers that record an output file and a cell
    for i, e in list(ents.items()):
        if e.get("origin") == "import" or not sel(i) or not e.get("output") or e.get("cell") is None:
            continue
        new, err = read_output_value(vault, e)
        if err:
            stale[i] = err
        else:
            seen_cell(i, e, new.strip(), False)

    # 3. numbers whose cell is gone: still cited in a draft -> keep and flag; otherwise delete
    dirs = {os.path.dirname(os.path.join(vault, e["output"])) for i, e in ents.items() if e.get("output") and sel(i)}
    dirs |= {in_vault(vault, d) for d in a.outputs or []}
    cites, texts = draft_scan(vault, project=proj)
    for u in rep["updated"]:
        u["cited_in"] = [c for c in cites.get(u["id"], []) if "/versions/" not in c]
    for i, reason in sorted(stale.items()):
        if cites.get(i):
            since = (ents[i].get("stale") or {}).get("since", stamp)
            ents[i]["stale"] = {"since": since, "reason": reason}
            rep["stale_kept"].append({"id": i, "reason": reason, "cited_in": cites[i]})
        else:
            del ents[i]
            rep["stale_deleted"].append(i)

    # 4. outdated files -> _erc-trash/<time>/<vault-relative path>
    rs = m.get("run_started_epoch")
    if rs is None and m.get("run_started"):
        try:
            rs = datetime.datetime.fromisoformat(m["run_started"]).timestamp()
        except ValueError:
            rs = None
    if rs is None:
        rep["files_skipped"] = True
    else:
        registered = {os.path.normcase(os.path.abspath(os.path.join(vault, e["output"]))) for e in ents.values() if e.get("output")}
        lowered = [t.lower() for t in texts.values()]
        trash = os.path.join(vault, TRASH_DIR, datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        uniq = {os.path.normcase(os.path.abspath(d)): os.path.abspath(d) for d in dirs}
        for d in [uniq[k] for k in sorted(uniq)]:
            if not orc.inside(d, vault):
                rep["warnings"].append("目录在库外，已跳过：%s" % d)
                continue
            rel = relpath(d, vault).lower()
            if any(rel == x or rel.startswith(x + "/") for x in NO_CLEAN) or any(s.startswith("_erc") for s in rel.split("/")):
                rep["warnings"].append("受保护目录，已跳过：%s" % relpath(d, vault))
                continue
            if not os.path.isdir(d):
                continue
            for fn in sorted(os.listdir(d)):
                fp = os.path.join(d, fn)
                if not os.path.isfile(fp) or os.path.splitext(fn)[1].lower() not in OUT_EXT or os.path.getmtime(fp) >= rs - 2:
                    continue
                frel = relpath(fp, vault)
                if os.path.normcase(os.path.abspath(fp)) in registered:
                    rep["warnings"].append("%s 是登记的输出文件但本次运行未重新生成，未移动" % frel)
                elif any(fn.lower() in t for t in lowered):
                    rep["warnings"].append("%s 的文件名被稿件引用，未移动" % frel)
                else:
                    if not a.dry_run:
                        dst = os.path.join(trash, frel)
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        shutil.move(fp, dst)
                    rep["files_moved"].append(frel)
        if not a.dry_run:
            m.pop("run_started", None)
            m.pop("run_started_epoch", None)
    if not a.dry_run:
        save(path, m)
        orc.ledger_append(vault, "results_refresh", updated=len(rep["updated"]), added=len(rep["added"]),
                          unchanged=rep["unchanged"], stale_deleted=len(rep["stale_deleted"]),
                          stale_kept=len(rep["stale_kept"]), files_moved=len(rep["files_moved"]))
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        tag = "（预演，未写入）" if a.dry_run else ""
        print("刷新完成%s：更新 %d，新增 %d，未变 %d，过期已删除 %d，过期仍被引用 %d，移入回收区 %d。" % (
            tag, len(rep["updated"]), len(rep["added"]), rep["unchanged"], len(rep["stale_deleted"]),
            len(rep["stale_kept"]), len(rep["files_moved"])))
        for u in rep["updated"]:
            print("更新  %s  %s -> %s%s%s" % (u["id"], u["old"], u["new"], "".join("【%s】" % f for f in u["flags"]),
                  "；核对正文解释：" + ", ".join(u["cited_in"]) if u["cited_in"] else ""))
        for i in rep["added"]:
            print("新增  %s" % i)
        for i in rep["stale_deleted"]:
            print("删除  %s（来源单元格已消失，没有稿件引用）" % i)
        for s in rep["stale_kept"]:
            print("过期  %s：%s；仍被引用，须在稿件中改正：%s" % (s["id"], s["reason"], ", ".join(s["cited_in"])))
        for f in rep["files_moved"]:
            print("移动  %s -> %s/<时间>/%s" % (f, TRASH_DIR, f))
        for w in rep["warnings"]:
            print("警告  " + w)
        if rep["files_skipped"]:
            print("未做文件清理：没有 run_started。下次整批跑脚本前先运行 results refresh --mark。")
    sys.exit(1 if rep["stale_kept"] else 0)

# ------------------------------------------------------------------ inputs a script reads but the ledger does not record
_DATA_FILE = r"[\"']([^\"'\n]*\.(?:csv|tsv|dta|parquet|feather|rds|rdata|xlsx?|sav|sas7bdat))[\"']"
READ_CALL_RE = re.compile(r"\b(?:read[\w.]*|fread|load|open|scan_\w+)\s*\([^;\n]{0,200}?" + _DATA_FILE + r"(\s*,\s*(?:mode\s*=\s*)?[\"'][wax])?", re.I)
STATA_READ_RE = re.compile(r"^\s*(?:(?:qui\w*|cap\w*)\s+)*(?:use|import|insheet|append|merge|joinby)\b[^\n]*?" + _DATA_FILE, re.I | re.M)


def undeclared_inputs(vault, script, declared):
    """Data files a script visibly reads whose names are not among the declared ones (literal file names only, best effort)."""
    p = in_vault(vault, script)
    if not os.path.isfile(p):
        return []
    text = read_text(p)
    if p.lower().endswith(".do"):
        names = STATA_READ_RE.findall(re.sub(r"^\s*(?:\*|//).*$", "", text, flags=re.M))
    else:
        names = [n for n, w in READ_CALL_RE.findall(re.sub(r"^\s*#.*$", "", text, flags=re.M)) if not w]
    have = {os.path.basename(d).lower() for d in declared}
    names = {re.split(r"[\\/]", n)[-1] for n in names}
    return sorted(n for n in names if n.lower() not in have and not re.search(r"[{}%$*`]", n))


def warn_inputs(vault, script, declared):
    miss = undeclared_inputs(vault, script, declared) if script else []
    if miss:
        print("警告  脚本 %s 读取了未登记的输入：%s（用 --data 逐个补上，否则这些文件变了核对不出来）" % (script, "、".join(miss)))


# ------------------------------------------------------------------ reproducibility (re-read or re-run, then compare)
REPRO_OK = {"reproduced", "within_tolerance", "waived"}


def repro_state(e):
    """Stored status; "matches_output" when the number was only compared with the output file on disk, not re-run."""
    r = e.get("repro") or {}
    return "matches_output" if r.get("status") in ("reproduced", "within_tolerance") and not r.get("rerun") else r.get("status")


STATA_NAMES = ("stata-mp", "stata-se", "stata", "StataMP-64", "StataSE-64", "Stata-64", "StataMP", "StataSE")


def read_output_value(vault, e):
    """(value_string, None) read again from e['output'] at e['cell'], or (None, reason)."""
    p = os.path.join(vault, e["output"])
    if not os.path.isfile(p):
        return None, "输出文件不存在：%s" % e["output"]
    cell = e.get("cell")
    if p.lower().endswith(".json"):
        try:
            obj = json.loads(read_text(p))
        except ValueError:
            return None, "输出文件不是合法 JSON：%s" % e["output"]
        for k in str(cell or "").split("."):
            if isinstance(obj, list) and k.isdigit() and int(k) < len(obj):
                obj = obj[int(k)]
            elif isinstance(obj, dict) and k in obj:
                obj = obj[k]
            else:
                return None, "JSON 中找不到 %s" % cell
        return str(obj), None
    if not isinstance(cell, dict):
        return None, "缺少单元格定位（cell）"
    with open(p, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return None, "输出文件为空：%s" % e["output"]
    header = [h.strip() for h in rows[0]]
    if cell.get("col") not in header:
        return None, "输出文件中没有列 %s" % cell.get("col")
    j = header.index(cell["col"])
    for r in rows[1:]:
        if r and r[0].strip() == cell.get("row"):
            return (r[j].strip() if j < len(r) else ""), None
    return None, "输出文件中没有行 %s" % cell.get("row")


def compare_values(old, new, rtol, atol):
    """reproduced | within_tolerance | different"""
    if str(old).strip() == str(new).strip():
        return "reproduced"
    a, b = to_float(old), to_float(new)
    if a is None or b is None or star_level(old) != star_level(new):
        return "different"
    if a == b:
        return "reproduced"
    as_int = lambda s: re.fullmatch(r"[+-]?[\d,]+", str(s).strip()) is not None
    if as_int(old) and as_int(new):
        return "different"  # counts (N, clusters) must match exactly
    return "within_tolerance" if abs(a - b) <= atol + rtol * abs(a) else "different"


def data_drift(vault, e):
    """Recorded input data files whose SHA256 changed or that are missing."""
    out = []
    for d in e.get("data") or []:
        p = os.path.join(vault, d["path"])
        if not os.path.isfile(p):
            out.append("%s 缺失" % d["path"])
        elif sha256(p) != d.get("sha256"):
            out.append("%s 已变化" % d["path"])
    return out


def runner_for(script):
    """argv prefix that runs a script, or None when the interpreter is not installed."""
    ext = os.path.splitext(script)[1].lower()
    if ext == ".py":
        return [sys.executable]
    if ext == ".r":
        exe = shutil.which("Rscript")
        return [exe] if exe else None
    if ext == ".do":
        exe = os.environ.get("ERC_STATA") or next((shutil.which(n) for n in STATA_NAMES if shutil.which(n)), None)
        if not exe:
            return None
        return [exe, "/e" if os.name == "nt" else "-b", "do"]
    return None


def select_entries(m, a):
    ents = m["entries"]
    if a.id:
        if a.id not in ents:
            sys.exit("id 不在结果登记簿中：%s" % a.id)
        return [a.id]
    if a.prefix:
        return sorted(k for k in ents if k == a.prefix or k.startswith(a.prefix + "."))
    if a.all:
        return sorted(ents)
    sys.exit("results verify 需要 --id、--prefix 或 --all 之一（核对全部登记项用 --all）")


def cmd_results_verify(a):
    vault = vault_of(a)
    proj = resolve_project(vault, getattr(a, "project", None))
    path = project_ledger(vault, RES_REL, proj, for_write=True)
    if not a.rerun:
        orc.hold_lock(path)
    m = load(path, {"version": 1, "entries": {}})
    ids = select_entries(m, a)
    run_fail = {}
    if a.rerun:
        scripts = sorted({m["entries"][i]["script"] for i in ids if m["entries"][i].get("script")})
        plan = []
        for s in scripts:
            r = runner_for(s)
            plan.append((s, r + [s] if r else None))
        if not a.yes:
            print("将在库根目录运行以下脚本（加 --yes 才会执行；须研究者同意）：")
            for s, argv in plan:
                print("  " + (" ".join(argv) if argv else "%s  （找不到解释器，将标为 unverifiable）" % s))
            sys.exit(2)
        import subprocess
        started = time.time() - 2  # outputs older than this were not written by the re-run
        for s, argv in plan:
            if not argv:
                run_fail[s] = "找不到运行 %s 的解释器（Stata 可用环境变量 ERC_STATA 指定）" % s
                continue
            try:
                cp = subprocess.run(argv, cwd=vault, timeout=a.timeout, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if cp.returncode != 0:
                    run_fail[s] = "脚本 %s 退出码 %d" % (s, cp.returncode)
            except subprocess.TimeoutExpired:
                run_fail[s] = "脚本 %s 超时（%d 秒）" % (s, a.timeout)
            print("已运行 %s%s" % (s, "（失败）" if s in run_fail else ""))
        orc.hold_lock(path)  # only now: the scripts may register results themselves
        m = load(path, m)
        ids = select_entries(m, a)
    counts, shas = Counter(), {}
    for i in ids:
        e = m["entries"][i]
        if (e.get("repro") or {}).get("status") == "waived":
            counts["waived"] += 1
            continue
        drift = data_drift(vault, e)
        if drift:
            st, note = "different", "数据指纹不符：" + "；".join(drift)
        elif e.get("script") in run_fail:
            st, note = ("unverifiable" if "解释器" in run_fail[e["script"]] else "different"), run_fail[e["script"]]
        elif not e.get("output"):
            st, note = "unverifiable", "没有记录输出文件（手填数值）"
        elif a.rerun and e.get("script") and os.path.getmtime(os.path.join(vault, e["output"])) < started:
            st, note = "unverifiable", "输出文件未被脚本更新（可能脚本出错或不产生该文件）：%s" % e["output"]
        else:
            new, err = read_output_value(vault, e)
            if err:
                st, note = "different", err
            else:
                st = compare_values(e["value"], new, a.rtol, a.atol)
                note = "" if st == "reproduced" else "登记 %s，现为 %s" % (e["value"], new)
        s = e.get("script")
        if s and s not in shas:
            sp = os.path.join(vault, s)
            shas[s] = sha256(sp) if os.path.isfile(sp) else None
        rerun = bool(a.rerun and s)
        if not rerun and st in ("reproduced", "within_tolerance"):
            if repro_state(e) == st and s and e["repro"].get("script_sha256") == shas[s]:
                rerun = True  # already re-run with this very script and data, same outcome
            elif st == "reproduced":
                st = "matches_output"
        e["repro"] = {"status": st, "checked": now(), "note": note, "rerun": rerun}
        if rerun:
            e["repro"]["script_sha256"] = shas[s]
        counts[st] += 1
        if st not in ("reproduced", "matches_output") and not a.json:
            print("%-16s %s  %s" % (st, i, note))
    save(path, m)
    orc.ledger_append(vault, "results_verify", n=len(ids), rerun=bool(a.rerun), **{k: v for k, v in counts.items()})
    if a.json:
        print(json.dumps({i: m["entries"][i].get("repro") for i in ids}, ensure_ascii=False, indent=2))
    else:
        seen = {}
        for i in ids:
            e = m["entries"][i]
            if e.get("script"):
                seen.setdefault(e["script"], set()).update([d["path"] for d in e.get("data") or []] + [e.get("output") or ""])
        for s in sorted(seen):
            warn_inputs(vault, s, seen[s])
    print("核对 %d 条：%s" % (len(ids), "，".join("%s %d" % kv for kv in sorted(counts.items())) or "无"))
    if counts["matches_output"] and not a.json:
        print("matches_output = 与现有输出文件一致，但没有重跑脚本；要证明可复现，用 results verify --rerun。")
    sys.exit(1 if counts["different"] else 0)


def cmd_results_confirm(a):
    vault = vault_of(a)
    proj = resolve_project(vault, getattr(a, "project", None))
    path, m = rmap(vault, project=proj, for_write=True)
    if a.id not in m["entries"]:
        sys.exit("id 不在结果登记簿中：%s" % a.id)
    if not (a.note or "").strip():
        sys.exit("必须用 --note 写明研究者如何核对了这个数值。")
    m["entries"][a.id]["confirmed"] = {"note": a.note.strip(), "ts": now()}
    save(path, m)
    orc.ledger_append(vault, "result_confirm", id=a.id)
    print("%s 已由研究者确认。" % a.id)


def cmd_results_waive(a):
    vault = vault_of(a)
    proj = resolve_project(vault, getattr(a, "project", None))
    path, m = rmap(vault, project=proj, for_write=True)
    if a.id not in m["entries"]:
        sys.exit("id 不在结果登记簿中：%s" % a.id)
    if not (a.reason or "").strip():
        sys.exit("必须用 --reason 写明无法重跑的原因（如保密数据）。")
    m["entries"][a.id]["repro"] = {"status": "waived", "checked": now(), "note": a.reason.strip()}
    save(path, m)
    orc.ledger_append(vault, "result_waive", id=a.id)
    print("%s 已标为免于重跑（waived）。" % a.id)


def repro_problems(vault, files, project=None):
    """results_reproduced: ids cited by {{res:id}} in the files (all ledger entries when the files cite none)."""
    _, m = rmap(vault, project=project, files=files)
    ids = set()
    for f in files:
        ids |= {mo.group(1) for mo in PLACEHOLDER.finditer(strip_code(read_text(f)))}
    if not ids:
        ids = set(m["entries"])
    errors = []
    for i in sorted(ids):
        e = m["entries"].get(i)
        if e is None:
            continue  # results_linked reports unknown ids
        st = repro_state(e)
        if st == "waived":
            continue
        drift = data_drift(vault, e)
        if st == "different":
            errors.append("%s：重跑核对结果不一致（%s）" % (i, (e.get("repro") or {}).get("note", "")))
        elif drift:
            errors.append("%s：数据指纹不符（%s），须重新 results verify" % (i, "；".join(drift)))
        elif st in REPRO_OK:
            continue
        elif e.get("confirmed"):
            continue
        elif st == "matches_output":
            errors.append("%s：只与现有输出文件一致，尚未重跑；用 results verify --rerun --yes，无法重跑的（如保密数据）由研究者 results waive" % i)
        elif e.get("origin") == "import" or e.get("output"):
            errors.append("%s：尚未用 results verify 核对" % i)
        else:
            errors.append("%s：手填数值，须研究者 results confirm 或补输出文件后 results verify" % i)
    return errors, []


# ------------------------------------------------------------------ specification ledger (every estimate run, reported or not)
SPEC_REL = os.path.join("Meta", "spec-ledger.json")
SPEC_PURPOSES = ("baseline", "robustness", "heterogeneity", "mechanism", "placebo", "exploration")
SPEC_FIELDS = ("outcome", "treatment", "controls", "fe", "cluster", "sample", "estimator", "estimate", "se", "p", "n", "note")


def smap(vault, project=None, files=None, for_write=False):
    path = project_ledger(vault, SPEC_REL, project, files, for_write)
    if for_write:
        orc.hold_lock(path)
    return path, load(path, {"version": 1, "entries": {}})


def cmd_spec_log(a):
    vault = vault_of(a)
    proj = resolve_project(vault, getattr(a, "project", None))
    path, m = smap(vault, project=proj, for_write=True)
    if not ID_RE.match(a.id):
        sys.exit("id 只能含字母数字、下划线、点、冒号、连字符：%s" % a.id)
    if a.id in m["entries"] and not a.replace:
        sys.exit("规格 id 已存在：%s（要覆盖请加 --replace）" % a.id)
    e = {"id": a.id, "purpose": a.purpose, "planned": a.planned, "registered": now()}
    for f in SPEC_FIELDS:
        v = getattr(a, f)
        if v not in (None, ""):
            e[f] = to_float(v) if f in ("estimate", "se", "p") and to_float(v) is not None else v
    if a.script:
        ap = in_vault(vault, a.script)
        if not orc.inside(ap, vault) or not os.path.isfile(ap):
            sys.exit("script 必须是库内已存在的文件：%s" % a.script)
        e["script"], e["script_sha256"] = relpath(ap, vault), sha256(ap)
    m["entries"][a.id] = e
    save(path, m)
    orc.ledger_append(vault, "spec_log", id=a.id, purpose=a.purpose)
    print("已登记规格 %s（%s%s）" % (a.id, a.purpose, "，预设" if a.planned else "，非预设"))


def spec_summary(vault, project=None):
    _, sm = smap(vault, project=project)
    _, rm = rmap(vault, project=project)
    specs = sm["entries"]
    linked = {}
    for rid, e in rm["entries"].items():
        if e.get("spec"):
            linked.setdefault(e["spec"], []).append(rid)
    reported = [s for k, s in specs.items() if k in linked]

    def sig_share(rows):
        ps = [s["p"] for s in rows if isinstance(s.get("p"), (int, float))]
        return (round(sum(p < 0.10 for p in ps) / len(ps), 3), len(ps)) if ps else (None, 0)
    share_all, n_all = sig_share(specs.values())
    share_rep, n_rep = sig_share(reported)
    rep = {"logged": len(specs), "reported": len(reported), "unreported": len(specs) - len(reported),
           "by_purpose": dict(Counter(s.get("purpose") for s in specs.values())),
           "reported_unplanned": sorted(s["id"] for s in reported if not s.get("planned")),
           "sig_share_all": share_all, "sig_share_reported": share_rep,
           "dangling_results": sorted(r for k, rs in linked.items() if k not in specs for r in rs)}
    warns = []
    if rep["dangling_results"]:
        warns.append("结果登记簿中 %d 个数值指向不存在的规格：%s" % (
            len(rep["dangling_results"]), ", ".join(rep["dangling_results"][:5])))
    return rep, warns


def cmd_spec_summary(a):
    rep, warns = spec_summary(vault_of(a), project=getattr(a, "project", None))
    if a.json:
        print(json.dumps(dict(rep, warnings=warns), ensure_ascii=False, indent=2))
        return
    print("规格账本：共试 %d 个，报告 %d 个，未报告 %d 个；按用途 %s" % (
        rep["logged"], rep["reported"], rep["unreported"], rep["by_purpose"] or "{}"))
    print("p<0.10 占比：全部 %s，已报告 %s" % (rep["sig_share_all"], rep["sig_share_reported"]))
    print_findings([], warns)


# ------------------------------------------------------------------ questions
def open_questions(text):
    t = strip_code(text)
    out = []
    for mo in Q_RE.finditer(t):
        if not re.match(r"\s*⟦答：", t[mo.end():mo.end() + 12]):
            out.append(mo.group(1).strip())
    return out


def cmd_questions(a):
    vault = vault_of(a)
    total = 0
    for f in a.files:
        for q in open_questions(read_text(f)):
            total += 1
            print("%s：⟦问：%s⟧" % (relpath(f, vault), q))
    print("未回答 %d 个。" % total)
    sys.exit(1 if total else 0)


# ------------------------------------------------------------------ refine
def paper_dir(args, vault):
    proj = getattr(args, "project", None)
    if proj:
        pdir = os.path.join(vault, orc.PROJECTS_DIR, proj)
    else:
        ap = orc.active_project(vault)
        if not ap:
            sys.exit("没有进行中的项目；用 --project <项目目录名> 指定。")
        pdir = os.path.dirname(ap[0])
    return os.path.join(pdir, "paper")


def parse_scores(s):
    out = {}
    for part in (s or "").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            try:
                out[k.strip()] = float(v)
            except ValueError:
                sys.exit("评分必须是数字：%s" % part)
    return out


def parse_metrics(s):
    """Parse 'hedge=11,errors=0,clarity:max=4.2' -> {key: (float_val, 'min'|'max')}."""
    out = {}
    for part in (s or "").split(","):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k = k.strip()
        direction = "min"
        if k.endswith(":max"):
            k, direction = k[:-4].strip(), "max"
        elif k.endswith(":min"):
            k, direction = k[:-4].strip(), "min"
        try:
            out[k] = (float(v), direction)
        except ValueError:
            sys.exit("指标必须是数字：%s" % part)
    return out


def _metric_guard(prev_m, cur_m):
    """Compare shared measurable metrics. Returns ('REVERT'|'KEEP'|'TIE', detail) or (None, '')."""
    shared = sorted(set(prev_m) & set(cur_m))
    if not shared:
        return None, ""
    regressed, improved = [], []
    for k in shared:
        pv, pd = prev_m[k]
        cv, cd = cur_m[k]
        direction = cd or pd or "min"
        if direction == "max":
            if cv < pv:
                regressed.append("%s %.3g→%.3g" % (k, pv, cv))
            elif cv > pv:
                improved.append("%s %.3g→%.3g" % (k, pv, cv))
        else:
            if cv > pv:
                regressed.append("%s %.3g→%.3g" % (k, pv, cv))
            elif cv < pv:
                improved.append("%s %.3g→%.3g" % (k, pv, cv))
    if regressed:
        return "REVERT", "客观指标退步（%s）" % "，".join(regressed)
    if improved:
        return "KEEP", "客观指标改善（%s）" % "，".join(improved)
    return "TIE", "客观指标无变化（%s）" % "，".join(shared)


def decide(prev, cur):
    """Accept a revision only if Fatal did not increase, no measurable metric regressed, AND either Major
    strictly decreased, measurable metrics improved, or Major is equal and total score is not lower."""
    pm, cm = prev.get("metrics") or {}, cur.get("metrics") or {}
    m_verdict, m_detail = _metric_guard(pm, cm)
    if m_verdict == "REVERT":
        return "revert", m_detail
    if cur["fatal"] > prev["fatal"]:
        return "revert", "Fatal 数增加（%d → %d）" % (prev["fatal"], cur["fatal"])
    if set(prev["scores"]) != set(cur["scores"]):
        diff = sorted(set(prev["scores"]) ^ set(cur["scores"]))
        return "revert", "两次评审的评分维度不一致，无法比较：" + ", ".join(diff)
    drops = [k for k in prev["scores"] if prev["scores"][k] - cur["scores"][k] >= 2]
    if drops:
        return "revert", "维度分下降 ≥2：" + ", ".join(drops)
    if cur["major"] < prev["major"]:
        suffix = "；" + m_detail if m_verdict == "KEEP" else ""
        return "accept", "Fatal 未增加，Major 减少（%d → %d）%s" % (prev["major"], cur["major"], suffix)
    if m_verdict == "KEEP" and cur["major"] == prev["major"]:
        return "accept", "Fatal 与 Major 未增加，" + m_detail
    if cur["major"] == prev["major"] and cur["scores"] and sum(cur["scores"].values()) >= sum(prev["scores"].values()):
        return "accept", "Fatal 与 Major 未增加，总分不低于上一采用版"
    return "revert", "没有可确认的改进（Fatal %d → %d，Major %d → %d）" % (prev["fatal"], cur["fatal"], prev["major"], cur["major"])


def cmd_refine_start(a):
    vault = vault_of(a)
    pd = paper_dir(a, vault)
    src = os.path.abspath(a.draft)
    if not os.path.isfile(src):
        sys.exit("找不到 %s" % a.draft)
    v0 = os.path.join(pd, "versions", "v0.md")
    if os.path.exists(v0):
        sys.exit("v0 已存在：%s" % v0)
    os.makedirs(os.path.dirname(v0), exist_ok=True)
    with open(src, "rb") as fi, open(v0, "wb") as fo:
        fo.write(fi.read())
    save(os.path.join(pd, "reviews.json"), {"current": "v0", "rounds": []})
    orc.ledger_append(vault, "refine_start", draft=relpath(src, vault))
    print("已保存 %s。先对 v0 做一次独立评审，再用 refine record --version v0 登记基线。" % os.path.relpath(v0, vault))


def cmd_refine_record(a):
    vault = vault_of(a)
    pd = paper_dir(a, vault)
    rp = os.path.join(pd, "reviews.json")
    orc.hold_lock(rp)
    st = load(rp, None)
    if st is None:
        sys.exit("先运行 refine start。")
    ver = re.sub(r"\.md$", "", os.path.basename(a.version))
    if not os.path.isfile(os.path.join(pd, "versions", ver + ".md")):
        sys.exit("找不到 versions/%s.md" % ver)
    if any(r["version"] == ver for r in st["rounds"]):
        sys.exit("%s 已登记过评审。" % ver)
    # Two ways to report counts. Direct (--fatal/--major): a fresh independent count. Checklist
    # (--carried-* / --new-*): the reviewer re-checks the baseline's numbered issues and lists new ones, so
    # the counts are comparable across rounds even when a different reviewer instance does the re-review.
    direct = a.fatal is not None or a.major is not None
    checklist = any(x is not None for x in (a.carried_fatal, a.carried_major, a.new_fatal, a.new_major))
    if direct and checklist:
        sys.exit("直接计数（--fatal/--major）与清单计数（--carried-*/--new-*）只能二选一。")
    if direct:
        if a.fatal is None or a.major is None:
            sys.exit("直接计数需要同时给出 --fatal 和 --major。")
        if st["rounds"]:
            sys.exit("复评必须按基线清单复核：请用 --carried-fatal/--carried-major（可加 --new-*），直接计数只用于基线。")
    elif checklist:
        if a.carried_fatal is None or a.carried_major is None:
            sys.exit("清单计数需要同时给出 --carried-fatal 和 --carried-major（可加 --new-fatal / --new-major）。")
        if not st["rounds"]:
            sys.exit("基线没有可复核的上一轮清单，请用 --fatal/--major 直接计数。")
    else:
        sys.exit("给出 --fatal 和 --major，或给出 --carried-fatal 和 --carried-major（可加 --new-fatal / --new-major）。")
    for name, val in (("fatal", a.fatal), ("major", a.major), ("minor", a.minor), ("carried-fatal", a.carried_fatal),
                      ("carried-major", a.carried_major), ("new-fatal", a.new_fatal), ("new-major", a.new_major)):
        if val is not None and val < 0:
            sys.exit("--%s 不能为负数：%d" % (name, val))
    base = next((r for r in st["rounds"] if r["version"] == st["current"]), None)
    cite_delta = None
    if base:
        # a revision that adds, drops or swaps citations is re-checked before it can be adopted: every key
        # the new version adds must already be verified or confirmed (keys carried over were checked earlier)
        vfile = os.path.join(pd, "versions", ver + ".md")
        old = set(draft_keys(read_text(os.path.join(pd, "versions", base["version"] + ".md"))))
        new = set(draft_keys(read_text(vfile)))
        cite_delta = {"added": sorted(new - old), "removed": sorted(old - new)}
        if cite_delta["added"]:
            _, cm = cmap(vault)
            errs = [x for x in cite_problems(vault, [vfile], True, cm["entries"])[0]
                    if any("@%s " % k in x for k in cite_delta["added"])]
            if errs:
                print_findings(errs, [])
                sys.exit("%s 新增的引文没有通过核验；先 cite add / cite verify（或研究者 cite confirm），再登记本轮评审。" % ver)
    if checklist:
        if a.carried_fatal > base["fatal"] or a.carried_major > base["major"]:
            sys.exit("carried 不能超过基线（%s）的条数：Fatal %d、Major %d。" % (base["version"], base["fatal"], base["major"]))
        a.fatal = a.carried_fatal + (a.new_fatal or 0)
        a.major = a.carried_major + (a.new_major or 0)
    metrics = parse_metrics(getattr(a, "metrics", ""))
    rec = {"version": ver, "fatal": a.fatal, "major": a.major, "minor": a.minor, "scores": parse_scores(a.scores),
           "method": "checklist" if checklist else "direct", "note": a.note or "", "ts": now()}
    if metrics:
        rec["metrics"] = metrics
    if cite_delta and (cite_delta["added"] or cite_delta["removed"]):
        rec["citations"] = cite_delta
    if checklist:
        rec["carried"] = {"fatal": a.carried_fatal, "major": a.carried_major}
        rec["new"] = {"fatal": a.new_fatal or 0, "major": a.new_major or 0}
    if not st["rounds"]:
        rec["decision"], rec["reason"], rec["verdict"] = "baseline", "基线", "BASELINE"
        st["current"] = ver
    else:
        rec["decision"], rec["reason"] = decide(base, rec)
        mv, _ = _metric_guard(base.get("metrics") or {}, rec.get("metrics") or {})
        if rec["decision"] == "accept":
            rec["verdict"] = "KEEP"
            st["current"] = ver
        else:
            rec["verdict"] = "TIE" if mv == "TIE" and rec["fatal"] == base["fatal"] and rec["major"] == base["major"] else "REVERT"
    st["rounds"].append(rec)
    save(rp, st)
    orc.ledger_append(vault, "refine_record", version=ver, decision=rec["decision"], verdict=rec.get("verdict", ""), fatal=a.fatal, major=a.major)
    print("%s：%s [%s]（%s）。当前采用版本：%s。" % (ver, rec["decision"], rec.get("verdict", ""), rec["reason"], st["current"]))
    if len(st["rounds"]) >= 3 and all(r.get("decision") == "revert" for r in st["rounds"][-2:]):
        print("提示：连续 2 轮无实质改进（diminishing returns），可考虑停步并交研究者在 C4 裁决。")
    if rec.get("citations"):
        print("本轮引文变动：新增 %s；删除 %s。" % (", ".join(rec["citations"]["added"]) or "无",
                                                   ", ".join(rec["citations"]["removed"]) or "无"))
    if rec["decision"] == "revert":
        print("请回退到 %s，不要在被回退的版本上继续改。" % st["current"])


def cmd_refine_status(a):
    vault = vault_of(a)
    st = load(os.path.join(paper_dir(a, vault), "reviews.json"), None)
    if not st:
        sys.exit("没有精修记录。")
    print("当前采用：%s  已精修 %d 轮" % (st["current"], max(len(st["rounds"]) - 1, 0)))
    for r in st["rounds"]:
        print("  %-4s %-9s Fatal %d Major %d Minor %d  %s" % (r["version"], r["decision"], r["fatal"], r["major"], r["minor"], r["reason"]))
    pd = paper_dir(a, vault)
    final, cur = os.path.join(pd, "final.md"), os.path.join(pd, "versions", st["current"] + ".md")
    if os.path.isfile(final) and os.path.isfile(cur):
        fk, ck = set(draft_keys(read_text(final))), set(draft_keys(read_text(cur)))
        if fk != ck:
            print("注意：final.md 的引文与采用版 %s 不同（新增 %s；删除 %s），这些改动没有经过复评；终检前运行 cite check --strict。" % (
                st["current"], ", ".join(sorted(fk - ck)) or "无", ", ".join(sorted(ck - fk)) or "无"))


# ------------------------------------------------------------------ stage checks (used by orchestrator.verify)
CLAIM_TAG_RE = re.compile(r"<!--\s*claim:\s*([A-Za-z0-9_-]+)\s*-->")
OUTLINE_CLAIM_ROW_RE = re.compile(r"^\|\s*(C[A-Za-z0-9_-]+)\s*\|([^\n]+)", re.M)
CAUSAL_VERB_RE = re.compile(r"(导致|致使|引起|显著提高|显著降低|显著促进|显著抑制|因果效应|\bcauses?\b|\binduces?\b|\bdrives?\b)", re.I)
PRIORITY_OVERCLAIM_RE = re.compile(
    r"(首次(提出|发现|揭示|证明|检验|构建|测算)|填补了.{0,16}空白|\bwe are the first\b|\bfirst to (?:show|demonstrate|prove|estimate)\b|\bstate-of-the-art\b)",
    re.I,
)
SIG_OVERCLAIM_RE = re.compile(
    r"(统计上?显著|显著(?:提高|降低|促进|抑制|增加|减少|改善|恶化|相关)|\bstatistically significant\b)",
    re.I,
)
EVIDENCE_HINT_RE = re.compile(r"(\{\{res:|表\s*\d|图\s*\d|Table\s+\d|Figure\s+\d|\bp\s*[<≤=]\s*0\.\d|\bt\s*=\s*-?\d|\d+\.\d+\s*%)", re.I)


def claim_limited_to_association(rest):
    """Outline row after the id: | claim | type | estimand | evidence | allowed wording | limits |.
    Limited when the type cell says association/speculation, or the allowed-wording cell restricts causal verbs."""
    cells = [c.strip() for c in rest.split("|")]
    typ = cells[1] if len(cells) > 1 else ""
    wording = cells[4] if len(cells) > 4 else ""
    return (any(w in typ for w in ("相关", "关联", "描述"))
            or any(w in wording for w in ("相关", "关联", "仅描述", "推测", "一致", "探索性", "假说")))


def find_outline(vault, files, project):
    """outline.md of the project's paper/ folder, else next to the first draft file, else None."""
    candidates = []
    try:
        candidates.append(os.path.join(paper_dir(argparse.Namespace(project=project), vault), "outline.md"))
    except SystemExit:
        pass
    if files:
        candidates.append(os.path.join(os.path.dirname(os.path.abspath(files[0])), "outline.md"))
    return next((c for c in candidates if os.path.isfile(c)), None)


def claim_problems(vault, files, strict=False, project=None):
    """L3 claim-source alignment checks: anchorless citations, untagged result blocks, and causal overstatement."""
    _, cm = cmap(vault)
    errors, warns = [], []
    op = find_outline(vault, files, project)
    outline_claims = dict(OUTLINE_CLAIM_ROW_RE.findall(read_text(op))) if op else {}

    seen_claims = set()
    checked_non_outline = False
    for f in files:
        rel = relpath(f, vault)
        if os.path.basename(f).lower() != "outline.md":
            checked_non_outline = True
        txt = strip_code(read_text(f))
        for k in draft_keys(txt):
            e = cm["entries"].get(k)
            if e is not None and not e.get("locator"):
                (errors if strict else warns).append("%s：@%s 缺少定位锚点 locator（L3 anchorless 风险）" % (rel, k))
        pending_claims = []
        for para in re.split(r"\r?\n\s*\r?\n", txt):
            cids = CLAIM_TAG_RE.findall(para)
            if cids and not CLAIM_TAG_RE.sub("", para).strip():
                pending_claims.extend(cids)
                seen_claims.update(cids)
                continue
            eff_cids = pending_claims + cids
            pending_claims = []
            seen_claims.update(eff_cids)
            if PLACEHOLDER.search(para) and not eff_cids:
                warns.append("%s：含 {{res:...}} 的段落缺少 <!-- claim: Cn --> 标注" % rel)
            if not para.lstrip().startswith("#"):
                if PRIORITY_OVERCLAIM_RE.search(para) and not eff_cids and not draft_keys(para):
                    (errors if strict else warns).append("%s：出现优先权/开创性宣称但缺少主张标注或文献对比（OVERCLAIM）" % rel)
                if SIG_OVERCLAIM_RE.search(para) and not EVIDENCE_HINT_RE.search(para) and not draft_keys(para):
                    warns.append("%s：出现显著性表述但段落内未见结果占位符、表图引用或统计量支撑（UNBACKED_SIG）" % rel)
            for cid in eff_cids:
                if outline_claims and cid not in outline_claims:
                    errors.append("%s：主张 %s 未在 outline.md 主张清单中定义" % (rel, cid))
                elif cid in outline_claims:
                    if claim_limited_to_association(outline_claims[cid]) and CAUSAL_VERB_RE.search(para):
                        (errors if strict else warns).append("%s：%s 在大纲中限定为相关/关联，但正文疑似使用强因果动词（OVERSTATED）" % (rel, cid))
        for cid in pending_claims:
            if outline_claims and cid not in outline_claims:
                errors.append("%s：主张 %s 未在 outline.md 主张清单中定义" % (rel, cid))
    if outline_claims and checked_non_outline:
        for cid in sorted(outline_claims):
            if cid not in seen_claims:
                warns.append("大纲主张 %s 尚未在正文通过 <!-- claim: %s --> 落地（请核对是否遗漏）" % (cid, cid))
    return sorted(set(errors)), sorted(set(warns))


def cmd_claim_check(a):
    vault = vault_of(a)
    errors, warns = claim_problems(vault, a.files, a.strict, getattr(a, "project", None))
    print_findings(errors, warns)
    print("主张审计：错误 %d，警告 %d。" % (len(errors), len(warns)))
    sys.exit(1 if errors else 0)


# ------------------------------------------------------------------ language polish: scan for AI tells, check invariants
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
EVIDENCE_RE = re.compile(r"\d|\{\{res:|表\s*[\dA-Za-z]|图\s*[\dA-Za-z]|\bTable\b|\bFigure\b")
CITE_EVIDENCE_RE = re.compile(r"\[[^\[\]]*@")
SENT_SPLIT = re.compile(r"(?<=[。！？!?])|(?<=[.])\s+(?=[A-Z\[])")
NUM_RE = re.compile(r"(?:(?<![0-9A-Za-z.)）\]])[-−－])?(?<![0-9A-Za-z.])\d+(?:[.,]\d+)*%?")  # a sign counts unless it joins digits or letters (2010-2020, A-1)
HEADING_RE = re.compile(r"^#{1,6}\s+.*$", re.M)
NEG_RE = re.compile(r"并非|没有|(?<!并)不(?![同仅断但过少足久妨管论])|未(?!来)|无(?!论)|(?<!并)非(?!常)"
                    r"|\b(?:not|no|never|neither|nor|without|cannot)\b|n't", re.I)
HEDGE_RE = re.compile(r"可能|或许|也许|在一定程度上|表明|提示|似乎|\b(?:may|might|could|suggests?|likely|appears?)\b", re.I)
BOOST_RE = re.compile(r"证明|证实|毫无疑问|必然|显然|充分说明|\b(?:proves?|proved|demonstrates?|clearly|definitely|undoubtedly|certainly)\b", re.I)


def load_tells(vault):
    path = os.path.join(vault, "Meta", "ai-tells.json")
    if not os.path.isfile(path):
        sys.exit("找不到 %s；请先安装或从包里复制 Meta/ai-tells.json。" % path)
    cfg = json.loads(read_text(path))
    rules = []
    for r in cfg.get("rules", []):
        try:
            rules.append(dict(r, _re=re.compile(r["regex"])))
        except (re.error, KeyError) as e:
            sys.exit("ai-tells.json 规则 %s 无效：%s" % (r.get("id", "?"), e))
    return cfg, rules


def is_zh(s):
    cjk = sum(1 for ch in s if "一" <= ch <= "鿿")
    return cjk >= max(4, 0.2 * len(s))


def prose_paragraphs(text):
    """Yield (first_line_no, paragraph_text) for prose only: no code, comments, headings, tables, front matter."""
    text = HTML_COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), strip_code(text))
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                lines = [""] * (i + 1) + lines[i + 1:]
                break
    buf, start = [], 0
    for no, ln in enumerate(lines, 1):
        if not ln.strip() or ln.lstrip().startswith(("#", "|", ">", "```")):
            if buf:
                yield start, " ".join(buf)
                buf = []
            continue
        if not buf:
            start = no
        buf.append(ln.strip())
    if buf:
        yield start, " ".join(buf)


LIST_CITE_RE = re.compile(r"(?:[（(]\s*\d{4}[a-z]?\s*[）)]|等[（(]\s*\d{4}\s*[）)])\s*(?:考察|研究|分析|发现|估计|检验|讨论|评估)了")
ECON_TERM_RE = re.compile(r"(双重差分|工具变量|断点回归|工具性(?:日常)?活动|固定效应|回归模型|内生性|平行趋势|交错处理)")
ORAL_WORD_RE = re.compile(r"(由谁来帮|帮的比例|吃药|家里人)")
ABSTRACT_HDR_RE = re.compile(r"^(?:摘要|Abstract)\s*[:：]", re.I)
ABSTRACT_SIG_RE = re.compile(r"\d+\s*%\s*(?:的)?水平(?:上)?显著|significant at the \d+%\s*level", re.I)
DECIMAL_NUM_RE = re.compile(r"(?<!\d)\d+\.\d+(?!\d)")


NOT_BODY_RE = re.compile(r"\s*(?:[-*+>|!$<\[]|\d+[.、)]|\*\*|(?:注|资料来源|数据来源|摘要|关键词|Note|Source|Abstract|Keywords|JEL)\s*[:：]|(?:假[说设]|命题|Hypothesis|Proposition|H)\s*\d)")


def fragment_runs(text, n):
    """(line, count) for n or more one-sentence body paragraphs in a row with nothing but blank lines between them."""
    lines, run, out, nxt = strip_code(text).split("\n"), [], [], 0
    for no, para in prose_paragraphs(text):
        one = len([s for s in SENT_SPLIT.split(para) if s.strip()]) == 1 and para.rstrip()[-1:] in "。！？.!?" and not NOT_BODY_RE.match(para)
        if run and (not one or any(x.strip() for x in lines[nxt:no - 1])):
            out.append(run)
            run = []
        if one:
            run.append(no)
        nxt = next((i for i in range(no, len(lines)) if not lines[i].strip()), len(lines))
    return [(r[0], len(r)) for r in out + [run] if len(r) >= n]


def scan_text(text, cfg, rules):
    hits = [(no, "碎段", "连续 %d 个单句段" % k, "通读这几段：哪些分段把主张与它的证据或含义拆开了；该合并的合并，有意独立的短段保留")
            for no, k in fragment_runs(text, cfg.get("fragment_run", 4))]
    max_zh, max_en = cfg.get("max_sentence_chars_zh", 90), cfg.get("max_sentence_words_en", 40)
    connectives = tuple(cfg.get("connective_starts_zh", []) + cfg.get("connective_starts_en", []))
    raw_lines = text.splitlines()
    for line_no, para in prose_paragraphs(text):
        sents = [s.strip() for s in SENT_SPLIT.split(para) if s.strip()]
        seq = [s for s in sents if s.startswith(connectives)]
        if len(seq) >= cfg.get("connective_threshold", 3):
            hits.append((line_no, "连接词过度", seq[0][:12], "同一段多句以连接词开头；让逻辑承担连接，合并或删去"))
        list_hits = LIST_CITE_RE.findall(para)
        if len(list_hits) >= 2:
            hits.append((line_no, "报菜名句式", "单段 %d 处" % len(list_hits), "改为“主题句概括共同点/局限 + 括号合并引用”，不要逐篇写‘X（年）考察了…’"))
        if ECON_TERM_RE.search(para) and ORAL_WORD_RE.search(para):
            hits.append((line_no, "语域撕裂", ORAL_WORD_RE.search(para).group(0), "计量术语与口语词混用；统一为学术表达（如“日常照料/用药管理/家庭成员”）"))
        prev_hdr = raw_lines[line_no - 2].strip() if line_no >= 2 and line_no - 2 < len(raw_lines) else ""
        is_abs = bool(ABSTRACT_HDR_RE.match(para.strip()) or re.match(r"^#{1,3}\s*(?:摘要|Abstract)\s*$", prev_hdr, re.I))
        if is_abs:
            decs = DECIMAL_NUM_RE.findall(para)
            if len(decs) > 6:
                hits.append((line_no, "摘要数字过载", "%d 个小数" % len(decs), "摘要只留基准效应、核心量级与机制；稳健性数字统一归拢为一句"))
            sm = ABSTRACT_SIG_RE.search(para)
            if sm:
                hits.append((line_no, "摘要显著性播报", sm.group(0), "摘要不解释显著性水平；稳健性与显著性留给正文与表格"))
        for s in sents:
            zh = is_zh(s)
            for r in rules:
                lang = r.get("lang", "any")
                if (lang == "zh" and not zh) or (lang == "en" and zh):
                    continue
                m = r["_re"].search(s)
                if not m:
                    continue
                need = r.get("needs_evidence")
                if need and (CITE_EVIDENCE_RE if need == "cite" else EVIDENCE_RE).search(s):
                    continue
                hits.append((line_no, r.get("category", r["id"]), m.group(0), r.get("hint", "")))
            clean_s = CITE_GROUP.sub("", PLACEHOLDER.sub("0", s)).strip()
            n = len(clean_s) if zh else len(clean_s.split())
            if n > (max_zh if zh else max_en):
                hits.append((line_no, "超长句", "%d %s" % (n, "字" if zh else "词"), "拆成一句一个意思，删去不承载信息的从句"))
    return sorted(hits, key=lambda h: (h[0], h[1]))


def cmd_polish_scan(a):
    vault = vault_of(a)
    cfg, rules = load_tells(vault)
    total, by_cat = 0, Counter()
    for f in a.files:
        hits = scan_text(read_text(f), cfg, rules)
        rel = relpath(f, vault)
        for line_no, cat, matched, hint in hits:
            print("%s:%d [%s] 「%s」 %s" % (rel, line_no, cat, matched, hint))
            by_cat[cat] += 1
        total += len(hits)
        dense = [(no, n) for no, n in Counter(h[0] for h in hits).most_common(3) if n >= 3]
        for no, n in dense:
            print("%s:%d 命中最密段落：%d 处" % (rel, no, n))
    print("命中 %d 处（%s）。仅作提示：先判断是否真是套话或夸大，再改；数字、引文、占位符与标记一律不改。" % (
        total, "、".join("%s %d" % kv for kv in sorted(by_cat.items())) or "无"))
    sys.exit(1 if (a.strict and total) else 0)


def polish_signature(text):
    body = _strip_frontmatter(strip_code(text))
    prose = HTML_COMMENT.sub(" ", PLACEHOLDER.sub(" ", body))
    prose = CITE_GROUP.sub(" ", prose)
    return {
        "引文键": sorted(CITE_KEY.findall(" ".join(CITE_GROUP.findall(body)))),
        "结果占位符": sorted(m.group(0) for m in PLACEHOLDER.finditer(body)),
        "主张标注": sorted(CLAIM_TAG_RE.findall(body)),
        "研究者问答标记": sorted(["问:" + q for q in Q_RE.findall(body)] + ["答:" + a for a in A_RE.findall(body)]),
        "正文数字": sorted(x.replace("−", "-").replace("－", "-") for x in NUM_RE.findall(prose)),
        "否定词": sorted(x.lower() for x in NEG_RE.findall(prose)),
        "限定语": len(HEDGE_RE.findall(prose)),
        "强断言": len(BOOST_RE.findall(prose)),
        "标题": HEADING_RE.findall(body),
    }


def multiset_diff(before, after):
    b, c = Counter(before), Counter(after)
    return sorted((b - c).elements()), sorted((c - b).elements())


YEAR_PAT = r"(?:19|20)\d{2}[a-z]?"
AY_NARR_RE = re.compile(r"([A-Za-z一-鿿'’.&、\- ]{2,40})\(\s*(%s(?:\s*[,、]\s*%s)*)\s*\)" % (YEAR_PAT, YEAR_PAT))
AY_PART_RE = re.compile(r"^\s*(?:(?:参见|见|如|see|e\.g\.)[,\s]*)?([A-Za-z一-鿿'’.&、,\- ]{2,60}?)[,\s]+(%s(?:\s*[,、]\s*%s)*)(?:\s*[,:].*)?$" % (YEAR_PAT, YEAR_PAT))


def author_year_cites(text):
    """[(shown, year, name tokens)] of author-year citations, narrative 'A和B（1998）' or bracketed '（A等，2026；B，2020）'."""
    t = text.translate(str.maketrans("（）；，：　", "();,: "))
    raw = [(m.group(1)[-24:], m.group(2)) for m in AY_NARR_RE.finditer(t)]
    for g in re.findall(r"\(([^()]*)\)", t):
        raw += [(m.group(1), m.group(2)) for m in map(AY_PART_RE.match, g.split(";")) if m]
    out = []
    for who, years in raw:
        names = {w.lower() for w in re.findall(r"[A-Z][A-Za-z'’\-]+", who)}
        if not names:
            for run in re.findall(r"[一-鿿]+", re.sub(r"[等和与及]", " ", who)):
                names |= {run[i:i + 2] for i in range(len(run) - 1)}
        out += [("%s（%s）" % (who.strip()[-16:], y), y, names) for y in re.findall(YEAR_PAT, years) if names]
    return out


def lost_citations(before, after):
    """Author-year citations of 'before' with no counterpart (same year, shared name) in 'after'; moving them is fine."""
    pool, gone = author_year_cites(after), []
    for shown, y, names in sorted(author_year_cites(before), key=lambda c: -len(c[2])):
        k = max((i for i, c in enumerate(pool) if c[1] == y and c[2] & names), key=lambda i: len(pool[i][2] & names), default=None)
        if k is None:
            gone.append(shown)
        else:
            pool.pop(k)
    return gone


def watch_hits(text, rules):
    return Counter(m.group(0) for _, para in prose_paragraphs(text) for r in rules if r.get("watch") for m in r["_re"].finditer(para))


POL_NEG_RE = re.compile(
    r"(?:(?:下降|减少|降低|下跌|下滑|缩减|萎缩|decrease[ds]?|declin(?:e[ds]?|ing)|drop(?:s|ped)?|fell|fall(?:s|ing)?|reduc(?:e[ds]?|ing))\s*(?:了|约|达|至|by)?\s*|-)\s*(\d+(?:\.\d+)?%?)",
    re.I,
)
POL_POS_RE = re.compile(
    r"(?:上升|增加|提高|增长|扩大|提升|increas(?:e[ds]?|ing)|ris(?:e[ns]?|ing)|rose|grow(?:s|n|ing)?|grew|expand(?:s|ed|ing)?)\s*(?:了|约|达|至|by)?\s*(\d+(?:\.\d+)?%?)",
    re.I,
)


def _polarity_counts(text):
    t = strip_code(text)
    return Counter(POL_NEG_RE.findall(t)), Counter(POL_POS_RE.findall(t))


def cmd_polish_check(a):
    sb, sa = polish_signature(read_text(a.before)), polish_signature(read_text(a.after))
    errors, warns = [], []
    cite_out = warns if a.citations_approved else errors  # the researcher approved the citation changes: report, do not fail
    if a.citations_approved:  # a citation takes its year with it: years inside author-year citations are not body numbers here
        for sig, path in ((sb, a.before), (sa, a.after)):
            years = Counter(y[:4] for _, y, _ in author_year_cites(read_text(path)))
            sig["正文数字"] = sorted((Counter(sig["正文数字"]) - years).elements())
    for k in ("引文键", "结果占位符", "主张标注", "研究者问答标记", "正文数字", "否定词"):
        gone, new = multiset_diff(sb[k], sa[k])
        if gone or new:
            (cite_out if k == "引文键" else errors).append("%s 有变化：减少 %s；新增 %s" % (k, gone[:8] or "无", new[:8] or "无"))
    tb, ta = read_text(a.before), read_text(a.after)
    nb, pb = _polarity_counts(tb)
    na, pa = _polarity_counts(ta)
    flipped_neg = sorted((nb - na).elements())
    flipped_pos = sorted((pb - pa).elements())
    if flipped_neg and any(x in (pa - pb) for x in flipped_neg):
        errors.append("数字方向极性翻转（负向/下降变为正向/上升）：%s" % "、".join(x for x in flipped_neg if x in (pa - pb))[:60])
    if flipped_pos and any(x in (na - nb) for x in flipped_pos):
        errors.append("数字方向极性翻转（正向/上升变为负向/下降）：%s" % "、".join(x for x in flipped_pos if x in (na - nb))[:60])
    gone = lost_citations(tb, ta)
    if gone:
        cite_out.append("作者—年份引文丢失（默认不删作者和年份、不改成编号；研究者已批准时加 --citations-approved）：%s" % "；".join(gone[:8]))
    try:
        rules = load_tells(vault_of(a))[1]
    except SystemExit:  # no vault or no ai-tells.json: skip the wording comparison
        rules = []
    new = watch_hits(ta, rules) - watch_hits(tb, rules)
    if new:
        warns.append("改后新增口语夸张或工作记录语：%s；改用中性动词加数字" % "、".join(sorted(new)))
    if sa["限定语"] < sb["限定语"] or sa["强断言"] > sb["强断言"]:
        warns.append("语气变强：限定语 %d → %d，强断言 %d → %d；逐处确认措辞仍在证据允许范围内" % (
            sb["限定语"], sa["限定语"], sb["强断言"], sa["强断言"]))
    if sb["标题"] != sa["标题"]:
        warns.append("标题有变化（润色不应改章节标题）：%d → %d 个" % (len(sb["标题"]), len(sa["标题"])))
    print_findings(errors, warns)
    if not errors:
        print("通过：%s{{res}} 占位符、主张标注、问答标记、正文数字与否定词与润色前完全一致。" % ("引文改动已获批准，见提示；" if a.citations_approved else "引文键、"))
    sys.exit(1 if errors else 0)


def _docx_structure(path):
    """Counts a polish must not change, plus the text of every formula."""
    import zipfile
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"<w:del\b[^>]*[^/]>.*?</w:del>", "", xml, flags=re.S)
    count = {"表格": len(re.findall(r"<w:tbl>", xml)), "图片": len(re.findall(r"<w:drawing\b|<w:pict\b", xml)),
             "脚注引用": len(re.findall(r"<w:footnoteReference\b", xml)), "尾注引用": len(re.findall(r"<w:endnoteReference\b", xml))}
    return count, ["".join(re.findall(r"<m:t(?:\s[^>]*)?>([^<]*)</m:t>", f)) for f in re.findall(r"<m:oMath>(.*?)</m:oMath>", xml, re.S)]


def cmd_polish_report(a):
    """Write the before/after table and the fact-consistency audit next to the polished file; neither manuscript is touched."""
    import data_section
    if os.path.abspath(a.before) == os.path.abspath(a.after):
        sys.exit("原稿与润色稿是同一个文件：先另存润色稿，不覆盖原稿。")
    tb, ta = data_section.read(a.before), data_section.read(a.after)
    pb, pa = ([x.strip() for x in t.splitlines() if x.strip()] for t in (tb, ta))
    pairs = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, pb, pa, autojunk=False).get_opcodes():
        if op != "equal":
            pairs += (list(zip(pb[i1:i2], pa[j1:j2])) if i2 - i1 == j2 - j1
                      else [("<br>".join(pb[i1:i2]) or "（新增）", "<br>".join(pa[j1:j2]) or "（删除）")])
    cell = lambda s: s.replace("|", "\\|")
    base = os.path.join(a.output or os.path.dirname(os.path.abspath(a.after)), os.path.splitext(os.path.basename(a.after))[0])
    names = (os.path.basename(a.before), os.path.basename(a.after))
    with open(base + "_修改对照表.md", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# 修改前后对照表\n\n原稿：%s；润色稿：%s；改动 %d 处。\n\n| 序号 | 原文 | 修改稿 | 修改理由 |\n|---|---|---|---|\n" % (names + (len(pairs),)))
        fh.writelines("| %d | %s | %s | ⟦填：理由⟧ |\n" % (n, cell(x), cell(y)) for n, (x, y) in enumerate(pairs, 1))
    sb, sa = polish_signature(tb), polish_signature(ta)
    rows, bad = [], 0
    checks = [(k, sb[k], sa[k]) for k in ("正文数字", "引文键", "结果占位符", "主张标注", "否定词", "标题")]
    checks.append(("显著性星号", *(re.findall(r"\d\)?\s*(\*{1,3})(?!\*)", t) for t in (tb, ta))))
    fb, fa = (re.findall(r"\$\$?[^$\n]+\$\$?", t) for t in (tb, ta))
    if all(p.lower().endswith(".docx") for p in (a.before, a.after)):
        (cb, fb), (ca, fa) = _docx_structure(a.before), _docx_structure(a.after)
        checks += [(k, [k] * cb[k], [k] * ca[k]) for k in cb]
    checks.append(("公式", fb, fa))
    if a.terms:
        terms = [t.strip() for t in read_text(a.terms).splitlines() if t.strip()]
        checks.append(("专业术语", *([t for t in terms for _ in range(txt.count(t))] for txt in (tb, ta))))
    for k, x, y in checks:
        gone, new = multiset_diff(x, y)
        bad += bool(gone or new)
        rows.append((k, len(x), len(y), "不一致" if gone or new else "一致", "、".join(gone[:12]) or "—", "、".join(new[:12]) or "—"))
    lost = lost_citations(tb, ta)
    bad += bool(lost)
    rows.append(("作者—年份引文", len(author_year_cites(tb)), len(author_year_cites(ta)), "不一致" if lost else "一致", "；".join(lost[:12]) or "—", "—"))
    (nb, ub), (na, ua) = _polarity_counts(tb), _polarity_counts(ta)
    flip = sorted(set((nb - na) & (ua - ub)) | set((ub - ua) & (na - nb)))
    bad += bool(flip)
    rows.append(("数字方向", "—", "—", "不一致" if flip else "一致", "、".join(flip) or "—", "—"))
    with open(base + "_一致性审计.md", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# 事实一致性审计报告\n\n原稿：%s；润色稿：%s。结论：%s。\n\n| 项目 | 原稿 | 润色稿 | 结果 | 减少 | 新增 |\n|---|---|---|---|---|---|\n" % (
            names + ("%d 项不一致，须先改稿" % bad if bad else "机器核对项全部一致",)))
        fh.writelines("| %s |\n" % " | ".join(cell(str(c)) for c in r) for r in rows)
        fh.write("\n限定语 %d → %d，强断言 %d → %d%s\n\n## 须通读确认（脚本查不出）\n- 因果关系与结论强度：⟦填⟧\n- 变量定义与样本口径：⟦填⟧\n- 参考文献与正文对应：⟦填⟧\n" % (
            sb["限定语"], sa["限定语"], sb["强断言"], sa["强断言"],
            "：语气可能变强，逐处确认。" if sa["限定语"] < sb["限定语"] or sa["强断言"] > sb["强断言"] else "。"))
    stem = os.path.basename(base)
    print("已写入 %s_修改对照表.md 与 %s_一致性审计.md：改动 %d 处，不一致 %d 项。" % (stem, stem, len(pairs), bad))
    sys.exit(1 if bad else 0)


# ------------------------------------------------------------------ manuscript layout: headings, brackets, stars, sections
ATX_RE = re.compile(r" {0,3}(#{1,6})\s+(.*?)(?:\s+#+)?(?:\s*\{[#.][^}]*\})?\s*$")
HEAD_NUM_RE = re.compile(r"^(?:[（(]?[一二三四五六七八九十\d.]+[)）、.]?\s*)")
BRACKET_RE = re.compile(r"[（(]([^（）()]*)[）)]")
NUMCITE_RE = re.compile(r"(?<![\]^间值围∈=])\[([1-9]\d{0,2}(?:\s*[–—\-~,，、]\s*[1-9]\d{0,2})*)\](?![(\[:])")
REF_HEAD_RE = re.compile(r"参考文献|references?$|bibliography$", re.I)
PVAL_RE = re.compile(r"(?<![A-Za-z])[pP]\s*(?:值)?\s*(?:[<＜=＝≤>＞]\s*0?\.\d|值\s*(?:为|是|小于|大于))")
BRACKET_SIG_RE = re.compile(r"显著|标准误|(?<![A-Za-z])[ptPT]\s*(?:值|统计量|[=＝<＜])")
PROSE_STAR_RE = re.compile(r"\d(?:\\?\*){1,3}(?![\w*(])")
FOOT_RE = re.compile(r"^ {0,3}\[\^([^\]\s]+)\]:|\[\^([^\]\s]+)\]", re.M)
HEAD_BRACKET_RE = re.compile(r"[（）()【】〔〕]")
FOOT_START_RE = re.compile(r"(?:[-*+]\s+|\d+[.)]\s+)?\[\^[^\]\s]+\](?!:)")
SECTION_WORD_RE = re.compile(r"(?<![章》])(?:本|该|这一|上一?|下一?|前一|第[一二三四五六七八九十\d]+)节(?![约点日庆气奏能制省俭流余选拍目课支外])")
SIG_NOTE = "***、**、*分别表示1%、5%、10%的显著性水平。"
SIG_STEM = SIG_NOTE[:-1]
SIG_NOTE_NEXT = SIG_STEM + "（下同）。"  # written once, in the first table note that explains stars
SIG_HEAD_RE = re.compile(r"摘要|引言|结论|abstract|introduction|conclusion", re.I)
SIG_TABLE_RE = re.compile(r"表\s*[A-Za-z]?\d|表格|Table\s*\d|[（(]\d+[)）]\s*列|\d\s*列", re.I)
REF_TYPE_RE = re.compile(r"\[(?:J|M|C|D|N|R|P|S|Z|EB)(?:/OL)?\]")
REF_NUM_RE = re.compile(r"(?:^|\s)\[\d{1,3}\]\s")


def footnote_problems(text):
    """(errors, warnings): undefined, duplicate or non-continuous [^n] notes (numbered 1..n across the whole paper)."""
    refs, defs = [], []
    for mo in FOOT_RE.finditer(text):
        (defs if mo.group(1) else refs).append(mo.group(1) or mo.group(2))
    order, dup = list(dict.fromkeys(refs)), sorted(k for k, n in Counter(defs).items() if n > 1)
    errs = ["脚注 [^%s] 重复定义；全文连续编号，不按章重新起编" % k for k in dup]
    errs += ["脚注 [^%s] 没有注文" % k for k in order if k not in defs]
    nums = [int(k) for k in order if k.isdigit()]
    ok = nums == list(range(1, len(nums) + 1))
    return errs, [] if ok else ["脚注编号未按出现顺序从 1 连续：%s" % "、".join(map(str, nums[:12]))]




def docx_lost_stars(path):
    """Paragraphs of a .docx (body and table cells) whose significance legend lost its stars, e.g. "；、、分别表示1%"."""
    import zipfile
    try:
        with zipfile.ZipFile(path) as z:
            x = z.read("word/document.xml").decode("utf-8", "replace")
    except (zipfile.BadZipFile, KeyError, OSError):
        return None  # not a readable Word body (damaged, temp or Strict OOXML file)
    paras = ["".join(re.findall(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>", p)) for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S)]
    return [s[max(0, s.find("分别表示1%") - 8):] for s in paras
            if "分别表示1%" in s and not re.search(r"\*{3}、\*{2}、\*分别表示1%", s)]


def format_problems(vault, files):
    """(errors, warnings). Errors: prose set as a heading, stars in prose, significance in brackets, numbered citations, broken footnotes,
    footnote mark at line start, brackets in headings, non-canonical or repeated significance legend in table notes, → or 本节/第X节 in prose,
    merged reference entries.
    Warnings: p values; a bracket explanation repeated from the first table note; a first legend without （下同） when later tables have notes; "在X%水平上显著" in
    摘要/引言/结论 or in a paragraph that cites no table. Files are one manuscript, in the order given.
    Style and structure are left to the writer."""
    errors, warns = [], []
    blank = lambda mo: "\n" * mo.group(0).count("\n")
    sig_first, sig_gap = None, False  # [file, line, has （下同）]; a table row seen after it
    bracket_first = None  # what the first table note says the brackets hold
    for f in files:
        rel = relpath(f, vault)
        if f.lower().endswith(".docx"):  # exported manuscript: converters can swallow the stars of the legend as emphasis marks
            lost = docx_lost_stars(f)
            if lost is None:
                warns.append("%s：读不出 docx 正文，未检查" % rel)
            errors += ["%s：表注“%s”前的星号丢失（导出时被当成强调标记吞掉），在 docx 里补回并修导出脚本" % (rel, s[:20])
                       for s in lost or []]
            continue
        src = read_text(f).replace("\r\n", "\n")
        t = _strip_frontmatter(src)
        numeric = bool(re.match(r"---\n(?:(?!---).*\n)*?citation_style:\s*numeric", src))  # the journal wants [1]: do not check
        in_refs, ref_sec, numcites = numeric, False, []
        for rx in (r"\x60{3}.*?\x60{3}", r"^~{3,}.*?^~{3,}", r"<!--.*?-->", r"\$\$.*?\$\$"):
            t = re.sub(rx, blank, t, flags=re.S | re.M)
        heads, stats, arabic, prev = [], [], [], ""
        fe, fw = footnote_problems(t)
        errors += [rel + "：" + x for x in fe]
        warns += [rel + "：" + x for x in fw]
        lines = t.split("\n")
        for no, line in enumerate(lines, 1):
            s, before, prev = line.strip(), prev, line.strip()
            h = ATX_RE.match(line)
            if h:
                body = h.group(2).strip()
                core = HEAD_NUM_RE.sub("", body)
                why = ("含句末标点" if re.search(r"[。；！]|[，,：:]$", body) else "含结果占位符或引文" if "{{res:" in body or "[@" in body else "")
                if why:
                    errors.append("%s:%d 正文疑似误排为标题（%s）：%s" % (rel, no, why, body[:30]))
                elif HEAD_BRACKET_RE.search(re.sub(r"\$[^$]+\$", " ", core)):
                    errors.append("%s:%d 小标题不用括号；需要补充说明时改用破折号“——”：%s" % (rel, no, body[:30]))
                elif heads and is_zh(core) and len(core) > 40:
                    warns.append("%s:%d 标题超过 40 字，请确认不是正文：%s" % (rel, no, body[:30]))
                if re.search("[一-鿿]", core) and re.match(r"\d+\.\d|\d+\s", body) and len(h.group(1)) > 1:
                    arabic.append((no, body))
                heads.append((len(h.group(1)), body))
                ref_sec = bool(REF_HEAD_RE.match(core.strip()))
                in_refs = numeric or ref_sec
                continue
            if re.fullmatch(r"-+|=+", s) and before and not re.match(r"[#|>!]|[-*+]\s|\d+[.)]\s|[-=*_]+$", before) and "|" not in before:
                errors.append("%s:%d 上一行正文会被当成标题（紧跟 %s）；分隔线前空一行：%s" % (rel, no, s[:3], before[:30]))
            if ref_sec and s:
                if before and not re.match(r"[#|]|[-*+]\s|\d+[.)]\s", s) and not re.match(r"#|[-=*_]+$", before) and not re.search(r" {2}$|\\$", lines[no - 2]):
                    if re.search(r"[.。]$", before) or re.match(r"\[\d{1,3}\]", s):
                        errors.append("%s:%d 参考文献每条单独成段：这一行会与上一行合并成一段；条目之间空一行或写成列表项：%s" % (rel, no, s[:30]))
                n = max(len(REF_TYPE_RE.findall(s)), len(REF_NUM_RE.findall(s)))
                if n > 1:
                    errors.append("%s:%d 一行含 %d 条参考文献；每条单独成段：%s" % (rel, no, n, s[:30]))
            if s.startswith("|") and sig_first:
                sig_gap = True
            if NOTE_RE.match(s):
                compact = re.sub(r"\s+", "", s).replace("\\*", "*")
                rest = compact.replace(SIG_STEM + "（下同）", "").replace(SIG_STEM, "")
                if re.search(r"显著|significan|(?<![A-Za-z])p[<＜≤]", rest, re.I):
                    errors.append("%s:%d 表注的显著性说明统一写成“%s”，只在首个表注写一次，不论表中出现几种星号：%s" % (rel, no, SIG_NOTE_NEXT, s[:30]))
                elif SIG_STEM in compact:
                    if sig_first is None:
                        sig_first = [rel, no, SIG_STEM + "（下同）" in compact]
                    else:
                        errors.append("%s:%d 表注显著性说明只在首次出现时写一次（加“（下同）”），后面的表注删去：%s" % (rel, no, s[:30]))
                elif sig_first and not sig_first[2] and sig_gap:
                    warns.append("%s:%d 首个表注显著性说明没有“（下同）”而其后还有表注；改成“%s”" % (sig_first[0], sig_first[1], SIG_NOTE_NEXT))
                    sig_first[2] = True
                br = re.search(r"括号内[^。；;]+", compact)
                br = br and br.group(0).replace("（下同）", "")
                if br and bracket_first is None:
                    bracket_first = br
                elif br and br == bracket_first:
                    warns.append("%s:%d 括号说明与首个表注相同；只在首个表注写一次（加“（下同）”），这里删去：%s" % (rel, no, br[:30]))
            if not s or s.startswith(("|", ">", "!")) or NOTE_RE.match(s):
                continue
            if re.fullmatch(r"\*\*[^*]+\*\*", s) and re.search(r"[。；！]", s):
                warns.append("%s:%d 整行加粗的正文像标题：%s" % (rel, no, s[2:32]))
            p = re.sub(r"\$[^$]+\$", " ", CITE_GROUP.sub(" ", PLACEHOLDER.sub("0", line)))
            if not in_refs:
                numcites += [(no, m.group(0)) for m in NUMCITE_RE.finditer(re.sub(r"\x60[^\x60]*\x60", " ", p))]
            if not ref_sec:
                pc = re.sub(r"\x60[^\x60]*\x60", " ", p)
                if FOOT_START_RE.match(s):
                    errors.append("%s:%d 脚注标记不放在句首；移到所注词语或句末标点之后：%s" % (rel, no, s[:20]))
                if "→" in pc:
                    errors.append("%s:%d 正文不用“→”，改成“导致”“进而”“传导至”等文字表述（表格内不改）" % (rel, no))
                if re.search(r"第\s*\d+(?:\.\d+)*\s*部分", pc):
                    arabic.append((no, re.search(r"第\s*\d+(?:\.\d+)*\s*部分", pc).group(0)))
                secs = [m.group(0) for m in SECTION_WORD_RE.finditer(pc)]
                if secs:
                    errors.append("%s:%d 不用“%s”指代章节，改成“本部分”“上一部分”“下一部分”“第X部分”" % (rel, no, "、".join(dict.fromkeys(secs))))
            for b in BRACKET_RE.findall(p):
                if BRACKET_SIG_RE.search(b):
                    errors.append("%s:%d 正文不用括号写显著性或统计量，改成“在X%%水平上显著”：（%s）" % (rel, no, b[:20]))
            p = re.sub(r"\*\*([^*]+)\*\*|\*([^*\s][^*]*)\*", lambda mo: mo.group(1) or mo.group(2), p)
            if PROSE_STAR_RE.search(p):
                errors.append("%s:%d 正文出现显著性星号；星号只留在回归表格，正文写“在X%%水平上显著”" % (rel, no))
            if PVAL_RE.search(p):
                stats.append(no)
        sec, para, start = "", [], 0
        for no, line in enumerate(lines + [""], 1):
            s = line.strip()
            h = ATX_RE.match(line)
            if s and not h and not s.startswith(("|", ">", "!")) and not NOTE_RE.match(s):
                if not para:
                    start = no
                para.append(s)
                continue
            if para:
                txt, para = re.sub(r"\$[^$]+\$", " ", " ".join(para)), []
                hit = [c for c in SIG_CLAIM_RE.finditer(txt) if not re.search(r"(?:未|没有|不)[^，,]{0,6}$", txt[:c.start()])]
                core = HEAD_NUM_RE.sub("", sec).strip()
                if hit and not REF_HEAD_RE.match(core) and (SIG_HEAD_RE.search(core) or not SIG_TABLE_RE.search(txt)):
                    warns.append("%s:%d 此段写了“在X%%水平上显著”，但不是详细解释表格的段落；摘要、引言、结论和概括句改写效应方向与量级，如“显著提升了X%%”" % (rel, start))
            if h:
                sec = h.group(2).strip()
        import data_section
        for no, _kind, want, got in data_section.cite_form_hits("\n".join(lines)):
            warns.append("%s:%d 文内引文格式：%s（现为“%s”）" % (rel, no, want, got))
        if numcites:
            errors.append("%s:%d 正文用编号引文 %s（共 %d 处），作者和年份丢失；改成“Deaton和Paxson（1998）”“（陈卫等，2026）”或 [@key]；期刊要求编号制时在 frontmatter 写 citation_style: numeric" % (
                rel, numcites[0][0], numcites[0][1], len(numcites)))
        if arabic:
            warns.append("%s：中文稿章节编号用“一、”“（一）”“1.”，交叉引用写“第四部分（二）”；有 %d 处用了阿拉伯数字，如第 %d 行“%s”（目标期刊另有规定的除外）" % (
                rel, len(arabic), arabic[0][0], arabic[0][1][:20]))
        if stats:
            warns.append("%s：正文第 %s 行出现 p 值；只留在表格里，正文写“在1%%/5%%/10%%水平上显著”" % (rel, "、".join(map(str, stats[:5]))))
    return errors, warns


def cmd_format_check(a):
    errors, warns = format_problems(vault_of(a), a.files)
    print_findings(errors, warns)
    print("排版检查：错误 %d，警告 %d。" % (len(errors), len(warns)))
    sys.exit(1 if errors else 0)


# ------------------------------------------------------------------ replication package (S12)
# ------------------------------------------------------------------ build / lint / diff (manuscript to docx)
STARS_TAG = re.compile(r"\{\{stars:([A-Za-z0-9_.\-:]+)\}\}")
BR_RE = re.compile(r"\s*<br\s*/?>\s*", re.I)
NEG_DROP_RE = re.compile(r"(?:减少|下降|降低|下滑|缩减)(?:了|约|达|至)?\s*[-−－–]\s*\d")
STRAIGHT_Q_RE = re.compile(r'(?<=[\u4e00-\u9fff，。；：、！？（）])"|"(?=[\u4e00-\u9fff，。；：、！？（）])')
SNUM_RE = re.compile(r"(?:(?<![0-9A-Za-z.,])[-−－])?\d+(?:,\d{3})*(?:\.\d+)?")
ABSTRACT_MAX = 450


def stars_of(m, rid):
    """Escaped markdown stars for the p value registered as rid.p (<0.01 ***, <0.05 **, <0.1 *); None if not registered."""
    e = m["entries"].get(rid + ".p")
    p = None if e is None else to_float(str(e["value"]).lstrip("<＜"))
    return None if p is None else "\\*\\*\\*" if p < 0.01 else "\\*\\*" if p < 0.05 else "\\*" if p < 0.1 else ""


def build_source(text, m):
    """Pandoc-ready draft: {{stars:id}} and {{res:...}} filled from the ledger, front matter and comments dropped,
    cells with <br> split into two rows, literal stars (table cells, significance legend) escaped so they are not read as emphasis."""
    bad = []

    def stars(mo):
        s = stars_of(m, mo.group(1))
        if s is None:
            bad.append(mo.group(1) + ".p")
        return s or ""
    text, missing = render_text(STARS_TAG.sub(stars, text), m)
    if bad or missing:
        sys.exit("以下 id 不在结果登记簿中（{{stars:id}} 查 id.p），未导出：" + ", ".join(sorted(set(bad + missing))))
    out = []
    for ln in HTML_COMMENT.sub("", _strip_frontmatter(text.replace("\r\n", "\n"))).split("\n"):
        if ln.lstrip().startswith("|") and BR_RE.search(ln):
            cells = [BR_RE.split(c.strip()) for c in ln.strip().strip("|").split("|")]
            out += ["| " + " | ".join(c[i] if i < len(c) else "" for c in cells) + " |" for i in range(max(map(len, cells)))]
        else:
            out.append(ln)
    esc = lambda mo: mo.group(0).replace("*", "\\*")
    return "\n".join(re.sub(r"(?<![\\*])\*{1,3}(?=、|分别表示)", esc, re.sub(r"(?<=\d)\*{1,3}(?=\s*(?:\||$))", esc, ln)) for ln in out)


def typeset_script():
    for d in (".claude", ".agents"):
        p = os.path.join(os.path.expanduser("~"), d, "skills", "cn-econ-docx-typeset", "scripts", "md_to_cn_econ_docx.py")
        if os.path.isfile(p):
            return p


def cmd_build(a):
    import subprocess
    import tempfile
    vault = vault_of(a)
    _, m = rmap(vault, project=getattr(a, "project", None), files=[a.draft])
    src = build_source(read_text(a.draft), m)
    out = os.path.abspath(a.output or os.path.join(str(vault), "_erc-tmp", os.path.splitext(os.path.basename(a.draft))[0] + ".docx"))
    if not out.lower().endswith(".docx"):
        sys.exit("输出必须是 .docx（不覆盖源稿）：" + out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    res = os.path.dirname(os.path.abspath(a.draft))
    script = typeset_script()
    with tempfile.TemporaryDirectory() as tmp:
        md = os.path.join(tmp, "build.md")
        with open(md, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(src)
        cmd = ([sys.executable, script, md, "-o", out, "--resource-path", res, "--no-strict-check"] if script else
               ["pandoc", md, "--from", "markdown+tex_math_dollars+footnotes+pipe_tables", "--resource-path", res, "-o", out])
        if subprocess.run(cmd, cwd=res).returncode:
            sys.exit("导出失败：" + " ".join(cmd[:2]))
    print("已写入 %s（%s）" % (out, "cn-econ-docx-typeset" if script else "pandoc"))
    errors, warns = lint_problems(vault, [out])
    print_findings(errors, warns)
    print("导出后检查：错误 %d，警告 %d。" % (len(errors), len(warns)))
    sys.exit(1 if errors else 0)


def manuscript(path):
    """(paragraphs, table rows as lists of cell text) of a .md or .docx manuscript; md front matter, comments, code and \\* removed."""
    paras, rows = [], []
    if path.lower().endswith(".docx"):
        import zipfile
        import xml.etree.ElementTree as ET
        w, mm = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}", "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
        txt = lambda e: "".join(t.text or "" for t in e.iter() if t.tag in (w + "t", mm + "t")).strip()
        with zipfile.ZipFile(path) as z:
            body = ET.fromstring(z.read("word/document.xml")).find(w + "body")
        for el in [] if body is None else body:
            if el.tag == w + "tbl":
                rows += [[" ".join(txt(p) for p in tc.iter(w + "p")) for tc in tr.findall(w + "tc")] for tr in el.iter(w + "tr")]
            elif el.tag == w + "p" and txt(el):
                paras.append(txt(el))
        return paras, rows
    t = HTML_COMMENT.sub("", strip_code(_strip_frontmatter(read_text(path).replace("\r\n", "\n")))).replace("\\*", "*")
    for ln in t.split("\n"):
        s = ln.strip()
        if s.startswith("|"):
            if not re.fullmatch(r"[|:\-\s]+", s):
                rows.append([BR_RE.sub(" ", c).strip() for c in s.strip("|").split("|")])
        elif s:
            s = re.sub(r"^#+\s*", "", s)
            paras.append(s if NOTE_RE.match(s) else re.sub(r"\*\*([^*]+)\*\*", r"\1", s))
    return paras, rows


def quote_problems(s):
    """(reason, position): straight quote beside Chinese text, ” with no “ before it, “ never closed."""
    out, depth = [], []
    for mo in STRAIGHT_Q_RE.finditer(s):
        out.append(("直引号（转 Word 时会变成两个右引号）", mo.start()))
    for i, ch in enumerate(s):
        if ch == "“":
            depth.append(i)
        elif ch == "”":
            if depth:
                depth.pop()
            else:
                out.append(("”前没有“（方向错或引号被转成两个右引号）", i))
    return out + [("“没有配对的”", i) for i in depth]


def lint_problems(vault, files):
    """(errors, warnings) for .md or .docx. Errors: lost stars in the legend, unpaired or wrongly directed quotes, double minus after
    减少/下降/降低, ⟦ marks left in. Warnings: abstract over 450 characters, 标准误/置信区间 or stars in prose, boilerplate (ai-tells.json)."""
    errors, warns = [], []
    cfg, rules = load_tells(vault)
    for f in files:
        rel, docx = relpath(f, vault), f.lower().endswith(".docx")
        paras, rows = manuscript(f)
        cells = [c for r in rows for c in r]
        lost = docx_lost_stars(f) if docx else [s for s in paras if "分别表示1%" in s and not re.search(r"\*{3}、\*{2}、\*分别表示1%", s)]
        errors += ["%s：表注“%s”前的星号丢失（导出时被当成强调标记吞掉）" % (rel, s[:20]) for s in lost or []]
        marks = 0
        for s in paras + cells:
            for why, i in quote_problems(s):
                errors.append("%s：%s：…%s…" % (rel, why, s[max(0, i - 8):i + 12]))
            for mo in NEG_DROP_RE.finditer(s):
                errors.append("%s：双重负号：…%s…" % (rel, s[max(0, mo.start() - 4):mo.end() + 6]))
            marks += s.count("⟦")
        if marks:
            errors.append("%s：残留 ⟦ 标记 %d 处" % (rel, marks))
        for k, s in enumerate(paras):
            mo = re.match(r"(?:摘要|内容提要)\s*[：:]?\s*", s)
            if mo:
                text = s[mo.end():] or (paras[k + 1] if k + 1 < len(paras) else "")
                n = len(re.sub(r"\s", "", text))
                if n > ABSTRACT_MAX:
                    warns.append("%s：摘要 %d 字，超过 %d 字" % (rel, n, ABSTRACT_MAX))
                break
        body = []
        for s in paras:
            if re.fullmatch(r"参考文献|references?", s, re.I):
                break
            if not NOTE_RE.match(s):
                body.append(s)
        for s in body:
            mo = re.search(r"(?:标准误|置信区间)(?:[^。；，]{0,6}?[\d(（\[]|(?:较宽|较窄|含零|包含|不含|覆盖))", s)
            if mo:
                warns.append("%s：正文出现“%s”（应只在表注或图注）：…%s…" % (rel, mo.group(0), s[max(0, mo.start() - 8):mo.end() + 8]))
            if docx and PROSE_STAR_RE.search(s):
                warns.append("%s：正文出现显著性星号：%s" % (rel, s[:30]))
        by = {}
        for _, cat, matched, _ in scan_text("\n\n".join(paras), cfg, rules):
            if cat != "超长句":
                by.setdefault(cat, []).append(matched)
        warns += ["%s：套话 [%s] %d 处，如“%s”" % (rel, cat, len(v), "”“".join(v[:3])) for cat, v in sorted(by.items())]
    return errors, warns


def cmd_lint(a):
    errors, warns = lint_problems(vault_of(a), a.files)
    print_findings(errors, warns)
    print("成稿检查：错误 %d，警告 %d。" % (len(errors), len(warns)))
    sys.exit(1 if errors else 0)


def norm_num(s):
    return s.replace("−", "-").replace("－", "-").replace(",", "")


def diff_problems(base, new):
    """Findings between two manuscripts: table rows that differ, reference entries lost or added, numbers in the new prose that the
    base never had (a sign flip or absolute value is named), fewer ⟦问 marks."""
    bp, br = manuscript(base)
    npar, nr = manuscript(new)
    out = []

    def refs(paras):
        i = next((k for k, s in enumerate(paras) if re.fullmatch(r"参考文献|references?", s, re.I)), None)
        found = []
        for s in [] if i is None else paras[i + 1:]:
            if s.startswith("附录"):
                break
            if re.search(r"(?:19|20)\d{2}", s):
                found.append(re.sub(r"^\[\d+\]\s*|\s+|⟦[^⟧]*⟧", "", s))
        return found
    rowset = lambda rows: Counter(tuple(r) for r in rows if any(re.search(r"\d", c) for c in r))
    gone, added = rowset(br) - rowset(nr), rowset(nr) - rowset(br)
    out += ["表格行变了（基准稿有、新稿没有）：" + " | ".join(r)[:70] for r in gone]
    out += ["表格行变了（新稿有、基准稿没有）：" + " | ".join(r)[:70] for r in added]
    rb, rn = refs(bp), refs(npar)
    out += ["参考文献少了：" + r[:60] for r in rb if r not in rn]
    out += ["参考文献多了：" + r[:60] for r in rn if r not in rb]
    seen = {norm_num(x) for s in bp + [c for r in br for c in r] for x in SNUM_RE.findall(s)}
    prose = []
    for s in npar:
        if re.fullmatch(r"参考文献|references?", s, re.I):
            break
        prose.append(s)
    for s in prose:
        for mo in SNUM_RE.finditer(s):
            x = norm_num(mo.group(0))
            if x not in seen:
                flip = x[1:] if x.startswith("-") else "-" + x
                out.append("新增数字 %s%s：…%s…" % (x, "（基准稿有 %s，换号或取绝对值）" % flip if flip in seen else "", s[max(0, mo.start() - 8):mo.end() + 8]))
    qb, qn = sum(s.count("⟦问") for s in bp + [c for r in br for c in r]), sum(s.count("⟦问") for s in npar + [c for r in nr for c in r])
    if qn < qb:
        out.append("⟦问 从 %d 处减到 %d 处：标记删除不等于已核实，逐条确认答案和出处" % (qb, qn))
    return out


def cmd_diff(a):
    out = diff_problems(a.base, a.new)
    for x in out:
        print("差异  " + x)
    print("比对：%d 处不一致。" % len(out))
    sys.exit(1 if out else 0)

# ------------------------------------------------------------------ sync (Word edits back into the markdown source)
SYNC_SKIP = re.compile(r"^\s*(?:\||\$\$|```|!\[|<(?!!--)|[-*+]\s|\d+[.)]\s|>|\[\^)|\$|\[\^\w+\]")
TOKEN_RE = re.compile(r"\{\{(?:res|stars):[^}]+\}\}")
LABEL_RE = re.compile(r"^\*\*([^*]+?[：:])\*\*")


def _sync_key(s):
    return re.sub(r"\s+", "", s).translate(str.maketrans({'"': "", "“": "", "”": "", "\\": "", "'": "", "‘": "", "’": "", "*": ""}))


def _sync_plain(block, m):
    """Text a block shows in Word: placeholders rendered, comments, heading marks, bold and escapes dropped."""
    t = STARS_TAG.sub(lambda mo: (stars_of(m, mo.group(1)) or "").replace("\\", "") if m else "", block)
    if m:
        t = render_text(t, m)[0]
    t = HTML_COMMENT.sub("", t)
    return re.sub(r"^#+\s*", "", t.replace("**", "").replace("\\*", "*")).strip()


def _sync_block(old, new, m):
    """Old markdown block rewritten with the Word text; placeholders whose rendered value is still there are put back."""
    warns, pos = [], 0
    head = re.match(r"^#+\s*", old)
    label = LABEL_RE.match(old)
    comments = "".join(re.findall(r"\s*<!--.*?-->", old, re.S))
    out = new
    for tok in TOKEN_RE.findall(old):
        val = _sync_plain(tok, m) if m else ""
        i = out.find(val, pos) if val else -1
        if tok.startswith("{{stars:"):
            if val and i == pos:
                out = out[:i] + tok + out[i + len(val):]
                pos = i + len(tok)
            continue
        if i < 0:
            warns.append("占位符 %s（原值 %s）在 Word 中被改动或删除，已按 Word 文本写入，请核对出处" % (tok, val))
            continue
        out = out[:i] + tok + out[i + len(val):]
        pos = i + len(tok)
    if label and out.startswith(label.group(1)):
        out = "**" + label.group(1) + "**" + out[len(label.group(1)):]
    old_nums = {norm_num(x) for x in SNUM_RE.findall(_sync_plain(old, m))}
    for x in SNUM_RE.findall(TOKEN_RE.sub("", out)):
        if norm_num(x) not in old_nums:
            warns.append("Word 中新增数字 %s：须来自结果登记或原始输出，请核对" % x)
    return (head.group(0) if head else "") + out + comments, warns


def cmd_sync(a):
    """Word is the working copy: carry prose edits made in the .docx back into its markdown source."""
    import difflib
    vault = vault_of(a)
    src = read_text(a.md).replace("\r\n", "\n")
    fm = re.match(r"^---\n.*?\n---\n", src, re.S)
    head, body = (fm.group(0), src[fm.end():]) if fm else ("", src)
    head += re.match(r"\n*", body).group(0)
    m = rmap(vault, project=getattr(a, "project", None), files=[a.md])[1] if TOKEN_RE.search(body) else None
    blocks = [b for b in re.split(r"\n\s*\n", body.strip("\n"))]
    editable = [not SYNC_SKIP.match(b) and "$" not in b and "[^" not in b for b in blocks]
    shown = [_sync_plain(b, m) for b in blocks]
    paras = manuscript(a.docx)[0]
    keys_md = [_sync_key(s) if editable[i] else "\0%d" % i for i, s in enumerate(shown)]
    keys_wd = [_sync_key(p) for p in paras]
    out, changed, warns = [], 0, []
    sm = difflib.SequenceMatcher(None, keys_md, keys_wd, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            out += blocks[i1:i2]
            continue
        olds, news = list(range(i1, i2)), paras[j1:j2]
        fixed = any(not editable[i] for i in olds)  # tables/math in the region: Word paragraphs cannot be placed safely
        n = 0  # Word paragraphs are paired with editable blocks only, in order
        for i in olds:
            if not editable[i]:
                out.append(blocks[i])
            elif n < len(news) and difflib.SequenceMatcher(None, keys_md[i], _sync_key(news[n])).ratio() >= 0.4:
                nb, w = _sync_block(blocks[i], news[n], m)
                out.append(nb)
                warns += ["第 %d 段：%s" % (i + 1, x) for x in w]
                changed += 1
                n += 1
            elif fixed:
                out.append(blocks[i])
                warns.append("第 %d 段在 Word 中找不到对应段落（多在表格或公式附近），保留原文未改：%s" % (i + 1, shown[i][:30]))
            else:
                changed += 1
                warns.append("第 %d 段在 Word 中已删除，已同步删除：%s" % (i + 1, shown[i][:30]))
        if fixed:
            warns += ["Word 中有 %d 段对不上 markdown（多为公式或表格附近的段落），未同步；若是新增正文请回 markdown 补入：%s" % (len(news) - n, p[:30]) for p in news[n:][:1]]
            continue
        for p in news[n:]:
            if any(_sync_key(p) == _sync_key(s) for s in shown):
                continue
            out.append(p)
            changed += 1
            warns.append("Word 中新增段落，已插入：%s" % p[:30])
    new_src = head + "\n\n".join(out) + "\n"
    if new_src == src:
        print("Word 与 markdown 一致，无需同步。")
        return
    bdir = os.path.join(os.path.dirname(os.path.abspath(a.md)), "versions")
    os.makedirs(bdir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(a.md))[0]
    bak = os.path.join(bdir, "%s-%s-before-sync.md" % (stem, datetime.datetime.now().strftime("%Y%m%d-%H%M%S")))
    shutil.copyfile(a.md, bak)
    with open(a.md, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(new_src)
    for x in warns:
        print("警告  " + x)
    print("已同步 %d 段到 %s（原稿备份 %s）；表格、公式、脚注、图和列表不自动同步，Word 中改了这些须回 markdown 手改。" % (changed, a.md, bak))


README_SECTIONS = (("数据可得性 / Data availability", r"数据可得|数据(来源与)?获取|data availability|data access"),
                   ("计算环境 / Computational requirements", r"计算环境|软件(与|及)?版本|computational requirements|software"),
                   ("运行说明 / Instructions", r"运行(说明|步骤|顺序)|instructions|how to run|replication steps"),
                   ("表图对照 / Tables and figures", r"表图(对照|清单)|list of (tables|exhibits)|tables? and figures?"))
MASTER_RE = re.compile(r"^(?:(?:00_)?(?:main|master|run_?all)\.(?:do|r|py|sh|m|jl)|makefile)$", re.I)
CODE_EXT = {".do", ".ado", ".r", ".py", ".m", ".jl", ".sas", ".sps", ".sh", ".ipynb"}
TEXT_EXT = CODE_EXT | {".md", ".txt", ".tex", ".bib", ".csv", ".qmd", ".rmd"}
OFFICE_EXT = {".docx", ".pptx", ".xlsx"}
ABS_PATH_RE = re.compile(r"(?<![\w])(?:[A-Za-z]:[\\/]|/Users/|/home/)")
INVISIBLE_RE = re.compile("[\u200b\u200c\u200d\u2060\u00ad\u202a-\u202e\u2066-\u2069]|(?<=.)\ufeff", re.S)
OFFICE_PEOPLE = re.compile(r"(<(dc:creator|cp:lastModifiedBy)>)(.+?)(</\2>)", re.S)


def _office_people(path, fix):
    import zipfile
    with zipfile.ZipFile(path) as z:
        items = [(i, z.read(i.filename)) for i in z.infolist()]
    core = next((d.decode("utf-8", "replace") for i, d in items if i.filename == "docProps/core.xml"), "")
    names = sorted({m.group(3).strip() for m in OFFICE_PEOPLE.finditer(core) if m.group(3).strip()})
    if names and fix:
        tmp = path + ".erc-tmp"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for i, d in items:
                if i.filename == "docProps/core.xml":
                    d = OFFICE_PEOPLE.sub(lambda m: m.group(1) + m.group(4), d.decode("utf-8")).encode("utf-8")
                z.writestr(i, d)
        os.replace(tmp, path)
    return names


def package_problems(vault, pkg, fix=False, project=None):
    """Blocking errors (README, sections, master script) and warnings (paths, hidden characters, author metadata,
    ledger scripts outside the package). --fix strips hidden characters and Office author fields."""
    if not os.path.isdir(pkg):
        return ["找不到复现包目录 %s" % relpath(pkg, vault)], [], []
    errors, warns, fixed, files = [], [], [], []
    for root, dirs, fs in os.walk(pkg):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        files += [os.path.join(root, f) for f in fs]
    rel = lambda p: os.path.relpath(p, pkg).replace("\\", "/")
    readme = next((p for p in files if os.path.dirname(p) == pkg and re.match(r"readme\.(md|txt)$", os.path.basename(p), re.I)), None)
    if not readme:
        errors.append("缺少顶层 README.md / README.txt")
    else:
        rt = read_text(readme)
        errors += ["README 缺少“%s”一节" % name for name, pat in README_SECTIONS if not re.search(pat, rt, re.I)]
    if not any(MASTER_RE.match(os.path.basename(p)) for p in files):
        errors.append("缺少一键运行的主脚本（main.do / master.do / run_all.R / main.py / Makefile 等）")
    abs_hits, hidden, people = [], [], []
    for p in files:
        ext = os.path.splitext(p)[1].lower()
        if ext in TEXT_EXT:
            try:
                with open(p, encoding="utf-8", newline="") as fh:
                    t = fh.read()
            except (UnicodeDecodeError, OSError):
                continue
            if ext in CODE_EXT and ABS_PATH_RE.search(t):
                abs_hits.append(rel(p))
            n = len(INVISIBLE_RE.findall(t))
            if n:
                hidden.append("%s(%d)" % (rel(p), n))
                if fix:
                    with open(p, "w", encoding="utf-8", newline="") as fh:
                        fh.write(INVISIBLE_RE.sub("", t))
                    fixed.append("已删除 %s 中 %d 个隐藏字符" % (rel(p), n))
        elif ext in OFFICE_EXT:
            try:
                names = _office_people(p, fix)
            except Exception as e:  # corrupt or encrypted file: report, never crash the audit
                warns.append("无法读取 %s 的元数据：%s" % (rel(p), e))
                continue
            if names:
                people.append("%s(%s)" % (rel(p), "、".join(names)))
                if fix:
                    fixed.append("已清空 %s 的作者元数据" % rel(p))
    if abs_hits:
        warns.append("代码含绝对路径（换机即失效）：%s" % ", ".join(abs_hits[:8]))
    if hidden and not fix:
        warns.append("含零宽/双向控制等隐藏字符：%s（--fix 可删除）" % ", ".join(hidden[:8]))
    if people and not fix:
        warns.append("Office 文件带作者元数据，双盲投稿前应清空：%s（--fix 可清空）" % ", ".join(people[:8]))
    pkg_rel = relpath(pkg, vault)
    proj = project or _project_from_path(vault, pkg)
    outside = sorted({e[k] for m in (rmap(vault, project=proj)[1], smap(vault, project=proj)[1]) for e in m["entries"].values()
                      for k in ("script",) if e.get(k) and not (e[k] + "/").startswith(pkg_rel + "/")})
    if outside and not pkg_rel.startswith(".."):
        warns.append("登记簿中 %d 个脚本不在复现包内（结果无法由复现包重现）：%s" % (len(outside), ", ".join(outside[:5])))
    if proj:  # the package holds copies; <project>/code/<lang>/ (or the old 09-Code/<lang>/<project>/) is the single source
        src = {}
        for lang in ("python", "R", "stata"):
            for root, _, fs in [w for d in (os.path.join(vault, "01-Research-Projects", proj, "code", lang),
                                            os.path.join(vault, "09-Code", lang, proj)) for w in os.walk(d)]:
                for f in fs:
                    src.setdefault(f.lower(), []).append(os.path.join(root, f))
        body = lambda q: open(q, "rb").read().replace(b"\r\n", b"\n")
        drift = [rel(p) for p in files if os.path.splitext(p)[1].lower() in CODE_EXT and os.path.basename(p).lower() in src
                 and all(body(q) != body(p) for q in src[os.path.basename(p).lower()])]
        if drift:
            warns.append("%d 个脚本与项目 code/ 下同名脚本不一致（复现包是复制品：改代码只改 code/ 再重新复制；只是改了相对路径可忽略）：%s"
                         % (len(drift), ", ".join(drift[:8])))
    return errors, warns, fixed


def cmd_package_check(a):
    vault = vault_of(a)
    errors, warns, fixed = package_problems(vault, os.path.abspath(a.dir), a.fix, project=getattr(a, "project", None))
    for x in fixed:
        print("修复  " + x)
    print_findings(errors, warns)
    print("复现包：错误 %d，警告 %d。" % (len(errors), len(warns)))
    sys.exit(1 if errors else 0)


STAGE_CHECKS = ("format_clean", "citations_resolved", "citations_verified", "results_linked", "claims_aligned", "no_open_questions",
                "specs_logged", "package_ready", "results_reproduced")
def stage_check(vault, name, files, project=None):
    """Error list for one named stage check (warnings are not stage blockers)."""
    md = [f for f in files if f.lower().endswith(".md") and os.path.isfile(f)]
    if name == "citations_resolved":
        return cite_problems(vault, md, strict=False)[0]
    if name == "citations_verified":
        return cite_problems(vault, md, strict=True)[0]
    if name == "results_linked":
        out = results_problems(vault, md, project=project)[0]
        # estimates were run but nothing is registered: an empty ledger has checked nothing, so it is not a pass
        logged, bare = len(smap(vault, project=project, files=md)[1]["entries"]), sum(len(bare_stats(read_text(f))) for f in md)
        if logged and bare and not rmap(vault, project=project, files=md)[1]["entries"]:
            out.append("结果登记簿为空，但稿件有 %d 处手写统计量、规格账本有 %d 个估计：先用 results import / register 登记，再用 results link 换成 {{res:id}}" % (bare, logged))
        return out
    if name == "format_clean":
        return format_problems(vault, md)[0]
    if name == "results_reproduced":
        return repro_problems(vault, md, project=project)[0]
    if name == "claims_aligned":
        return claim_problems(vault, md, strict=True, project=project)[0]
    if name == "specs_logged":
        rep, _ = spec_summary(vault, project=project)
        out = [] if rep["logged"] else ["规格账本为空：每次估计都须用 spec log 登记（含不报告的）"]
        return out + ["结果 %s 指向不存在的规格" % r for r in rep["dangling_results"]]
    if name == "package_ready":
        if not project:
            return ["package_ready 需要项目目录"]
        return package_problems(vault, os.path.join(vault, orc.PROJECTS_DIR, project, "replication"), project=project)[0]
    if name == "no_open_questions":
        return ["%s：有未回答的 ⟦问：%s⟧" % (relpath(f, vault), q[:30])
                for f in md for q in open_questions(read_text(f))]
    return ["未知检查项：%s" % name]


# ------------------------------------------------------------------ report
def cmd_report(a):
    vault = vault_of(a)
    proj = resolve_project(vault, getattr(a, "project", None))
    _, cm = cmap(vault)
    _, rm = rmap(vault, project=proj)
    st_counts = dict(Counter(e.get("status") for e in cm["entries"].values()))
    pd = None
    try:
        pd = paper_dir(a, vault)
    except SystemExit:
        pass
    manuscript = None
    if pd and os.path.isdir(pd):
        # measure only the latest live manuscript so multi-stage copies do not double-count
        for fname in ("final.md", "polished.md", "draft.md", "outline.md"):
            cand = os.path.join(pd, fname)
            if os.path.isfile(cand):
                manuscript = cand
                break
    drafts = [manuscript] if manuscript else []
    cited = set()
    linked, bare, openq = 0, 0, 0
    seen_claims = set()
    for f in drafts:
        t = read_text(f)
        cited |= set(draft_keys(t))
        linked += len(PLACEHOLDER.findall(strip_code(t)))
        bare += len(bare_stats(t))
        openq += len(open_questions(t))
        if os.path.basename(f).lower() != "outline.md":
            seen_claims.update(CLAIM_TAG_RE.findall(strip_code(t)))
    outline_path = os.path.join(pd, "outline.md") if pd else None
    defined_claims = set(OUTLINE_CLAIM_ROW_RE.findall(read_text(outline_path))) if (outline_path and os.path.isfile(outline_path)) else set()
    defined_ids = {x[0] for x in defined_claims}
    unknown = len([k for k in cited if k not in cm["entries"]])
    ok = len([k for k in cited if cm["entries"].get(k, {}).get("status") in OK_STATUS])
    rv = load(os.path.join(pd, "reviews.json"), None) if pd else None
    rep = {"manuscript": relpath(manuscript, vault) if manuscript else None,
           "citations_total": len(cm["entries"]), "citation_status": st_counts, "cited_keys": len(cited),
           "cited_verified": ok, "cited_unknown": unknown,
           "cited_verified_rate": round(ok / len(cited), 3) if cited else None,
           "results_registered": len(rm["entries"]), "numbers_linked": linked, "bare_statistics": bare,
           "numbers_linked_rate": round(linked / (linked + bare), 3) if (linked + bare) else None,
           "specs": {k: v for k, v in spec_summary(vault, project=proj)[0].items() if k in ("logged", "reported", "unreported")},
           "claims_defined": len(defined_ids), "claims_covered": len(defined_ids & seen_claims),
           "open_questions": openq,
           "refine": {"current": rv["current"], "rounds": [{k: r[k] for k in ("version", "decision", "fatal", "major", "minor")}
                                                           for r in rv["rounds"]]} if rv else None}
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return
    print("引文表 %d 条 %s；正文引用 %d 个，其中已核验 %d、不在表中 %d（核验率 %s）" % (
        rep["citations_total"], st_counts, rep["cited_keys"], ok, unknown, rep["cited_verified_rate"]))
    print("结果登记 %d 个；正文已链接 %d 处、未链接统计量 %d 处（链接率 %s）" % (
        rep["results_registered"], linked, bare, rep["numbers_linked_rate"]))
    if rep["specs"]["logged"]:
        print("规格账本：试 %(logged)d 个，报告 %(reported)d 个（详见 spec summary）" % rep["specs"])
    if defined_ids:
        print("主张覆盖：%d/%d（已定义 %d 条，正文已锚定 %d 条）" % (
            rep["claims_covered"], rep["claims_defined"], rep["claims_defined"], rep["claims_covered"]))
    print("未回答的 ⟦问⟧：%d" % openq)
    if rv:
        print("精修：当前 %s；" % rv["current"] + "；".join("%s %s" % (r["version"], r["decision"]) for r in rv["rounds"]))


# ------------------------------------------------------------------ review verify (advisory audit of reviewer output)
QUOTE_PATTERNS = [
    re.compile(r"「([^「」\n]{6,220})」"),
    re.compile(r"“([^“”\n]{6,220})”"),
    re.compile(r'"([^"\n]{12,220})"'),
]
SUGGESTED_BLOCK_RE = re.compile(r"```(?:yaml\s+)?suggested-references\s*\r?\n(.*?)```", re.S | re.I)


def _norm_ws(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s or "")).strip()


def _extract_quotes(review_text):
    clean = strip_code(review_text)
    seen, out = set(), []
    for pat in QUOTE_PATTERNS:
        for m in pat.finditer(clean):
            q = m.group(1).strip()
            nq = _norm_ws(q)
            if nq and nq not in seen:
                seen.add(nq)
                out.append(q)
    return out


def _parse_suggested_refs(review_text):
    """Parse minimal YAML-like list items inside ```yaml suggested-references ...``` blocks."""
    refs = []
    for m in SUGGESTED_BLOCK_RE.finditer(review_text):
        cur = None
        for raw in m.group(1).splitlines():
            ln = raw.strip()
            if not ln or ln.startswith("#") or ln == "[]":
                continue
            if ln.startswith("- "):
                if cur and (cur.get("title") or cur.get("doi")):
                    refs.append(cur)
                cur = {}
                ln = ln[2:].strip()
            if cur is None:
                continue
            kv = re.match(r"^([A-Za-z_]+)\s*:\s*(.*)$", ln)
            if kv:
                k, v = kv.group(1).lower(), kv.group(2).strip().strip("\"'")
                if v:
                    cur[k] = v
        if cur and (cur.get("title") or cur.get("doi")):
            refs.append(cur)
    return refs


REVIEW_SCORE_KEYS = ("ident", "contrib", "inst", "consist", "write")


def _review_consistency(rtext):
    """Reviewer-report problems a lenient evaluator talks itself into: a Fatal issue with a soft verdict, missing or out-of-range scores."""
    out = []
    fatal = re.findall(r"(?m)^[\s>*#\-]*(?:意见\s*)?\**(F\d+)\b", rtext)
    verdict = re.findall(r"(?m)(?:^\s*recommendation:\s*[\"']?|建议[^\n（(]{0,6}[：:]\s*)(拒绝|大修|小修|接受)", rtext)
    if fatal and any(v in ("小修", "接受") for v in verdict):
        out.append("存在 Fatal 问题（%s），结论却是 %s；Fatal 存在时应建议退回或大修" % (",".join(sorted(set(fatal))), "/".join(sorted(set(verdict)))))
    m = re.search(r"(?m)^\s*scores:\s*(\{[^}\n]*\}|\n(?:[ \t]+\w+:.*\n?)+)", rtext)
    if not m:
        out.append("缺少 scores 评分块")
    else:
        got = dict(re.findall(r"(\w+):\s*(-?\d+(?:\.\d+)?)", m.group(1)))
        miss = [k for k in REVIEW_SCORE_KEYS if k not in got]
        bad = [k for k in REVIEW_SCORE_KEYS if k in got and not 1 <= float(got[k]) <= 10]
        if miss or bad:
            out.append("评分键缺失 %s 或越界（须 1–10）%s" % (miss, bad))
    return out


def cmd_review_verify(a):
    """Advisory audit of a reviewer report: verify quoted manuscript passages (NFC) & suggested references."""
    if not os.path.isfile(a.review):
        sys.exit("找不到审稿报告：%s" % a.review)
    if not os.path.isfile(a.manuscript):
        sys.exit("找不到稿件文件：%s" % a.manuscript)
    rtext = read_text(a.review)
    mtext_norm = _norm_ws(read_text(a.manuscript))
    quotes = _extract_quotes(rtext)
    verified_q, unverified_q = [], []
    for q in quotes:
        if _norm_ws(q) in mtext_norm:
            verified_q.append(q)
        else:
            unverified_q.append(q)
    refs_raw = _parse_suggested_refs(rtext)
    refs_checked = []
    off = offline(a)
    for item in refs_raw:
        title = item.get("title", "")
        ctype = item.get("type", "chinese" if has_cjk(title) else "article")
        e = {"title": title, "year": item.get("year"), "doi": item.get("doi"), "type": ctype, "status": "unverified"}
        st = verify_entry(e, off)
        refs_checked.append({"title": title, "year": e.get("year"), "doi": e.get("doi"),
                             "status": st, "note": e.get("note_verify", "")})
    bad_refs = [r for r in refs_checked if r["status"] in ("mismatch", "unverified")]
    incons = _review_consistency(rtext)
    res = {"quotes_total": len(quotes), "quotes_verified": len(verified_q), "unverified_quotes": unverified_q,
           "suggested_refs": refs_checked, "consistency": incons}
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        for q in unverified_q:
            print("警告  UNVERIFIED_QUOTE（稿件中未找到该引述）：%s" % q[:80])
        for r in refs_checked:
            tag = "通过" if r["status"] == "verified" else ("人工" if r["status"] == "manual" else "警告")
            print("%s  推荐文献 [%s] %s%s" % (tag, r["status"], r["title"][:60], ("（%s）" % r["note"]) if r["note"] else ""))
        for c in incons:
            print("警告  INCONSISTENT（审稿结论与问题分级或评分不自洽）：%s" % c)
        print("审稿复核：引述 %d/%d 匹配，未匹配 %d；推荐文献 %d 条（待核/不符 %d）。" % (
            len(verified_q), len(quotes), len(unverified_q), len(refs_checked), len(bad_refs)))
    sys.exit(1 if (a.strict and (unverified_q or bad_refs or incons)) else 0)


# ------------------------------------------------------------------ cli

# --- layout check: where scripts, data, tables and figures belong ---------------------------------
LAYOUT_LANG = {".do": "stata", ".ado": "stata", ".r": "R", ".rmd": "R", ".py": "python", ".ipynb": "python"}
LAYOUT_DATA = {".dta", ".parquet", ".feather", ".sav", ".rds", ".rdata", ".sas7bdat", ".pkl", ".h5"}
LAYOUT_FIG = {".png", ".pdf", ".svg", ".eps", ".tif", ".tiff", ".jpg", ".jpeg"}
LAYOUT_TAB = {".csv", ".xlsx", ".xls", ".rtf"}
LAYOUT_ROOTS = ("01-research-projects", "03-data", "09-code", "06-data", "07-code")
LAYOUT_LEGACY = {"06-data": "03-data", "07-code": "09-code"}  # pre-rename names of an unmigrated vault: checked like the new ones
LAYOUT_EXEMPT = ("replication", "_sources", "archive", "attachments", "versions")  # versions/: timestamped backups by design
VERSION_RE = re.compile(r"(?i)(?:[_\-\s.](?:v\d+(?:[._]\d+)*|final|copy|bak|backup|old|new)|备份|副本|最终版?|\(\d+\))$")  # suffix only: v9_panel names a design, not a file version


def png_dpi(path):
    """(dpi or None, pixel width) from the PNG pHYs / IHDR chunks; (None, 0) if not a PNG."""
    try:
        with open(path, "rb") as fh:
            data = fh.read(1 << 16)
    except OSError:
        return None, 0
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None, 0
    width = int.from_bytes(data[16:20], "big")
    i = 8
    while i + 8 <= len(data):
        n = int.from_bytes(data[i:i + 4], "big")
        kind = data[i + 4:i + 8]
        if kind == b"pHYs" and i + 17 <= len(data):
            ppu = int.from_bytes(data[i + 8:i + 12], "big")
            return (round(ppu * 0.0254) if data[i + 16] == 1 else None), width
        if kind in (b"IDAT", b"IEND"):
            break
        i += 12 + n
    return None, width


def pdf_type3(path):
    """True if a PDF figure carries Type 3 (bitmap-like) fonts, which many journals reject; object streams are unpacked."""
    try:
        with open(path, "rb") as fh:
            data = fh.read(32 << 20)
    except OSError:
        return False
    if re.search(rb"/Subtype\s*/Type3\b", data):
        return True
    for m in re.finditer(rb"/ObjStm\b[^>]*>>\s*stream\r?\n", data):
        try:
            if re.search(rb"/Subtype\s*/Type3\b", zlib.decompressobj().decompress(data[m.end():])):
                return True
        except zlib.error:
            continue
    return False


def layout_problems(vault, project=None):
    errors, warns = [], []
    figs = {}
    for root, dirs, files in os.walk(vault):
        rel_root = relpath(root, vault)
        dirs[:] = [d for d in dirs if not d.startswith((".", "_erc")) and d != "Templates"]
        parts = [] if rel_root == "." else rel_root.split("/")
        low = [p.lower() for p in parts]
        if low:
            low[0] = LAYOUT_LEGACY.get(low[0], low[0])
        if not low or low[0] not in LAYOUT_ROOTS or any(p in LAYOUT_EXEMPT for p in low):
            continue
        if project and project not in parts:
            continue
        for f in files:
            stem, ext = os.path.splitext(f)
            ext = ext.lower()
            rel = "/".join(parts + [f])
            if ext not in LAYOUT_LANG and ext not in LAYOUT_DATA and ext not in LAYOUT_FIG and ext not in LAYOUT_TAB:
                continue
            if ext == ".pdf" and not (any("fig" in p or "图" in p for p in low)
                                      or any(os.path.exists(os.path.join(root, stem + x)) for x in (".png", ".jpg", ".tif"))):
                continue  # a PDF document (paper, report, annual report), not a figure
            if low[:2] == ["03-data", "raw"]:
                continue
            if VERSION_RE.search(stem):
                errors.append((rel, "文件名带版本后缀，改成固定文件名（旧版本由 results refresh 的 history 和 _erc-trash 管理）"))
            in_proj = low[0] == "01-research-projects" and len(low) >= 3
            if ext in LAYOUT_LANG:
                lang = LAYOUT_LANG[ext]
                if in_proj and len(parts) >= 4 and low[2] == "code" and parts[3] == lang:
                    pass
                elif low[0] == "09-code" and len(parts) >= 3 and parts[1] == lang:
                    if low[2] != "_shared":
                        warns.append((rel, "旧布局：项目脚本现放 01-Research-Projects/%s/code/%s/（只有多项目共用的留在 09-Code/%s/_shared/）" % (parts[2], lang, lang)))
                else:
                    errors.append((rel, "脚本应放在 01-Research-Projects/<项目>/code/%s/，多项目共用的放 09-Code/%s/_shared/" % (lang, lang)))
            elif ext in LAYOUT_DATA:
                if in_proj and low[2] == "data":
                    pass
                elif low[0] != "03-data":
                    errors.append((rel, "项目数据应放在 01-Research-Projects/<项目>/data/，多项目共用的放 03-Data/processed/_shared/"))
                elif low[1:2] == ["processed"] and (len(parts) < 3 or low[2] != "_shared"):
                    warns.append((rel, "旧布局：项目数据现放 01-Research-Projects/<项目>/data/，03-Data/processed/ 只放 _shared/ 共用数据"))
            elif in_proj and low[2] == "data":
                continue  # csv/xlsx in the project's data folder are data
            else:
                is_fig = ext in LAYOUT_FIG
                want = "figures" if is_fig else "tables"
                ok = (low[0] == "01-research-projects" and len(low) >= 4 and low[2] == "output" and low[3] == want)
                if is_fig and ok:
                    figs.setdefault(root, {}).setdefault(stem, set()).add(ext)
                if ok or (not is_fig and low[0] == "03-data"):  # csv/xlsx under 03-Data are data, not result tables
                    continue
                errors.append((rel, "图应放在 01-Research-Projects/<项目>/output/figures/" if is_fig else
                               "结果表应放在 01-Research-Projects/<项目>/output/tables/，数据应放在 03-Data/"))
    for root, stems in sorted(figs.items()):
        for stem, exts in sorted(stems.items()):
            rel = relpath(os.path.join(root, stem), vault)
            raster = exts & {".png", ".tif", ".tiff", ".jpg", ".jpeg"}
            vector = exts & {".pdf", ".svg", ".eps"}
            if raster and not vector:
                warns.append((rel, "缺矢量版（PDF），出版图同名导出 PDF 和 300 dpi PNG"))
            if vector and ".png" not in exts:
                warns.append((rel, "缺 PNG 版（300 dpi，供 Word 与预览）"))
            if ".pdf" in exts and pdf_type3(os.path.join(root, stem + ".pdf")):
                warns.append((rel + ".pdf", "内嵌 Type 3 字体，期刊常退回且文字不可编辑；用 Templates/plot-style 的样式（pdf.fonttype: 42）重新导出"))
            if ".png" in exts:
                dpi, width = png_dpi(os.path.join(root, stem + ".png"))
                if dpi is not None and dpi < 295:
                    warns.append((rel + ".png", "分辨率 %d dpi，低于 300 dpi" % dpi))
                elif dpi is None and 0 < width < 1200:
                    warns.append((rel + ".png", "未写分辨率且宽度仅 %d 像素，可能低于 300 dpi" % width))
    return layout_group(errors), layout_group(warns)



def layout_group(items, limit=3):
    """One line per finding, but one summary line when a folder has more than `limit` files with the same finding."""
    groups = {}
    for rel, msg in items:
        groups.setdefault((rel.rsplit("/", 1)[0] if "/" in rel else ".", msg), []).append(rel)
    out = []
    for (folder, msg), rels in groups.items():
        if len(rels) > limit:
            names = "、".join(r.rsplit("/", 1)[-1] for r in rels[:2])
            out.append("%s/（%d 个文件，如 %s）：%s" % (folder, len(rels), names, msg))
        else:
            out.extend("%s：%s" % (r, msg) for r in rels)
    return out

def cmd_layout_check(a):
    vault = vault_of(a)
    errors, warns = layout_problems(vault, getattr(a, "project", None))
    if a.json:
        print(json.dumps({"errors": errors, "warnings": warns}, ensure_ascii=False, indent=2))
    else:
        print_findings(errors, warns)
        print("layout check：错误 %d 条，提醒 %d 条（只报告，不移动文件）" % (len(errors), len(warns)))
    if errors:
        sys.exit(1)


# ------------------------------------------------------------------ archived diagnostics of raw data (do once, reuse)
DIAG_REL = os.path.join("03-Data", "metadata", "data-diagnostics.json")


def data_key(vault, p):
    ap = os.path.abspath(in_vault(vault, p))
    return ap, relpath(ap, vault) if orc.inside(ap, vault) else ap.replace("\\", "/")


def diag_state(vault, ap, e):
    """fresh | changed | none: is the archived diagnosis still about this file? (size+mtime first, SHA256 only if they moved)"""
    if not e or not os.path.isfile(os.path.join(vault, e["report"])):
        return "none"
    if not os.path.isfile(ap):
        return "changed"
    st = os.stat(ap)
    if st.st_size != e["size"]:
        return "changed"
    return "fresh" if st.st_mtime_ns == e["mtime_ns"] or sha256(ap) == e["sha256"] else "changed"


def cmd_data_status(a):
    vault = vault_of(a)
    ents = load(os.path.join(vault, DIAG_REL), {"entries": {}})["entries"]
    todo = 0
    for p in a.files or sorted(ents):
        ap, key = data_key(vault, p)
        e = ents.get(key)
        st = diag_state(vault, ap, e)
        todo += st != "fresh"
        if st == "fresh":
            print("已诊断  %s  %s  范围：%s  报告：%s（直接读报告，不重做）" % (key, e["diagnosed"][:10], e["scope"], e["report"]))
        elif st == "changed":
            print("已变化  %s  文件与 %s 的诊断不符或已缺失；重新诊断后再 data record（旧报告 %s）" % (key, e["diagnosed"][:10], e["report"]))
        else:
            print("未诊断  %s" % key)
    print("需要诊断 %d 个。" % todo)
    sys.exit(1 if todo else 0)


def cmd_data_record(a):
    vault = vault_of(a)
    rp = os.path.abspath(in_vault(vault, a.report))
    if not orc.inside(rp, os.path.join(vault, "03-Data", "metadata")) or not os.path.isfile(rp) or not read_text(rp).strip():
        sys.exit("诊断报告须是 03-Data/metadata/ 下已写好的文件：%s" % a.report)
    if not a.scope.strip():
        sys.exit("--scope 写明查了什么，例如：主键、重复、缺失、异常值、覆盖期")
    path = os.path.join(vault, DIAG_REL)
    orc.hold_lock(path)
    m = load(path, {"version": 1, "entries": {}})
    for p in a.files:
        ap, key = data_key(vault, p)
        if not os.path.isfile(ap):
            sys.exit("找不到数据文件：%s" % p)
        st = os.stat(ap)
        m["entries"][key] = {"sha256": sha256(ap), "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                             "report": relpath(rp, vault), "scope": a.scope.strip(), "diagnosed": now()}
        print("已存档  %s -> %s" % (key, relpath(rp, vault)))
    save(path, m)
    orc.ledger_append(vault, "data_diagnosed", n=len(a.files), report=relpath(rp, vault))


def _docx_accepted_text(path):
    """Extract accepted-changes plain text from a .docx using pure stdlib zipfile + ElementTree (skips w:del)."""
    import zipfile
    import xml.etree.ElementTree as ET
    w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path, "r") as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
    paras = []
    def walk(node, buf):
        if node.tag == w_ns + "del":
            return
        if node.tag == w_ns + "t" and node.text:
            buf.append(node.text)
            return
        for ch in node:
            walk(ch, buf)
    for p in root.iter(w_ns + "p"):
        buf = []
        walk(p, buf)
        line = "".join(buf).strip()
        if line:
            paras.append(line)
    return "\n".join(paras)


def _read_doc_plain(path):
    if str(path).lower().endswith(".docx"):
        return _docx_accepted_text(path)
    return read_text(path)


SUPP_RANGE_RE = re.compile(
    r"\b(?:Appendix\s+|Supplementary\s+)?(?:Tables?|Figures?|Figs?\.?)\s+([SA]\d+)\s*[-–—~]\s*([SA]?\d+)\b|"
    r"(?:附表|附图|补充表|补充图)\s*([SA]?\d+)\s*[-–—~]\s*([SA]?\d+)", re.I)
SUPP_SINGLE_RE = re.compile(
    r"\b(?:Appendix\s+|Supplementary\s+)?(?:Table|Figure|Fig\.?)\s+([SA]\d+)\b|"
    r"(?:附表|附图|补充表|补充图)\s*([SA]?\d+)", re.I)


def _extract_supp_refs(text):
    """Extract supplementary/appendix table & figure refs, blanking matched ranges before single-token scan."""
    refs = []
    def _blank(mo):
        refs.append(re.sub(r"\s+", " ", mo.group(0)).strip())
        return " " * (mo.end() - mo.start())
    rest = SUPP_RANGE_RE.sub(_blank, text)
    for mo in SUPP_SINGLE_RE.finditer(rest):
        refs.append(re.sub(r"\s+", " ", mo.group(0)).strip())
    return sorted(set(refs))


def _fit_whole_lines(seg_lines, budget):
    """Fit whole lines up to budget chars without splitting mid-line or mid-placeholder."""
    out, used, truncated = [], 0, False
    for ln in seg_lines:
        add = len(ln) + (1 if out else 0)
        if out and used + add > budget:
            truncated = True
            break
        if not out and len(ln) > budget:
            out.append(ln[:budget])
            truncated = True
            break
        out.append(ln)
        used += add
    return "\n".join(out), truncated


def cmd_envelope(a):
    """Build a compact global manuscript spine & scoped context envelope for localized edits."""
    import hashlib
    text = _read_doc_plain(a.file)
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    lines = text.splitlines()
    sections = []
    for i, ln in enumerate(lines, 1):
        mo = ATX_RE.match(ln)
        if mo:
            sections.append({"line": i, "level": len(mo.group(1)), "title": mo.group(2).strip()})
    cites = sorted({k for g in re.findall(r"\[([^\[\]]*@[^\[\]]*)\]", text) for k in re.findall(r"@([A-Za-z][A-Za-z0-9_:\-]*)", g)})
    results = sorted(set(re.findall(r"\{\{res:([A-Za-z0-9_.\-:]+)", text)))
    claims = sorted(set(re.findall(r"<!--\s*claim:\s*([A-Za-z0-9_\-]+)\s*-->", text)))
    supp_refs = _extract_supp_refs(text)
    scoped = None
    if a.section and sections:
        q = a.section.lower()
        hit = next((idx for idx, s in enumerate(sections) if q in s["title"].lower()), None)
        if hit is not None:
            start = sections[hit]["line"] - 1
            end = sections[hit + 1]["line"] - 1 if hit + 1 < len(sections) else len(lines)
            prev_tail = "\n".join(lines[max(0, start - 3):start]).strip()
            next_head = "\n".join(lines[end:min(len(lines), end + 3)]).strip()
            body, truncated = _fit_whole_lines(lines[start:end], a.max_chars)
            scoped = {"title": sections[hit]["title"], "start_line": start + 1, "end_line": end,
                      "prev_tail": prev_tail, "body": body, "next_head": next_head, "truncated": truncated}
    env = {"file": a.file, "sha256": sha, "lines": len(lines), "headings": sections,
           "citations": cites[:60], "results": results[:60], "claims": claims,
           "supp_refs": supp_refs[:40], "scoped": scoped}
    if a.json:
        print(json.dumps(env, ensure_ascii=False, indent=2))
        return
    print("# Manuscript Context Envelope (%s | sha:%s | %d lines)" % (os.path.basename(a.file), sha, len(lines)))
    print("## 标题脊柱（%d）" % len(sections))
    for s in sections[:40]:
        print("  %sL%d %s" % ("  " * (s["level"] - 1), s["line"], s["title"]))
    print("## 锚点统计：引文 %d | 结果 %d | 主张 %d" % (len(cites), len(results), len(claims)))
    if scoped:
        print("## 聚焦节：%s（L%d–L%d）" % (scoped["title"], scoped["start_line"], scoped["end_line"]))
        if scoped["prev_tail"]:
            print("> 上文衔接：\n" + scoped["prev_tail"])
        print(scoped["body"])
        if scoped["next_head"]:
            print("> 下文衔接：\n" + scoped["next_head"])


def cmd_handoff(a):
    """Write a compact (<2 KB) chapter-transition HANDOFF.md capsule + focused /compact command to defeat context rot."""
    import hashlib
    text = _read_doc_plain(a.file)
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    lines = text.splitlines()
    sections = []
    for i, ln in enumerate(lines, 1):
        mo = ATX_RE.match(ln)
        if mo:
            sections.append({"line": i, "level": len(mo.group(1)), "title": mo.group(2).strip()})
    cites = sorted({k for g in re.findall(r"\[([^\[\]]*@[^\[\]]*)\]", text) for k in re.findall(r"@([A-Za-z][A-Za-z0-9_:\-]*)", g)})
    results = sorted(set(re.findall(r"\{\{res:([A-Za-z0-9_.\-:]+)", text)))
    claims = sorted(set(re.findall(r"<!--\s*claim:\s*([A-Za-z0-9_\-]+)\s*-->", text)))
    open_qs = [m.strip() for m in re.findall(r"⟦问：[^⟧]+⟧", text)]
    tail = ""
    done_sec = a.section or ""
    if done_sec and sections:
        q = done_sec.lower()
        hit = next((idx for idx, s in enumerate(sections) if q in s["title"].lower()), None)
        if hit is not None:
            done_sec = sections[hit]["title"]
            end = sections[hit + 1]["line"] - 1 if hit + 1 < len(sections) else len(lines)
            seg = [ln for ln in lines[max(0, end - 5):end] if ln.strip()][-3:]
            tail = "\n".join(seg)
    nxt = (a.next or "下一节").strip()
    compact_cmd = "/compact 保留 paper/HANDOFF.md、下一节「%s」目标与未决问题，丢弃前序已落盘草稿与调试日志" % nxt
    spine = " / ".join(s["title"] for s in sections[:12]) or "无标题"
    md_lines = [
        "---",
        "type: paper-handoff",
        "file: %s" % os.path.basename(a.file),
        "sha256: %s" % sha,
        "---",
        "",
        "# 写作换节交接胶囊（Context Hygiene）",
        "- 稿件：`%s`（%d 行，sha `%s`）" % (os.path.basename(a.file), len(lines), sha),
        "- 脊柱：%s" % spine,
        "- 锚点：引文 %d | 结果 %d | 主张 %d | 未决 `⟦问⟧` %d" % (len(cites), len(results), len(claims), len(open_qs)),
        "- 刚完成：%s；下一节：**%s**" % (done_sec or "（未指定）", nxt),
    ]
    if open_qs:
        md_lines.append("- 待决问题：" + "；".join(open_qs[:5]))
    if tail:
        md_lines += ["", "## 上节末尾衔接", tail]
    root_dir = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if root_dir not in (".claude", ".agents"):
        root_dir = ".claude"
    md_lines += [
        "",
        "## 推荐瘦身与下节开工命令",
        "- 压缩当前会话：`%s`" % compact_cmd,
        "- 切片读下节：`python %s/scripts/paper_tools.py envelope %s --section \"%s\"`" % (root_dir, os.path.basename(a.file), nxt),
        "- 按节取证：`python %s/scripts/kb_search.py context \"<本段论点>\" --section literature|theory|empirical|results --vault .`" % root_dir,
        "",
    ]
    md = "\n".join(md_lines)
    written = None
    if a.write:
        out_p = os.path.join(os.path.dirname(os.path.abspath(a.file)), "HANDOFF.md")
        with open(out_p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(md)
        written = out_p
    payload = {"file": a.file, "sha256": sha, "lines": len(lines), "done_section": done_sec,
               "next_section": nxt, "open_questions": open_qs[:10], "compact_cmd": compact_cmd,
               "written": written, "bytes": len(md.encode("utf-8"))}
    if a.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(md)
        if written:
            print("已写入：%s（%d 字节）" % (written, payload["bytes"]))


TRIAD_LABEL_RE = re.compile(r"(?<![A-Za-z0-9])R(\d+)\s*[-–—.:#/\s]*C(?:omment)?\s*#?\s*(\d+)(?![A-Za-z0-9])", re.I)


def _norm_compare(text):
    return re.sub(r"\s+", " ", re.sub(r"[#*_`>]", "", text)).strip()


def cmd_triad_check(a):
    """Audit R&R revision triad: Clean manuscript, Track-Changes .docx (accepted), and Response letter."""
    import difflib
    clean_txt = _norm_compare(_read_doc_plain(a.clean))
    tracked_txt = _norm_compare(_read_doc_plain(a.tracked))
    ratio = round(difflib.SequenceMatcher(None, clean_txt, tracked_txt).ratio(), 4)
    errors, warns = [], []
    if clean_txt != tracked_txt:
        if ratio < 0.995:
            errors.append("Clean 稿与修订稿接受全部修改后的正文不一致（相似度 %.4f）；请核对是否漏同步改动" % ratio)
        else:
            warns.append("Clean 稿与修订稿接受修改后存在细微排版/标点差异（相似度 %.4f）" % ratio)
    resp_txt = _read_doc_plain(a.response)
    matches = list(TRIAD_LABEL_RE.finditer(resp_txt))
    labels = []
    empty_replies = []
    for i, mo in enumerate(matches):
        lbl = "R%s-C%s" % (mo.group(1), mo.group(2))
        labels.append(lbl)
        seg_end = matches[i + 1].start() if i + 1 < len(matches) else len(resp_txt)
        body = resp_txt[mo.end():seg_end].strip()
        if len(body) < 10:
            empty_replies.append(lbl)
    if not labels:
        errors.append("回复信未检测到审稿意见编号（如 R1-C1 / R1-Comment 1）")
    if empty_replies:
        errors.append("回复信中以下条目缺少实质回应：%s" % "、".join(empty_replies[:10]))
    out = {"ok": not errors, "clean_vs_tracked_ratio": ratio, "labels": labels,
           "empty_replies": empty_replies, "errors": errors, "warnings": warns}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print_findings(errors, warns)
        if not errors:
            print("三件套对账通过：Clean 与修订稿接受修改后一致（相似度 %.4f），回复信覆盖 %d 条意见（%s）。" % (
                ratio, len(labels), "、".join(labels[:8])))
    sys.exit(1 if errors else 0)


# ------------------------------------------------------------------ citation relevance gate (lexical + optional co-citation)
_EN_STOP = {
    "the", "and", "for", "with", "from", "that", "this", "into", "over", "under", "between", "among",
    "using", "based", "study", "analysis", "evidence", "empirical", "paper", "effect", "effects",
    "impact", "impacts", "role", "china", "chinese", "data", "panel", "model", "models",
}


def _content_tokens(text):
    """Language-agnostic content tokens: lowercased English words (len>=3) + CJK bigrams."""
    low = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", (text or "").lower())
    toks = set()
    for w in re.findall(r"[a-z]{3,}", low):
        if w not in _EN_STOP:
            toks.add(w)
    for seg in re.findall(r"[\u4e00-\u9fff]{2,}", low):
        for i in range(len(seg) - 1):
            toks.add(seg[i:i + 2])
    return toks


def _crossref_refs(doi):
    """Return set of referenced DOIs (lowercased) for a DOI via Crossref, or None if unavailable."""
    if not doi:
        return None
    cands = crossref_fetch(doi=doi)
    return set(cands[0].get("refs") or []) if cands else None


def cmd_cite_relevance(a):
    """Advisory topical relevance gate for citations: lexical fit + optional core-key co-citation.
    Never removes references automatically; emits LOW_RELEVANCE warnings for researcher review."""
    import refmgr  # same folder, standard library only
    vault = vault_of(a)
    _, m = cmap(vault)
    entries = m["entries"]
    thesis_txt = read_text(a.thesis) if os.path.isfile(a.thesis) else a.thesis
    thesis_toks = _content_tokens(thesis_txt)
    if not thesis_toks:
        sys.exit("论点文本为空，无法计算主题重合度。")
    used = sorted({k for f in a.files for k in draft_keys(read_text(f))}) if a.files else sorted(entries)
    core_keys = set(a.core_key or [])
    core_refs = set()
    cocite_checked = False
    if core_keys and not offline(a):
        for ck in sorted(core_keys):
            ce = entries.get(ck) or {}
            refs = _crossref_refs(ce.get("doi"))
            if refs is not None:
                cocite_checked = True
                core_refs |= refs
    rows, warns = [], []
    for k in used:
        e = entries.get(k)
        if not e:
            continue
        cand_txt = " ".join(str(e.get(fld) or "") for fld in ("title", "venue", "claim_scope"))
        ctoks = _content_tokens(cand_txt)
        inter = thesis_toks & ctoks
        score = round(len(inter) / max(min(len(thesis_toks), len(ctoks)), 1), 4) if ctoks else 0.0
        doi_l = refmgr.norm_doi(e.get("doi"))
        cocited = (k in core_keys) or (bool(doi_l) and doi_l in core_refs)
        flag = "RELEVANCE_OK"
        if score < a.min_score and not cocited:
            flag = "LOW_RELEVANCE"
            warns.append("@%s（%s）主题词面重合 %.3f < %.3f%s；请人工核对是否承重，不自动删除" % (
                k, (e.get("title") or "")[:40], score, a.min_score,
                " 且未见于核心文献共引" if cocite_checked else ""))
        rows.append({"key": k, "title": e.get("title", ""), "lexical_score": score,
                     "cocited": cocited, "status": flag})
    if a.json:
        print(json.dumps({"thesis_tokens": len(thesis_toks), "cocite_checked": cocite_checked,
                          "low_relevance": sum(1 for r in rows if r["status"] == "LOW_RELEVANCE"),
                          "entries": rows}, ensure_ascii=False, indent=2))
    else:
        print_findings([], warns)
        print("引文相关性复核（advisory）：检查 %d 条，LOW_RELEVANCE 预警 %d 条（仅提示，不自动删除）。" % (
            len(rows), len(warns)))
    sys.exit(0)


# ------------------------------------------------------------------ who supports / opposes which claim, across many papers
STANCES = {"支持": "🟢", "反对": "🔴", "有条件": "🟡", "未发现": "⚪"}
STANCE_COLS = ("topic", "claim", "key", "stance", "finding", "design", "condition", "locator", "source")


def paper_label(key, e):
    """作者（年份） of a citation-map entry; the bare key when no author is registered."""
    names = []
    for n in e.get("authors") or []:
        n = n.strip()
        if n:
            names.append(n if re.search(r"[一-鿿]", n) else n.split(",")[0] if "," in n else n.split()[-1])
    if not names:
        return "@" + key
    who = names[0] if len(names) == 1 else "%s和%s" % tuple(names) if len(names) == 2 else names[0] + "等"
    return "%s（%s）" % (who, e.get("year") or "年份未登记")


def cmd_cite_stance(a):
    """Align the views of many papers claim by claim. Reads what was extracted; never infers a stance itself."""
    vault = vault_of(a)
    entries = cmap(vault)[1]["entries"]
    with open(a.csv, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        lack = [c for c in ("topic", "claim", "key", "stance") if c not in (rd.fieldnames or [])]
        if lack:
            sys.exit("缺少列：%s（全部列：%s）" % ("、".join(lack), ",".join(STANCE_COLS)))
        rows = [{c: (r.get(c) or "").strip() for c in STANCE_COLS} for r in rd]
    errs, warns, seen, topics = [], [], {}, {}
    for i, r in enumerate(rows, 2):
        if not any(r.values()):
            continue
        r["key"] = r["key"].lstrip("@")
        tag = "第 %d 行 @%s" % (i, r["key"])
        if not (r["topic"] and r["claim"] and r["key"]):
            errs.append("第 %d 行：topic、claim、key 都要填" % i)
            continue
        if r["stance"] not in STANCES:
            errs.append("%s：stance 只能是 %s（没谈到这个观点的文献不用列）" % (tag, "/".join(STANCES)))
            continue
        k = (r["topic"], r["claim"], r["key"])
        if k in seen:
            errs.append("%s：同一观点重复登记（第 %d 行）；结论随条件变化就合并成一行“有条件”" % (tag, seen[k]))
            continue
        seen[k] = i
        if r["key"] not in entries:
            warns.append("%s：不在引文表里，先 cite add" % tag)
        if r["source"] not in ("fulltext", "abstract"):
            warns.append("%s：source 未写 fulltext 或 abstract，按未读全文处理" % tag)
        if r["source"] == "fulltext" and not r["locator"]:
            warns.append("%s：缺 locator（页码或表号）" % tag)
        if r["stance"] == "有条件" and not r["condition"]:
            warns.append("%s：“有条件”要写明条件" % tag)
        topics.setdefault(r["topic"], {}).setdefault(r["claim"], []).append(r)
    if not errs and not topics:
        errs.append("表里没有可用的行")
    print_findings(errs, warns)
    if errs:
        sys.exit(1)

    def cell(s):
        return s.replace("|", "\\|").replace("\n", " ")

    def name(r):
        return cell(paper_label(r["key"], entries.get(r["key"], {}))) + ("" if r["source"] == "fulltext" else "†")

    out = ["# 观点对齐表", "", "%s。空格表示该文没有谈到这个观点；† 表示未读全文，不宜单独作为依据。" % " ".join(
        "%s %s" % (v, k) for k, v in STANCES.items()),
        "“未发现”指估计不显著或未见证据，不等于反对。篇数只说明文献分布，不代表哪一方正确：先看设计与条件。"]
    for topic, claims in topics.items():
        out += ["", "## " + topic, "", "| 观点 | 🟢 支持 | 🔴 反对 | 🟡 有条件 | ⚪ 未发现 |", "|---|---|---|---|---|"]
        for n, (claim, rs) in enumerate(claims.items(), 1):
            out.append("| C%d %s | %s |" % (n, cell(claim), " | ".join(
                "**%d** %s" % (len(g), "、".join(name(r) for r in g)) if g else "0"
                for g in ([r for r in rs if r["stance"] == s] for s in STANCES))))
        papers = {}
        for claim, rs in claims.items():
            for r in rs:
                papers.setdefault(r["key"], {})[claim] = r
        order = sorted(papers, key=lambda k: (str(entries.get(k, {}).get("year") or "9999"), k))
        out += ["", "**逐篇对照**（按年份）", "", "| 文献 | %s |" % " | ".join("C%d" % (i + 1) for i in range(len(claims))),
                "|---|" + ":-:|" * len(claims)]
        for k in order:
            read = {"source": "fulltext" if all(r["source"] == "fulltext" for r in papers[k].values()) else ""}
            out.append("| %s | %s |" % (name(dict(read, key=k)), " | ".join(
                STANCES[papers[k][c]["stance"]] if c in papers[k] else "" for c in claims)))
        for n, (claim, rs) in enumerate(claims.items(), 1):
            out += ["", "### C%d %s" % (n, claim), "", "| 立场 | 文献 | 具体发现 | 数据与设计 | 成立条件 | 出处 |", "|---|---|---|---|---|---|"]
            for r in sorted(rs, key=lambda r: list(STANCES).index(r["stance"])):
                out.append("| %s %s | %s | %s | %s | %s | %s |" % (STANCES[r["stance"]], r["stance"], name(r), *(
                    cell(r[c]) or "未填" for c in ("finding", "design", "condition", "locator"))))
            if len({r["stance"] for r in rs}) > 1:
                out += ["", "分歧来自：⟦问：样本、制度、测量、识别还是概念不同？哪一方更可信，依据是什么？⟧"]
    text = "\n".join(out) + "\n"
    if a.output:
        with open(a.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("已写入 %s：%d 个主题、%d 个观点、%d 篇文献。" % (
            a.output, len(topics), sum(map(len, topics.values())), len({k[2] for k in seen})))
    else:
        print(text)


# ------------------------------------------------------------------ double-blind anonymization & reversal manifest
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
ORCID_RE = re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[0-9X]\b")
GRANT_RE = re.compile(
    r"(国家自然科学基金|国家社会科学基金|教育部人文社科|博士后科学基金|基金项目|资助项目|项目批准号|项目编号|"
    r"\bNSFC\b|\bGrant\s*(?:No\.?|#)?\s*[A-Z0-9-]{4,}|\\thanks\{)",
    re.I,
)
SELF_CITE_RE = re.compile(
    r"(我们在(?:前文|此前|以往|前期|另一篇)|笔者(?:曾|此前|在前期)|作者此前|"
    r"\bour\s+(?:previous|prior|earlier)\s+(?:work|paper|study|results?)\b|"
    r"\bwe\s+(?:previously|earlier)\s+(?:showed|found|proposed|demonstrated)\b)",
    re.I,
)
IDENT_URL_RE = re.compile(r"https?://(?:github\.com|gitlab\.com|bitbucket\.org|orcid\.org|scholar\.google\.com|[\w-]+\.github\.io)/[^\s)\]>\"']+", re.I)
ACK_HEADING_RE = re.compile(r"^(?:#{1,4}\s*|\*\*)(?:致谢|鸣谢|作者简介|基金项目|Acknowledgments?|Acknowledgements?|Funding|Author\s+Note)", re.I)
ANON_PLACEHOLDER_RE = re.compile(r"(\[?\s*(?:Anonymous|ANONYMOUS|REDACTED|匿名作者|匿名处理|待补作者)\s*\]?|anonymous\.4open\.science)", re.I)
SUPP_LEAK_NAMES = {".git", "AUTHORS", "AUTHORS.md", "CONTRIBUTORS", "CONTRIBUTORS.md"}


def anonymize_scan_files(vault, files, names=(), supp_dir=None):
    """Scan draft files (md/tex/txt/docx/xlsx/pptx) and optional supplementary dir for double-blind leaks."""
    findings = []
    name_pats = [re.compile(re.escape(n.strip()), re.I) for n in names if n.strip()]

    def add(sev, kind, path, line_no, snippet):
        findings.append({"severity": sev, "kind": kind, "file": relpath(path, vault),
                         "line": line_no, "snippet": snippet.strip()[:120]})

    for f in files:
        if not os.path.isfile(f):
            add("ERROR", "missing-file", f, 0, "找不到文件")
            continue
        ext = os.path.splitext(f)[1].lower()
        if ext in OFFICE_EXT:
            try:
                for p in _office_people(f, False):
                    add("ERROR", "office-metadata", f, 0, "Office 作者元数据：%s" % p)
            except Exception as ex:
                add("WARN", "office-read-error", f, 0, str(ex))
            if ext == ".docx":
                txt = _docx_accepted_text(f)
            else:
                continue
        else:
            txt = read_text(f)
        for i, line in enumerate(txt.splitlines(), 1):
            if ACK_HEADING_RE.search(line.strip()):
                add("ERROR", "ack-or-author-block", f, i, line)
            if EMAIL_RE.search(line):
                add("ERROR", "email", f, i, EMAIL_RE.search(line).group(0))
            if ORCID_RE.search(line):
                add("ERROR", "orcid", f, i, ORCID_RE.search(line).group(0))
            if GRANT_RE.search(line):
                add("ERROR", "grant-funding", f, i, line)
            if IDENT_URL_RE.search(line):
                add("ERROR", "identifying-url", f, i, IDENT_URL_RE.search(line).group(0))
            if ABS_PATH_RE.search(line):
                add("WARN", "abs-path", f, i, line)
            if SELF_CITE_RE.search(line):
                add("WARN", "first-person-self-cite", f, i, line)
            for np in name_pats:
                if np.search(line):
                    add("ERROR", "author-or-affiliation-name", f, i, line)
    if supp_dir and os.path.isdir(supp_dir):
        for root, dirs, fs in os.walk(supp_dir):
            for d in list(dirs):
                if d in SUPP_LEAK_NAMES:
                    add("ERROR", "supp-vcs-metadata", os.path.join(root, d), 0, "补充材料包含 %s 目录" % d)
                    dirs.remove(d)
            for fn in fs:
                p = os.path.join(root, fn)
                if fn in SUPP_LEAK_NAMES:
                    add("WARN", "supp-author-file", p, 0, "补充材料包含作者标识文件 %s" % fn)
                elif os.path.splitext(fn)[1].lower() in OFFICE_EXT:
                    try:
                        for nm in _office_people(p, False):
                            add("ERROR", "supp-office-metadata", p, 0, "Office 作者元数据：%s" % nm)
                    except Exception:
                        pass
    return findings


def cmd_anonymize_scan(a):
    vault = vault_of(a)
    names = [x for x in (a.names or "").split(",") if x.strip()]
    findings = anonymize_scan_files(vault, a.files, names=names, supp_dir=a.supp)
    errs = [x for x in findings if x["severity"] == "ERROR"]
    warns = [x for x in findings if x["severity"] == "WARN"]
    if a.manifest:
        lines = [
            "# Anonymization Reversal Manifest（切勿随双盲稿件上传）",
            "",
            "- 生成时间：%s" % now(),
            "- 扫描对象：%s" % ", ".join(relpath(f, vault) for f in a.files),
            "",
            "| 状态 | 级别 | 类型 | 文件 | 行号 | 原始片段（录用后还原依据） |",
            "|---|---|---|---|---|---|",
        ]
        for x in findings:
            snip = x["snippet"].replace("|", "\\|").replace("\n", " ")
            lines.append("| pending | %s | %s | `%s` | %d | %s |" % (
                x["severity"], x["kind"], x["file"], x["line"], snip))
        os.makedirs(os.path.dirname(os.path.abspath(a.manifest)), exist_ok=True)
        with open(a.manifest, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
    if a.json:
        print(json.dumps({"ok": not errs and (not a.strict or not warns), "errors": len(errs),
                          "warnings": len(warns), "findings": findings, "manifest": a.manifest or ""},
                         ensure_ascii=False, indent=2))
    else:
        print_findings(
            ["[%s] %s:%d — %s" % (x["kind"], x["file"], x["line"], x["snippet"]) for x in errs],
            ["[%s] %s:%d — %s" % (x["kind"], x["file"], x["line"], x["snippet"]) for x in warns],
        )
        print("双盲匿名化扫描：错误 %d，警告 %d。%s" % (
            len(errs), len(warns), ("已写入可逆清单 " + relpath(a.manifest, vault)) if a.manifest else ""))
    fail = bool(errs) or (a.strict and bool(warns))
    sys.exit(1 if fail else 0)


def cmd_anonymize_restore_check(a):
    vault = vault_of(a)
    errors, warns = [], []
    for f in a.files:
        txt = _docx_accepted_text(f) if f.lower().endswith(".docx") else read_text(f)
        for i, line in enumerate(txt.splitlines(), 1):
            m = ANON_PLACEHOLDER_RE.search(line)
            if m:
                errors.append("%s:%d 仍残留匿名占位符 %r" % (relpath(f, vault), i, m.group(0)))
    if a.manifest:
        if not os.path.isfile(a.manifest):
            errors.append("找不到匿名还原清单 %s" % relpath(a.manifest, vault))
        else:
            pending = sum(1 for ln in read_text(a.manifest).splitlines() if ln.startswith("| pending |"))
            if pending:
                warns.append("%s 仍有 %d 项待核对还原（请确认录用终稿已恢复作者/基金/链接并将状态改为 restored）" % (
                    relpath(a.manifest, vault), pending))
    if a.json:
        print(json.dumps({"ok": not errors, "errors": errors, "warnings": warns}, ensure_ascii=False, indent=2))
    else:
        print_findings(errors, warns)
        print("录用还原核查：错误 %d，警告 %d。" % (len(errors), len(warns)))
    sys.exit(1 if errors else 0)


# ------------------------------------------------------------------ structured review triage & priority matrix
TRIAGE_CLASSES = ("misunderstanding", "real_flaw", "requested_experiment", "clarification", "disagreement")
TRIAGE_LEVELS = ("high", "medium", "low")
REVIEWER_HDR_RE = re.compile(r"^\s*(?:#{1,3}\s*)?(?:Reviewer\s*#?\s*(\d+)|审稿人\s*#?\s*(\d+)|专家\s*([一二三四五六七八九十\d]+))", re.I)
CONCERN_ITEM_RE = re.compile(r"^\s*(?:[-*]|\d+[\.\)）、]|\(\d+\)|（\d+）)\s+(.+)$")
SEV_WEIGHT = {"high": 3, "medium": 2, "low": 1}
EFF_WEIGHT = {"low": 3, "medium": 2, "high": 1}


def parse_raw_reviews(text):
    """Parse raw reviewer comments into atomic concern dicts R<n>.<k>."""
    concerns = []
    rev_idx, item_idx = 0, 0
    for line in text.splitlines():
        m = REVIEWER_HDR_RE.match(line)
        if m:
            rev_idx += 1
            item_idx = 0
            continue
        im = CONCERN_ITEM_RE.match(line)
        if im:
            if rev_idx == 0:
                rev_idx = 1
            item_idx += 1
            body = im.group(1).strip()
            concerns.append({
                "id": "R%d.%d" % (rev_idx, item_idx),
                "reviewer": "R%d" % rev_idx,
                "text": body,
                "classification": None,
                "severity": None,
                "effort": None,
                "evidence_anchor": "",
                "response_strategy": "",
                "topic": "",
            })
    return concerns


def cmd_review_triage(a):
    vault = vault_of(a)
    if a.validate:
        data = load(a.validate, None)
        if not isinstance(data, dict) or not isinstance(data.get("concerns"), list):
            sys.exit("无效的 triage JSON：%s" % a.validate)
        concerns = data["concerns"]
        errors = []
        topic_revs = {}
        for c in concerns:
            cid = c.get("id", "?")
            cls = c.get("classification")
            sev = c.get("severity")
            eff = c.get("effort")
            if cls not in TRIAGE_CLASSES:
                errors.append("%s 缺少有效 classification（须为 %s）" % (cid, "/".join(TRIAGE_CLASSES)))
            if sev not in TRIAGE_LEVELS:
                errors.append("%s 缺少有效 severity（high/medium/low）" % cid)
            if eff not in TRIAGE_LEVELS:
                errors.append("%s 缺少有效 effort（high/medium/low）" % cid)
            if cls == "misunderstanding" and not str(c.get("evidence_anchor") or "").strip():
                errors.append("%s 标为 misunderstanding 但缺少原文定位锚点 evidence_anchor" % cid)
            tp = str(c.get("topic") or "").strip().lower()
            if tp:
                topic_revs.setdefault(tp, set()).add(c.get("reviewer", ""))
        if errors:
            if a.json:
                print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False, indent=2))
            else:
                print_findings(errors, [])
            sys.exit(1)
        ranked = []
        for c in concerns:
            tp = str(c.get("topic") or "").strip().lower()
            multi = bool(tp and len(topic_revs.get(tp, ())) >= 2)
            base_sev = c["severity"]
            eff_sev = "high" if (multi and base_sev == "medium") else ("medium" if (multi and base_sev == "low") else base_sev)
            score = SEV_WEIGHT[eff_sev] * 2 + EFF_WEIGHT[c["effort"]] + (2 if multi else 0)
            band = "MUST" if eff_sev == "high" else ("SHOULD" if eff_sev == "medium" else "BRIEF")
            row = dict(c, effective_severity=eff_sev, multi_reviewer=multi, priority_score=score, band=band)
            ranked.append(row)
        ranked.sort(key=lambda r: (-r["priority_score"], r["id"]))
        total_w = sum(r["priority_score"] for r in ranked) or 1
        if a.budget:
            for r in ranked:
                r["budget_alloc"] = max(int(round(a.budget * r["priority_score"] / total_w)), 50)
        if a.matrix:
            mlines = [
                "# 审稿意见分诊与优先级矩阵",
                "",
                "| 级别 | ID | 审稿人 | 类别 | 有效严重度 | 工作量 | 多人同提 | 原文锚点 | 回应策略 |%s" % (" 字数预算 |" if a.budget else ""),
                "|---|---|---|---|---|---|---|---|---|%s" % ("---|" if a.budget else ""),
            ]
            for r in ranked:
                bud = (" %d |" % r["budget_alloc"]) if a.budget else ""
                mlines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |%s" % (
                    r["band"], r["id"], r["reviewer"], r["classification"], r["effective_severity"],
                    r["effort"], "是" if r["multi_reviewer"] else "否",
                    r.get("evidence_anchor", "") or "—", r.get("response_strategy", "") or "—", bud))
            os.makedirs(os.path.dirname(os.path.abspath(a.matrix)), exist_ok=True)
            with open(a.matrix, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("\n".join(mlines) + "\n")
        if a.json:
            print(json.dumps({"ok": True, "count": len(ranked), "ranked": ranked}, ensure_ascii=False, indent=2))
        else:
            print("审稿分诊校验通过：共 %d 条（MUST %d / SHOULD %d / BRIEF %d）。" % (
                len(ranked),
                sum(1 for r in ranked if r["band"] == "MUST"),
                sum(1 for r in ranked if r["band"] == "SHOULD"),
                sum(1 for r in ranked if r["band"] == "BRIEF"),
            ))
        sys.exit(0)
    if not a.review or not os.path.isfile(a.review):
        sys.exit("请提供审稿意见文件，或用 --validate <triage.json> 校验并生成优先级矩阵。")
    concerns = parse_raw_reviews(read_text(a.review))
    if not concerns:
        sys.exit("未解析到编号/列表形式的审稿意见条目；请先加 Reviewer #N 标题与列表项。")
    payload = {"source": relpath(a.review, vault), "ts": now(), "concerns": concerns}
    if a.out:
        save(a.out, payload)
    if a.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("已解析 %d 条审稿意见（%d 位审稿人）%s；请填写 classification/severity/effort（misunderstanding 必填 evidence_anchor）后运行 --validate。" % (
            len(concerns), len({c["reviewer"] for c in concerns}), (" -> " + relpath(a.out, vault)) if a.out else ""))
    sys.exit(0)


# ------------------------------------------------------------------ originality & self-recycling pre-check
def _shingles(text, k=5):
    """Mixed Chinese/English k-grams for zero-dependency overlap estimation."""
    units = re.findall(r"[\u4e00-\u9fff]|[a-z0-9]+", (text or "").lower())
    if len(units) < k:
        return set()
    return {" ".join(units[i:i + k]) for i in range(len(units) - k + 1)}


def cmd_originality_check(a):
    vault = vault_of(a)
    if not os.path.isfile(a.draft):
        sys.exit("找不到草稿 %s" % a.draft)
    draft_txt = strip_code(read_text(a.draft))
    draft_sh = _shingles(draft_txt, a.k)
    matches, internal_dups = [], []
    for src in (a.against or []):
        if not os.path.isfile(src):
            continue
        ssh = _shingles(strip_code(read_text(src)), a.k)
        if not draft_sh or not ssh:
            continue
        inter = draft_sh & ssh
        ratio = round(len(inter) / max(len(draft_sh), 1), 4)
        if ratio >= a.threshold:
            matches.append({"source": relpath(src, vault), "overlap": ratio, "shared_shingles": len(inter),
                            "sample": sorted(inter)[:3]})
    paras = [p.strip() for p in re.split(r"\r?\n\s*\r?\n", draft_txt) if len(p.strip()) >= 60 and not p.strip().startswith("#")]
    psh = [_shingles(p, a.k) for p in paras]
    for i in range(len(paras)):
        for j in range(i + 1, len(paras)):
            if not psh[i] or not psh[j]:
                continue
            ov = len(psh[i] & psh[j]) / max(min(len(psh[i]), len(psh[j])), 1)
            if ov >= 0.4:
                internal_dups.append({"para_a": i + 1, "para_b": j + 1, "overlap": round(ov, 3),
                                      "excerpt": paras[i][:60]})
    sents = [s.strip() for s in re.split(r"[。！？.!?;\n]+", draft_txt) if 20 <= len(s.strip()) <= 90]
    distinctive = sorted(set(sents), key=lambda s: -len(s))[:a.distinctive]
    caveat = "范围说明：本工具仅基于本地 k-gram 对比已提供的对照文献与稿件内部段落，不访问出版商私有库，不能替代知网/iThenticate 官方查重。"
    flagged = bool(matches or internal_dups)
    if a.json:
        print(json.dumps({"flagged": flagged, "caveat": caveat, "source_matches": matches,
                          "internal_duplicates": internal_dups, "distinctive_phrases": distinctive},
                         ensure_ascii=False, indent=2))
    else:
        for m in matches:
            print("警告  与 %s 重合 %.1f%%（%d 个 %d-gram）" % (m["source"], m["overlap"] * 100, m["shared_shingles"], a.k))
        for d in internal_dups:
            print("警告  稿件内部第 %d 段与第 %d 段重复 %.1f%%（%s…）" % (d["para_a"], d["para_b"], d["overlap"] * 100, d["excerpt"]))
        print("原创性预检：对照源命中 %d 份，内部重复 %d 处，提取高辨识短语 %d 条。" % (
            len(matches), len(internal_dups), len(distinctive)))
        print(caveat)
    sys.exit(2 if flagged and a.strict else 0)


# ------------------------------------------------------------------ venue template freshness check
def cmd_venue_check(a):
    vault = vault_of(a)
    if not os.path.isfile(a.file):
        sys.exit("找不到期刊模板 %s" % a.file)
    txt = read_text(a.file)
    fm = {}
    m = re.match(r"^---\s*\n(.*?)\n---", txt, re.S)
    if m:
        for line in m.group(1).splitlines():
            km = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line.strip())
            if km:
                fm[km.group(1)] = km.group(2).strip().strip("\"'")
    warns = []
    verified = fm.get("verified_against_official", "").lower() == "true"
    src_url = fm.get("source_url", "")
    vdate = fm.get("verified_at", "")
    max_age = int(fm.get("max_age_days") or 180)
    if not verified:
        warns.append("verified_against_official 不为 true：使用前必须按期刊官网最新投稿须知核验")
    if not src_url:
        warns.append("缺少 source_url（官方投稿须知链接）")
    if not vdate:
        warns.append("缺少 verified_at（最近核验日期 YYYY-MM-DD）")
    else:
        try:
            age = (datetime.date.today() - datetime.date.fromisoformat(vdate[:10])).days
            if age > max_age:
                warns.append("上次核验距今 %d 天（超过 %d 天上限），规则可能已变更，请重新核验" % (age, max_age))
        except ValueError:
            warns.append("verified_at 日期格式无效：%s" % vdate)
    if a.json:
        print(json.dumps({"ok": not warns, "file": relpath(a.file, vault), "venue": fm.get("venue", ""),
                          "verified": verified, "warnings": warns}, ensure_ascii=False, indent=2))
    else:
        print_findings([], warns)
        print("期刊模板新鲜度核查（%s）：%s" % (fm.get("venue") or os.path.basename(a.file),
                                            "通过" if not warns else ("发现 %d 项待核验" % len(warns))))
    sys.exit(1 if (warns and a.strict) else 0)


# ------------------------------------------------------------------ venue init (CFP / Author Guidelines parser for econ/mgmt/soc/interdisciplinary)
DISCIPLINE_DEFAULTS = {
    "econ": {"label": "经济学", "cite": "作者—年份制（AER / 经济研究体例）", "extras": ["JEL 分类号", "数据与代码复现包政策"]},
    "mgmt": {"label": "管理学", "cite": "APA / 管理世界作者—年份制", "extras": ["伦理审批/IRB（实验与问卷）", "量表与样本可得性声明"]},
    "soc": {"label": "社会学", "cite": "ASA / Chicago / 社会学研究体例", "extras": ["伦理审批/IRB 与受访者脱敏说明", "田野/调查数据获取说明"]},
    "interdisciplinary": {"label": "交叉学科", "cite": "作者—年份制（按目标期刊官网核准）", "extras": ["跨学科术语口径说明", "数据/代码与伦理声明"]},
}


def parse_venue_guidelines(text):
    """Extract social-science submission rules from CFP / author guidelines text; unknowns stay empty."""
    out = {}
    m_wc = re.search(r"(\d[\d,]{2,})\s*(?:字|汉字|字符)(?:以内|以下|左右)?", text)
    if m_wc:
        out["max_chars"] = int(m_wc.group(1).replace(",", ""))
    m_ew = re.search(r"(\d[\d,]{2,})\s*words?", text, re.I)
    if m_ew:
        out["max_words"] = int(m_ew.group(1).replace(",", ""))
    m_pg = re.search(r"(\d{1,3})\s*(?:页|pages?)", text, re.I)
    if m_pg:
        out["max_pages"] = int(m_pg.group(1))
    if re.search(r"双盲|double[- ]blind", text, re.I):
        out["blind"] = "double-blind"
    elif re.search(r"单盲|single[- ]blind", text, re.I):
        out["blind"] = "single-blind"
    if re.search(r"\bJEL\b", text, re.I):
        out["jel_required"] = True
    if re.search(r"复现|replication|data availability|数据与代码", text, re.I):
        out["replication_policy"] = "需核验数据与代码公开/复现包政策"
    if re.search(r"\bIRB\b|伦理审查|伦理审批|ethics approval", text, re.I):
        out["irb_policy"] = "涉及人类受试者/实验/调查需伦理审批声明"
    if re.search(r"\bAI\b|生成式人工智能|大语言模型|generative AI", text, re.I):
        out["ai_policy"] = "需核验 AI 使用披露政策"
    m_dl = re.search(r"(?:截止|deadline)[^0-9]{0,12}(\d{4}[-/年]\d{1,2}[-/月]\d{1,2})", text, re.I)
    if m_dl:
        out["deadline"] = m_dl.group(1).replace("年", "-").replace("月", "-").replace("/", "-")
    return out


def cmd_venue_init(a):
    vault = vault_of(a)
    disc = DISCIPLINE_DEFAULTS[a.discipline]
    raw = ""
    if a.cfp:
        raw = read_text(a.cfp) if os.path.isfile(a.cfp) else a.cfp
    parsed = parse_venue_guidelines(raw) if raw else {}
    slug = re.sub(r"[^a-z0-9-]+", "-", a.slug.lower()).strip("-") or "custom-venue"
    out_path = os.path.abspath(a.out) if a.out else os.path.join(vault, "Templates", "venues", "venue-%s.md" % slug)
    verified = "true" if (a.source_url and raw) else "false"
    vdate = datetime.date.today().isoformat() if verified == "true" else ""
    lines = [
        "---",
        "type: venue-template",
        "venue: %s" % a.name,
        "discipline: %s" % a.discipline,
        "verified_against_official: %s" % verified,
        'source_url: "%s"' % (a.source_url or ""),
        'verified_at: "%s"' % vdate,
        "max_age_days: 180",
        "---",
        "",
        "# %s 投稿档案（%s）" % (a.name, disc["label"]),
        "",
        "> 规则以官网最新投稿须知/征文启事为准；未解析项标注“待人工核验”，不得凭记忆补全。",
        "",
        "## 体例与学科规范",
        "- 学科口径：%s；默认引文体例：%s" % (disc["label"], disc["cite"]),
        "- 学科专项核对：%s" % "、".join(disc["extras"]),
        "",
        "## 解析到的投稿要素",
        "- 篇幅上限：%s" % (
            ", ".join(x for x in (
                ("%d 中文字" % parsed["max_chars"]) if "max_chars" in parsed else "",
                ("%d 英文词" % parsed["max_words"]) if "max_words" in parsed else "",
                ("%d 页" % parsed["max_pages"]) if "max_pages" in parsed else "",
            ) if x) or "待人工核验"
        ),
        "- 匿名评审：%s" % parsed.get("blind", "待人工核验"),
        "- 截止日期：%s" % parsed.get("deadline", "常年征稿或待人工核验"),
        "- JEL 分类号：%s" % ("要求提供" if parsed.get("jel_required") else ("经济学建议核验" if a.discipline == "econ" else "视期刊要求")),
        "- 复现与数据政策：%s" % parsed.get("replication_policy", "待人工核验"),
        "- 伦理审批（IRB）：%s" % parsed.get("irb_policy", "待人工核验"),
        "- AI 使用披露：%s" % parsed.get("ai_policy", "待人工核验"),
    ]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    if a.json:
        print(json.dumps({"file": relpath(out_path, vault), "discipline": a.discipline,
                          "verified": verified == "true", "parsed": parsed}, ensure_ascii=False, indent=2))
    else:
        print("已生成期刊/年会档案：%s（%s，解析出 %d 项规则）。" % (relpath(out_path, vault), disc["label"], len(parsed)))
    sys.exit(0)


# ------------------------------------------------------------------ length budget (social-science char/word budget)
def cmd_length_budget(a):
    """Section-level Chinese char / English word budget diagnostics tailored for econ/mgmt/soc journals."""
    if not os.path.isfile(a.draft):
        sys.exit("找不到稿件 %s" % a.draft)
    txt = strip_code(read_text(a.draft))
    sections = []
    cur_title, cur_buf = "前言/摘要", []
    for ln in txt.splitlines():
        hm = re.match(r"^(#{1,2})\s+(.+)$", ln.strip())
        if hm:
            sections.append((cur_title, "\n".join(cur_buf)))
            cur_title, cur_buf = hm.group(2).strip(), []
        else:
            cur_buf.append(ln)
    sections.append((cur_title, "\n".join(cur_buf)))
    sec_stats = []
    tot_cjk, tot_en = 0, 0
    for title, body in sections:
        cjk = len(re.findall(r"[\u4e00-\u9fff]", body))
        en = len(re.findall(r"[A-Za-z0-9]+", body))
        if cjk == 0 and en == 0:
            continue
        tot_cjk += cjk
        tot_en += en
        sec_stats.append({"section": title, "cjk_chars": cjk, "en_words": en})
    metric_key = "cjk_chars" if (a.max_chars or (not a.max_words and tot_cjk >= tot_en)) else "en_words"
    total = tot_cjk if metric_key == "cjk_chars" else tot_en
    limit = a.max_chars if metric_key == "cjk_chars" else a.max_words
    for s in sec_stats:
        s["share_pct"] = round(100.0 * s[metric_key] / max(total, 1), 1)
    over = (total - limit) if (limit and total > limit) else 0
    advice = []
    if over > 0:
        advice.append("总篇幅超出上限 %d（当前 %d / 上限 %d）；优先将稳健性副表、逐步求导证明与扩展异质性移入在线附录（Online Appendix），并精简文献综述中的逐篇罗列，核心识别检验、样本瀑布与关键引文宜保留。" % (
            over, total, limit))
        for s in sorted(sec_stats, key=lambda x: -x["share_pct"])[:3]:
            if s["share_pct"] >= 35.0:
                advice.append("章节“%s”占比达 %.1f%%，建议优先评估结构精简或拆分附录。" % (s["section"], s["share_pct"]))
    if a.json:
        print(json.dumps({"metric": metric_key, "total": total, "limit": limit, "over": over,
                          "cjk_chars": tot_cjk, "en_words": tot_en, "sections": sec_stats, "advice": advice},
                         ensure_ascii=False, indent=2))
    else:
        print("篇幅预算诊断（%s）：中文 %d 字 / 英文 %d 词%s" % (
            a.discipline, tot_cjk, tot_en, ("（上限 %d，超出 %d）" % (limit, over)) if limit else ""))
        for s in sec_stats:
            print("  %-24s  中文 %5d  英文 %5d  占比 %5.1f%%" % (s["section"][:24], s["cjk_chars"], s["en_words"], s["share_pct"]))
        for adv in advice:
            print("建议  " + adv)
    sys.exit(1 if (over > 0 and a.strict) else 0)


# ------------------------------------------------------------------ camera-ready check (social-science final manuscript rails)
def cmd_camera_ready_check(a):
    """Post-acceptance final manuscript checklist for econ/mgmt/soc/interdisciplinary journals."""
    vault = vault_of(a)
    errors, warns = [], []
    combined = []
    for f in a.files:
        if not os.path.isfile(f):
            errors.append("找不到终稿文件 %s" % relpath(f, vault))
            continue
        txt = _docx_accepted_text(f) if f.lower().endswith(".docx") else read_text(f)
        combined.append(txt)
        for i, line in enumerate(txt.splitlines(), 1):
            m = ANON_PLACEHOLDER_RE.search(line)
            if m:
                errors.append("%s:%d 终稿仍残留匿名占位符 %r" % (relpath(f, vault), i, m.group(0)))
    full = "\n".join(combined)
    if a.manifest:
        if not os.path.isfile(a.manifest):
            errors.append("找不到匿名还原清单 %s" % relpath(a.manifest, vault))
        else:
            pending = sum(1 for ln in read_text(a.manifest).splitlines() if ln.startswith("| pending |"))
            if pending:
                warns.append("还原清单 %s 仍有 %d 项状态为 pending，请确认已逐一还原" % (relpath(a.manifest, vault), pending))
    if not re.search(r"(?:摘要|Abstract)", full, re.I):
        warns.append("未检测到摘要（Abstract / 摘要）段落")
    if not re.search(r"(?:关键词|Keywords?)", full, re.I):
        warns.append("未检测到关键词（Keywords / 关键词）")
    if not re.search(r"(?:致谢|基金|Acknowledgments?|Acknowledgements?|Funding)", full, re.I):
        warns.append("未检测到作者致谢或基金资助声明（录用终稿通常需恢复）")
    if not re.search(r"(?:数据.*可得|复现|replication|data availability|AI\s*披露|人工智能|generative AI)", full, re.I):
        warns.append("未检测到数据可得性/复现说明或 AI 使用披露声明")
    if a.discipline == "econ" and not re.search(r"\bJEL\b", full, re.I):
        warns.append("经济学终稿建议核对是否遗漏 JEL 分类号")
    if a.discipline in ("mgmt", "soc", "interdisciplinary") and not re.search(r"(\bIRB\b|伦理|ethics|利益冲突|conflict of interest)", full, re.I):
        warns.append("%s终稿建议核对是否需补充伦理审批（IRB）或利益冲突声明" % DISCIPLINE_DEFAULTS[a.discipline]["label"])
    if a.json:
        print(json.dumps({"ok": not errors, "discipline": a.discipline, "errors": errors, "warnings": warns},
                         ensure_ascii=False, indent=2))
    else:
        print_findings(errors, warns)
        print("录用终稿核查（%s）：错误 %d，警告 %d。" % (DISCIPLINE_DEFAULTS[a.discipline]["label"], len(errors), len(warns)))
    sys.exit(1 if errors else 0)


# ------------------------------------------------------------------ Overleaf / LaTeX + Word dual-ecosystem status check
TEX_INPUT_RE = re.compile(r"\\(?:input|include)\{([^}]+)\}")
TEX_FIG_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
CONFLICT_RE = re.compile(r"^(?:<{7}|={7}|>{7})", re.M)


def cmd_overleaf_status(a):
    """Inspect a LaTeX/Overleaf project directory (and flag dual Word/LaTeX drift if .docx coexists)."""
    root = os.path.abspath(a.dir)
    if not os.path.isdir(root):
        sys.exit("找不到目录 %s" % a.dir)
    tex_files, bib_files, docx_files = [], [], []
    for dp, dirs, fs in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "_erc-tmp", "node_modules")]
        for fn in fs:
            p = os.path.join(dp, fn)
            low = fn.lower()
            if low.endswith(".tex"):
                tex_files.append(p)
            elif low.endswith(".bib"):
                bib_files.append(p)
            elif low.endswith(".docx") and not fn.startswith("~$"):
                docx_files.append(p)
    main_tex = [p for p in tex_files if "\\documentclass" in read_text(p)]
    errors, warns = [], []
    if not main_tex:
        errors.append("未找到含 \\documentclass 的主 .tex 文件")
    for tf in tex_files:
        txt = read_text(tf)
        rel = os.path.relpath(tf, root).replace("\\", "/")
        if CONFLICT_RE.search(txt):
            errors.append("%s 存在未解决的 Git/Overleaf 合并冲突标记" % rel)
        for inc in TEX_INPUT_RE.findall(txt):
            cand = inc if inc.endswith(".tex") else inc + ".tex"
            if not os.path.isfile(os.path.join(root, cand)) and not os.path.isfile(os.path.join(os.path.dirname(tf), cand)):
                errors.append("%s 引用了不存在的子文件 %s" % (rel, inc))
        for fig in TEX_FIG_RE.findall(txt):
            base = os.path.join(root, fig)
            found = os.path.isfile(base) or any(os.path.isfile(base + ext) for ext in (".pdf", ".png", ".jpg", ".jpeg", ".eps", ".svg"))
            if not found:
                errors.append("%s 引用了缺失图件 %s" % (rel, fig))
    if docx_files and tex_files:
        warns.append("目录同时存在 %d 个 .tex 与 %d 个 .docx（双轨协作风险），请明确单一正本并用 paper_tools.py sync 保持同步" % (
            len(tex_files), len(docx_files)))
    overleaf_remote = False
    git_cfg = os.path.join(root, ".git", "config")
    if os.path.isfile(git_cfg) and "git.overleaf.com" in read_text(git_cfg):
        overleaf_remote = True
    if a.json:
        print(json.dumps({"ok": not errors, "main_tex": [os.path.relpath(p, root).replace("\\", "/") for p in main_tex],
                          "bib_count": len(bib_files), "docx_count": len(docx_files),
                          "overleaf_remote": overleaf_remote, "errors": errors, "warnings": warns},
                         ensure_ascii=False, indent=2))
    else:
        print_findings(errors, warns)
        print("Overleaf/LaTeX 状态：主文件 %d，.bib %d，.docx %d，Overleaf 远端 %s；错误 %d，警告 %d。" % (
            len(main_tex), len(bib_files), len(docx_files), "是" if overleaf_remote else "否", len(errors), len(warns)))
    sys.exit(1 if errors else 0)


# ------------------------------------------------------------------ conference poster / 1-page research brief check
POSTER_PILLARS = [
    ("研究问题", r"(研究问题|核心问题|背景与问题|\bquestion\b|\bmotivation\b)"),
    ("识别与数据/方法", r"(识别策略|研究设计|数据与方法|实证方法|\bidentification\b|\bmethod|\bdata\b)"),
    ("核心发现", r"(核心发现|主要结论|基准结果|估计结果|\bfindings?\b|\bresults?\b)"),
    ("政策或管理启示", r"(政策启示|政策含义|管理启示|实践意义|\bimplications?\b|\bpolicy\b|\btakeaway\b)"),
]


def cmd_poster_check(a):
    """Check density, 4 social-science pillars, figure presence, and 30s pitch timing for a poster or 1-page brief."""
    if not os.path.isfile(a.file):
        sys.exit("找不到海报/简报文件 %s" % a.file)
    txt = strip_code(read_text(a.file))
    cjk = len(re.findall(r"[\u4e00-\u9fff]", txt))
    en = len(re.findall(r"[A-Za-z0-9]+", txt))
    errors, warns = [], []
    if cjk > a.max_chars:
        errors.append("中文总字数 %d 超过海报/简报上限 %d（信息过密，建议精简为要点与图表）" % (cjk, a.max_chars))
    if en > a.max_words:
        errors.append("英文总词数 %d 超过海报/简报上限 %d（信息过密，建议精简为要点与图表）" % (en, a.max_words))
    missing = [name for name, pat in POSTER_PILLARS if not re.search(pat, txt, re.I)]
    for name in missing:
        warns.append("缺少社科海报/简报必备要素：%s" % name)
    has_fig = bool(re.search(r"(!\[.*?\]\(.*?\)|图\s*\d|表\s*\d|Figure\s+\d|Table\s+\d|\\includegraphics)", txt, re.I))
    if not has_fig:
        warns.append("未检测到图表引用（学术海报/一页纸简报建议至少包含 1 张核心图或关键结果表）")
    pitch_sec = None
    pm = re.search(r"(?:^|\n)##?\s*(?:30\s*秒|电梯陈述|Elevator\s+Pitch|Pitch)[^\n]*\n(.*?)(?=\n##?\s|\Z)", txt, re.I | re.S)
    if pm:
        pb = pm.group(1)
        pitch_sec = round(len(re.findall(r"[\u4e00-\u9fff]", pb)) / 3.8 + len(re.findall(r"[A-Za-z0-9]+", pb)) / 2.4, 1)
        if pitch_sec > 40:
            warns.append("电梯陈述预估 %.1f 秒（超过 40 秒上限），建议压缩至 30 秒内" % pitch_sec)
    if a.json:
        print(json.dumps({"ok": not errors, "cjk_chars": cjk, "en_words": en, "missing_pillars": missing,
                          "has_figure": has_fig, "pitch_sec": pitch_sec, "errors": errors, "warnings": warns},
                         ensure_ascii=False, indent=2))
    else:
        print_findings(errors, warns)
        print("海报/一页纸简报核查：中文 %d 字 / 英文 %d 词，缺失要素 %d 项；错误 %d，警告 %d。" % (
            cjk, en, len(missing), len(errors), len(warns)))
    sys.exit(1 if errors else 0)


# ------------------------------------------------------------------ Q&A rehearsal deterministic transcript grader
HEDGE_OPENER_RE = re.compile(
    r"^(?:嗯+|呃+|那个|其实呢|这个怎么说|好问题[，,、。!]?\s*(?:我觉得|可能|大概)|"
    r"well[,\s]+|um+[,\s]+|uh+[,\s]+|that'?s a great question[.,!\s]+(?:i think|maybe|perhaps|sort of))",
    re.I,
)
FILLER_RE = re.compile(r"(?:那个|就是说|然后呢|其实吧|\bum+\b|\buh+\b|\blike\b|\bkind of\b|\bsort of\b)", re.I)
YESNO_Q_RE = re.compile(r"(?:吗[？?]?$|是不是|能否|是否|\b(?:is|are|do|does|did|can|could|would|will)\b)", re.I)
DIRECT_YESNO_RE = re.compile(r"^(?:是|不是|对|不对|能|不能|会|不会|可以|不可以|不会的|是的|没有|有|\byes\b|\bno\b|\bpartially\b)", re.I)


def cmd_qa_grade(a):
    """Deterministically grade a Q&A drill transcript (Q:/A: blocks) for duration, hedge openers, fillers, and buried answers."""
    if not os.path.isfile(a.transcript):
        sys.exit("找不到演练记录 %s" % a.transcript)
    txt = read_text(a.transcript)
    blocks = re.split(r"(?m)^(?=(?:Q\d*|问\d*)[:：])", txt)
    items, issues_total = [], 0
    for blk in blocks:
        qm = re.search(r"^(?:Q\d*|问\d*)[:：]\s*(.+)", blk.strip(), re.M)
        am = re.search(r"^(?:A\d*|答\d*)[:：]\s*(.+)", blk.strip(), re.M | re.S)
        if not qm:
            continue
        q = qm.group(1).strip()
        ans = am.group(1).strip() if am else ""
        cjk_n = len(re.findall(r"[\u4e00-\u9fff]", ans))
        en_n = len(re.findall(r"[A-Za-z0-9]+", ans))
        est_sec = round(cjk_n / 3.8 + en_n / 2.4, 1)  # ~228 zh chars/min or ~144 en words/min
        flags = []
        if not ans:
            flags.append("unanswered")
        else:
            if est_sec > a.max_sec:
                flags.append("over_max_time(%.1fs>%ds)" % (est_sec, a.max_sec))
            elif est_sec > a.target_sec:
                flags.append("over_target_time(%.1fs>%ds)" % (est_sec, a.target_sec))
            if HEDGE_OPENER_RE.search(ans):
                flags.append("hedge_opener")
            if len(FILLER_RE.findall(ans)) >= 3:
                flags.append("high_filler")
            if YESNO_Q_RE.search(q) and not DIRECT_YESNO_RE.search(ans[:30]):
                flags.append("buried_yesno_answer")
        issues_total += len(flags)
        items.append({"question": q[:80], "est_sec": est_sec, "flags": flags})
    ready = bool(items) and all(not it["flags"] for it in items)
    if a.json:
        print(json.dumps({"ready": ready, "questions": len(items), "issues": issues_total, "items": items},
                         ensure_ascii=False, indent=2))
    else:
        for idx, it in enumerate(items, 1):
            st = "PASS" if not it["flags"] else ("RE-DRILL: " + ", ".join(it["flags"]))
            print("  Q%d (%.1fs) [%s] %s" % (idx, it["est_sec"], st, it["question"]))
        print("Q&A 演练评分：%d 题，待复练项 %d 处（目标 %ds / 上限 %ds）。" % (
            len(items), issues_total, a.target_sec, a.max_sec))
    sys.exit(0 if ready else 1)


# ------------------------------------------------------------------ translation check and citation evidence (advisory)
MONTHS = {m: i for i, m in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September",
                                      "October", "November", "December"), 1)}
SCALES = {"万亿": 10 ** 12, "亿": 10 ** 8, "万": 10 ** 4, "trillion": 10 ** 12, "billion": 10 ** 9, "million": 10 ** 6, "thousand": 10 ** 3}
UNIT_RE = re.compile(r"\s*(%|percent(?!age)|per cent|万亿|亿|万|trillion\b|billion\b|million\b|thousand\b)", re.I)
SMALL_WORDS = {"1": "one|一", "2": "two|二|两", "3": "three|三", "4": "four|四", "5": "five|五", "6": "six|六", "7": "seven|七",
               "8": "eight|八", "9": "nine|九", "10": "ten|十", "11": "eleven|十一", "12": "twelve|十二"}
REF_KINDS = (("表", r"(?<!代)表|\bTables?"), ("图", r"图|\bFigures?|\bFigs?\."), ("式", r"公式|式(?=\s*\()|\bEquations?|\bEqs?\."),
             ("命题", r"命题|\bPropositions?"), ("假说", r"假说|\bHypothes[ie]s"))
REF_RE = re.compile("(?:" + "|".join("(?P<k%d>%s)" % (i, p) for i, (_, p) in enumerate(REF_KINDS)) + r")\s*\(?\s*(?P<no>[A-Z]?\d+)\)?")
MATH_RE = re.compile(r"\$\$.+?\$\$|(?<![\\$])\$[^$\n]+\$", re.S)
XNEG_RE = re.compile(NEG_RE.pattern + r"|\b(?:insignificant(?:ly)?|fail(?:s|ed)? to|unable|lacks?)\b", re.I)
CLAIMY_RE = re.compile(r"高于|低于|大于|小于|超过|多于|少于|首次|最早|导致|使得|提高|提升|降低|增加|减少|促进|抑制|引起|"
                       r"\b(?:more|less|fewer|higher|lower|larger|smaller|first|caus(?:e[sd]?|ing)|le(?:ads?|d) to|increas(?:e[sd]?|ing)|"
                       r"reduc(?:e[sd]?|ing)|rais(?:e[sd]?|ing)|lower(?:s|ed)|improv(?:e[sd]?|ing))\b", re.I)
SENT_RE = re.compile(r"(?<=[。！？!?；])\s*|(?<=[A-Za-z0-9)\]%]\.)(?<!al\.)(?<!e\.g\.)(?<!i\.e\.)\s+(?=[A-Z])")


def canon_numbers(text):
    """Multiset of numbers with scale words applied, so 3.2万, 32,000 and 32 thousand compare equal."""
    t = unicodedata.normalize("NFKC", text).replace("−", "-")
    for name, i in MONTHS.items():
        t = re.sub(r"\b%s\b%s" % (name, r"(?=\s+\d)" if name == "May" else ""), " %d " % i, t)
    got = []
    for m in NUM_RE.finditer(t):
        raw = m.group(0)
        num, unit = raw.rstrip("%").replace(",", ""), "%" if raw.endswith("%") else ""
        u = None if unit else UNIT_RE.match(t, m.end())
        try:
            val = decimal.Decimal(num)
        except decimal.InvalidOperation:  # 1.2.3 and the like: compare as written
            got.append(raw)
            continue
        if u:
            w = u.group(1).lower()
            if w in SCALES:
                val *= SCALES[w]
            else:
                unit = "%"
        got.append(format(val.normalize(), "f") + unit)
    return Counter(got)


def _translation_parts(text):
    body = HTML_COMMENT.sub(" ", _strip_frontmatter(strip_code(text)))
    refs = {(REF_KINDS[next(i for i in range(len(REF_KINDS)) if m.group("k%d" % i))][0], m.group("no"))
            for m in REF_RE.finditer(unicodedata.normalize("NFKC", body))}
    prose = MATH_RE.sub(" ", re.sub(r"https?://\S+", " ", CITE_GROUP.sub(" ", PLACEHOLDER.sub(" ", body))))
    prose = re.sub(r"(?m)^\s*(?:#+\s*)?(?:\d+[.、)]\s*)+(?=\D)", "", prose)
    return {"refs": refs, "prose": prose, "nums": canon_numbers(REF_RE.sub(" ", unicodedata.normalize("NFKC", prose))),
            "exact": {"引文键": CITE_KEY.findall(" ".join(CITE_GROUP.findall(body))),
                      "结果占位符": [m.group(0) for m in PLACEHOLDER.finditer(body)], "主张标注": CLAIM_TAG_RE.findall(text),
                      "公式": [re.sub(r"\s+", "", x) for x in MATH_RE.findall(body)],
                      "网址": [u.rstrip(".,;，。；)）") for u in re.findall(r"https?://[^\s<>\]）]+", body)]}}


def translation_findings(src, dst, terms=()):
    """Differences between a manuscript and its Chinese-English translation that a reader should look at; never a verdict."""
    a, b, out = _translation_parts(src), _translation_parts(dst), []
    for k in a["exact"]:
        gone, new = multiset_diff(a["exact"][k], b["exact"][k])
        if gone or new:
            out.append("%s不一致：译文缺 %s；译文多 %s" % (k, gone[:8] or "无", new[:8] or "无"))

    def spelled(n, text):
        return n in SMALL_WORDS and re.search(r"\b(?:%s)\b|%s" % tuple(SMALL_WORDS[n].split("|", 1)), text, re.I)
    gone = [n for n in (a["nums"] - b["nums"]).elements() if not spelled(n, b["prose"])]
    new = [n for n in (b["nums"] - a["nums"]).elements() if not spelled(n, a["prose"])]
    if gone or new:
        out.append("数字不一致（已换算万、亿与 million 等）：译文缺 %s；译文多 %s" % (gone[:10] or "无", new[:10] or "无"))
    if a["refs"] != b["refs"]:
        gone, new = ("、".join("%s%s" % x for x in sorted(s)[:8]) or "无" for s in (a["refs"] - b["refs"], b["refs"] - a["refs"]))
        out.append("表、图、公式编号不一致：译文缺 %s；译文多 %s" % (gone, new))
    pa, pb = list(prose_paragraphs(src)), list(prose_paragraphs(dst))
    if len(pa) != len(pb):
        out.append("段落数不同（原文 %d，译文 %d）：否定与语气没有逐段核对，请人工对照" % (len(pa), len(pb)))
    else:
        for (_, x), (no, y) in zip(pa, pb):
            if bool(XNEG_RE.search(x)) != bool(XNEG_RE.search(y)):
                out.append("译文第 %d 行这一段：一边有否定、一边没有，核对意思有没有反" % no)
            if HEDGE_RE.search(x) and not HEDGE_RE.search(y):
                out.append("译文第 %d 行这一段：原文的“可能、表明”等限定语没有对应，语气可能变强" % no)
    left = re.findall(r"[一-鿿]{2,}", b["prose"])
    if left and len(re.findall(r"[A-Za-z]{2,}", b["prose"])) > sum(map(len, left)):
        out.append("译文里还有没译的中文：%s" % "、".join(left[:8]))
    low_a, low_b = src.lower(), dst.lower()
    for x, y in terms:
        for s, t in ((x, y), (y, x)):
            if s.lower() in low_a and t.lower() not in low_b:
                out.append("术语“%s”在译文里没有用约定译法“%s”" % (s, t))
                break
    return out


def cmd_translate_check(a):
    terms = []
    if a.terms:
        for line in read_text(a.terms).splitlines():
            p = [x.strip() for x in line.split("\t")]
            if len(p) >= 2 and p[0] and p[1] and not line.startswith("#"):
                terms.append((p[0], p[1]))
    found = translation_findings(read_text(a.source), read_text(a.target), terms)
    print_findings([], found)
    print("翻译核对：%d 处需要看一眼。只比对数字、引文、公式、编号、否定与术语，不判断译得好不好。" % len(found))
    sys.exit(1 if found and a.strict else 0)


def _norm_quote(s):
    """Fold line breaks, spacing, quote marks and end-of-line hyphens of extracted PDF text; minus signs are kept."""
    s = unicodedata.normalize("NFKC", s or "").replace("\u00ad", "").lower()
    s = re.sub(r"[‐‑‒–—−]", "-", re.sub(r"[“”„\"'‘’]", "", s))
    return re.sub(r"\s+", "", re.sub(r"(?<=[a-z])-\s*(?=[a-z])", "", s))


def _claim_numbers(s):
    s = CITE_GROUP.sub(" ", PLACEHOLDER.sub(" ", s))
    return canon_numbers(s) - Counter(y[:4] for _, y, _ in author_year_cites(s))


def evidence_findings(vault, draft, ledger):
    """(sentences that need evidence, records, findings). A record: {"claim","key","quote","source","locator","verdict"}."""
    text, out, need = read_text(draft), [], []
    for no, para in prose_paragraphs(text):
        for s in SENT_RE.split(para):
            if s and (CITE_GROUP.search(s) or author_year_cites(s)) and (_claim_numbers(s) or CLAIMY_RE.search(s)):
                need.append((no, s.strip()))
    try:
        recs = load(ledger, [])
    except ValueError as ex:
        sys.exit("引文依据表不是合法 JSON：%s（%s）" % (ledger, ex))
    if not isinstance(recs, list) or not all(isinstance(r, dict) for r in recs):
        sys.exit("引文依据表应是一个 JSON 列表，每条含 claim、key、quote、source、locator：%s" % ledger)
    body, cache = _norm_quote(text), {}
    claims = [c for c in (_norm_quote(str(r.get("claim") or "")) for r in recs) if len(c) >= 6]
    for no, s in need:
        n = _norm_quote(s)
        if not any(c in n or n in c for c in claims):
            out.append("第 %d 行：没有原文依据：%s" % (no, s[:60]))
    for i, r in enumerate(recs, 1):
        tag = "依据 %d（%s）" % (i, r.get("key") or "无 key")
        claim, quote, src = (str(r.get(k) or "") for k in ("claim", "quote", "source"))
        if not claim or _norm_quote(claim) not in body:
            out.append(tag + "：稿件里找不到这句话，可能已改写，请重新核对")
        if not r.get("locator"):
            out.append(tag + "：缺页码、表号或段落位置")
        if r.get("verdict") in ("partial", "contradicts"):
            out.append(tag + "：%s，不能照原句引用" % ("原文只支持一部分" if r["verdict"] == "partial" else "原文结论相反"))
        if r.get("verdict") == "no_fulltext":
            out.append(tag + "：没拿到全文，这句还没核对；补到全文后再核，或改写成不依赖该文的说法")
            continue
        q = _norm_quote(quote)
        if len(q) < 10:
            out.append(tag + "：摘录太短，无法核对")
            continue
        cand = [p for p in (in_vault(vault, src), os.path.join(os.path.dirname(os.path.abspath(draft)), src)) if src and os.path.isfile(p)]
        if not cand:
            out.append(tag + "：找不到来源文件 %s" % (src or "（未填）"))
            continue
        if os.path.splitext(cand[0])[1].lower() not in (".md", ".txt", ".tex", ".html", ".htm"):
            out.append(tag + "：来源不是文本，先运行 wiki_lint.py inspect <文件> --extract --out _erc-tmp/<名>.md，再把 source 指向提取的文本")
            continue
        if cand[0] not in cache:
            cache[cand[0]] = _norm_quote(read_text(cand[0]))
        if q not in cache[cand[0]]:
            out.append(tag + "：来源里没有找到这段摘录：%s" % quote[:50])
            continue
        have = canon_numbers(quote)
        pct = {format((decimal.Decimal(n) * 100).normalize(), "f") + "%" for n in have if re.fullmatch(r"-?\d+(?:\.\d+)?", n)}
        miss = [n for n in _claim_numbers(claim) if n not in have and n not in pct]
        if miss:
            out.append(tag + "：稿件里的数字 %s 不在摘录中" % "、".join(miss[:5]))
    return need, recs, out


def _evidence_file(draft):
    return os.path.join(os.path.dirname(os.path.abspath(draft)), "citation-evidence.json")


def cmd_cite_evidence(a):
    need, recs, out = evidence_findings(vault_of(a), a.draft, a.file or _evidence_file(a.draft))
    print_findings([], out)
    print("引文依据：带数字、比较或因果的引文句 %d 句，依据 %d 条，%d 处需要看。只核对摘录是否真在原文里，是否支持论断仍要读原文判断。" % (
        len(need), len(recs), len(out)))
    sys.exit(1 if out and a.strict else 0)


def doctor_advice(a):
    """Checks that run by themselves in doctor and never change its verdict."""
    tips = []
    for f in a.files:
        m = re.fullmatch(r"(.+?)[._-](?:en|english|英文|zh|中文)(\.\w+)", f, re.I)
        if m and os.path.isfile(m.group(1) + m.group(2)):
            n = len(translation_findings(read_text(m.group(1) + m.group(2)), read_text(f)))
            if n:
                tips.append("%s：与原文对照有 %d 处不一致，运行 translate check --source %s --target %s" % (f, n, m.group(1) + m.group(2), f))
        need, _, out = evidence_findings(vault_of(a), f, _evidence_file(f))
        if out:
            tips.append("%s：%d 句带数字、比较或因果的引文，%d 处缺少或对不上原文依据，运行 cite evidence %s" % (f, len(need), len(out), f))
    return tips


def cmd_doctor(a):
    """Unified one-command manuscript doctor: aggregates cite, results, claim, format, lint and questions checks."""
    import io
    import contextlib
    checks = [
        ("cite_check", cmd_cite_check, argparse.Namespace(vault=a.vault, project=a.project, files=a.files, strict=a.strict)),
        ("results_check", cmd_results_check, argparse.Namespace(vault=a.vault, project=a.project, files=a.files)),
        ("claim_check", cmd_claim_check, argparse.Namespace(vault=a.vault, project=a.project, files=a.files, strict=a.strict)),
        ("format_check", cmd_format_check, argparse.Namespace(vault=a.vault, project=a.project, files=a.files)),
        ("lint", cmd_lint, argparse.Namespace(vault=a.vault, project=a.project, files=a.files)),
        ("questions", cmd_questions, argparse.Namespace(vault=a.vault, project=a.project, files=a.files)),
    ]
    report = []
    any_fail = False
    for name, fn, ns in checks:
        buf = io.StringIO()
        rc = 0
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                fn(ns)
        except SystemExit as ex:
            rc = ex.code if isinstance(ex.code, int) else (1 if ex.code else 0)
            if isinstance(ex.code, str) and ex.code:
                buf.write(ex.code + "\n")
        ok = (rc == 0)
        any_fail = any_fail or (not ok)
        lines = [ln.strip() for ln in buf.getvalue().splitlines() if ln.strip()]
        report.append({"check": name, "ok": ok, "summary": lines[:5]})
    try:
        advice = doctor_advice(a)
    except (OSError, SystemExit) as ex:  # advisory: a broken evidence file must not hide the checks above
        advice = ["引文依据或翻译核对没有跑成：%s" % ex]
    if a.json:
        print(json.dumps({"ok": not any_fail, "files": a.files, "checks": report, "advice": advice}, ensure_ascii=False, indent=2))
    else:
        print("Paper Doctor — %s（%s）" % ("、".join(a.files), "全部通过" if not any_fail else "发现问题"))
        for r in report:
            print("  [%s] %s%s" % ("PASS" if r["ok"] else "FAIL", r["check"],
                                   (" — " + r["summary"][0][:90]) if r["summary"] else ""))
        for t in advice:
            print("  [提示] " + t)
    sys.exit(1 if any_fail else 0)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vault")
    ap.add_argument("--project")
    top = ap.add_subparsers(dest="group", required=True)

    c = top.add_parser("cite").add_subparsers(dest="cmd", required=True)
    p = c.add_parser("add")
    p.add_argument("--key", required=True); p.add_argument("--title", required=True); p.add_argument("--authors")
    p.add_argument("--year"); p.add_argument("--doi"); p.add_argument("--venue", default="")
    p.add_argument("--type", default="article", choices=["article", "book", "chinese", "legal"])
    p.add_argument("--doc-no"); p.add_argument("--effective"); p.add_argument("--locator")
    p.add_argument("--claim-scope"); p.add_argument("--replace", action="store_true")
    p.add_argument("--offline", action="store_true"); p.set_defaults(f=cmd_cite_add)
    p = c.add_parser("verify"); p.add_argument("--key"); p.add_argument("--all", action="store_true")
    p.add_argument("--offline", action="store_true"); p.set_defaults(f=cmd_cite_verify)
    p = c.add_parser("retraction"); p.add_argument("--key"); p.add_argument("--offline", action="store_true")
    p.set_defaults(f=cmd_cite_retraction)
    p = c.add_parser("confirm"); p.add_argument("--key", required=True); p.add_argument("--note", default="")
    p.set_defaults(f=cmd_cite_confirm)
    p = c.add_parser("check"); p.add_argument("files", nargs="+"); p.add_argument("--strict", action="store_true")
    p.set_defaults(f=cmd_cite_check)
    p = c.add_parser("relevance"); p.add_argument("files", nargs="*"); p.add_argument("--thesis", required=True)
    p.add_argument("--core-key", action="append"); p.add_argument("--min-score", type=float, default=0.08)
    p.add_argument("--offline", action="store_true"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_cite_relevance)
    p = c.add_parser("stance"); p.add_argument("csv"); p.add_argument("-o", "--output"); p.set_defaults(f=cmd_cite_stance)
    p = c.add_parser("bib"); p.add_argument("-o", "--output"); p.set_defaults(f=cmd_cite_bib)
    p = c.add_parser("list"); p.set_defaults(f=cmd_cite_list)
    p = c.add_parser("evidence"); p.add_argument("draft"); p.add_argument("--file", help="默认：稿件同目录的 citation-evidence.json")
    p.add_argument("--strict", action="store_true"); p.set_defaults(f=cmd_cite_evidence)
    p = c.add_parser("sample"); p.add_argument("--n", type=int, default=3); p.add_argument("--seed", type=int)
    p.set_defaults(f=cmd_cite_sample)
    p = c.add_parser("from-note"); p.add_argument("files", nargs="+")
    p.add_argument("--replace", action="store_true"); p.add_argument("--offline", action="store_true")
    p.set_defaults(f=cmd_cite_from_note)
    p = c.add_parser("ris"); p.add_argument("-o", "--output"); p.set_defaults(f=cmd_cite_ris)
    p = c.add_parser("csl"); p.add_argument("-o", "--output"); p.set_defaults(f=cmd_cite_csl)

    def _imp(p):
        p.add_argument("--no-notes", action="store_true", help="do not create 02-Literature notes")
        p.add_argument("--verify", action="store_true", help="check each new entry against Crossref (network)")
        p.add_argument("--replace", action="store_true", help="overwrite duplicates (status resets to unverified)")
        p.add_argument("--dry-run", action="store_true"); p.add_argument("--offline", action="store_true")
    p = c.add_parser("import"); p.add_argument("files", nargs="+")
    p.add_argument("--format", default="auto", choices=["auto", "ris", "bibtex", "csl"])
    p.add_argument("--attach", action="store_true", help="copy referenced PDFs into 02-Literature/_sources")
    p.add_argument("--pdf-dir", help="folder to search PDFs by file name (EndNote .Data/PDF, Zotero storage)")
    _imp(p); p.set_defaults(f=cmd_cite_import)
    p = c.add_parser("zotero"); g = p.add_mutually_exclusive_group()
    g.add_argument("--user"); g.add_argument("--group"); g.add_argument("--base-url")
    p.add_argument("--collection"); p.add_argument("--limit", type=int)
    p.add_argument("--query", help="search the library (Zotero q=)"); p.add_argument("--list", action="store_true", help="with --query: only list matches")
    p.add_argument("--item", help="pull one item by Zotero item key"); p.add_argument("--notes", action="store_true", help="append Zotero child notes to literature notes")
    _imp(p); p.set_defaults(f=cmd_cite_zotero, attach=False, pdf_dir=None)
    p = c.add_parser("open"); p.add_argument("key"); p.add_argument("--print", action="store_true"); p.set_defaults(f=cmd_cite_open)
    p = c.add_parser("zotero-note"); p.add_argument("key"); p.add_argument("--zotero-key"); g = p.add_mutually_exclusive_group()
    g.add_argument("--user"); g.add_argument("--group"); g.add_argument("--base-url")
    p.add_argument("--yes", action="store_true", help="really write (default: preview only)"); p.add_argument("--offline", action="store_true")
    p.set_defaults(f=cmd_cite_zotero_note)

    r = top.add_parser("results").add_subparsers(dest="cmd", required=True)
    p = r.add_parser("register")
    p.add_argument("--id", required=True); p.add_argument("--value", required=True); p.add_argument("--label", default="")
    p.add_argument("--se"); p.add_argument("--n"); p.add_argument("--source"); p.add_argument("--script")
    p.add_argument("--no-source-reason"); p.add_argument("--note"); p.add_argument("--replace", action="store_true")
    p.add_argument("--spec"); p.add_argument("--output"); p.add_argument("--cell")
    p.add_argument("--data", action="append"); p.add_argument("--software"); p.add_argument("--seed")
    p.set_defaults(f=cmd_results_register)
    p = r.add_parser("import"); p.add_argument("csv"); p.add_argument("--prefix", required=True)
    p.add_argument("--stars", action="store_true", help="表中系数用星号标显著性（*** 1%%、** 5%%、* 10%%）：没有星号即不显著")
    p.add_argument("--source"); p.add_argument("--script"); p.add_argument("--spec")
    p.add_argument("--data", action="append"); p.add_argument("--software"); p.add_argument("--seed")
    p.set_defaults(f=cmd_results_import)
    p = r.add_parser("verify"); g = p.add_mutually_exclusive_group()
    g.add_argument("--id"); g.add_argument("--prefix"); g.add_argument("--all", action="store_true")
    p.add_argument("--rerun", action="store_true"); p.add_argument("--yes", action="store_true")
    p.add_argument("--rtol", type=float, default=1e-6); p.add_argument("--atol", type=float, default=0.0)
    p.add_argument("--timeout", type=int, default=3600); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_results_verify)
    p = r.add_parser("confirm"); p.add_argument("--id", required=True); p.add_argument("--note", required=True)
    p.set_defaults(f=cmd_results_confirm)
    p = r.add_parser("waive"); p.add_argument("--id", required=True); p.add_argument("--reason", required=True)
    p.set_defaults(f=cmd_results_waive)
    p = r.add_parser("render"); p.add_argument("draft"); p.add_argument("-o", "--output"); p.set_defaults(f=cmd_results_render)
    p = r.add_parser("check"); p.add_argument("files", nargs="+"); p.set_defaults(f=cmd_results_check)
    p = r.add_parser("link"); p.add_argument("draft"); p.add_argument("-o", "--output"); p.add_argument("--prefix", action="append")
    p.add_argument("--apply", metavar="MAP"); p.set_defaults(f=cmd_results_link)
    p = r.add_parser("refresh"); p.add_argument("--mark", action="store_true"); p.add_argument("--prefix")
    p.add_argument("--outputs", nargs="+", action="extend"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_results_refresh)
    p = r.add_parser("sample"); p.add_argument("--n", type=int, default=2); p.add_argument("--seed", type=int)
    p.set_defaults(f=cmd_results_sample)

    sp = top.add_parser("spec").add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("log"); p.add_argument("--id", required=True)
    p.add_argument("--purpose", required=True, choices=SPEC_PURPOSES); p.add_argument("--planned", action="store_true")
    for fld in SPEC_FIELDS:
        p.add_argument("--" + fld)
    p.add_argument("--script"); p.add_argument("--replace", action="store_true"); p.set_defaults(f=cmd_spec_log)
    p = sp.add_parser("summary"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_spec_summary)

    f = top.add_parser("refine").add_subparsers(dest="cmd", required=True)
    p = f.add_parser("start"); p.add_argument("draft"); p.set_defaults(f=cmd_refine_start)
    p = f.add_parser("record"); p.add_argument("--version", required=True)
    p.add_argument("--fatal", type=int); p.add_argument("--major", type=int)
    p.add_argument("--carried-fatal", type=int); p.add_argument("--carried-major", type=int)
    p.add_argument("--new-fatal", type=int); p.add_argument("--new-major", type=int)
    p.add_argument("--minor", type=int, default=0); p.add_argument("--scores", default="")
    p.add_argument("--metrics", default="", help="measurable guard metrics e.g. hedge=11,errors=0,clarity:max=4.2")
    p.add_argument("--note")
    p.set_defaults(f=cmd_refine_record)
    p = f.add_parser("status"); p.set_defaults(f=cmd_refine_status)

    cl = top.add_parser("claim").add_subparsers(dest="cmd", required=True)
    p = cl.add_parser("check"); p.add_argument("files", nargs="+"); p.add_argument("--strict", action="store_true")
    p.set_defaults(f=cmd_claim_check)

    po = top.add_parser("polish").add_subparsers(dest="cmd", required=True)
    p = po.add_parser("scan"); p.add_argument("files", nargs="+"); p.add_argument("--strict", action="store_true")
    p.set_defaults(f=cmd_polish_scan)
    p = po.add_parser("check"); p.add_argument("--before", required=True); p.add_argument("--after", required=True)
    p.add_argument("--citations-approved", action="store_true", help="研究者已批准引文改动：引文变化只提示，不报错")
    p.set_defaults(f=cmd_polish_check)
    p = po.add_parser("report", help="润色交付：生成修改对照表与事实一致性审计报告（.md 或 .docx）")
    p.add_argument("--before", required=True); p.add_argument("--after", required=True)
    p.add_argument("--terms", help="专业术语，每行一个"); p.add_argument("-o", "--output", help="输出目录，默认与润色稿同目录")
    p.set_defaults(f=cmd_polish_report)

    tl = top.add_parser("translate").add_subparsers(dest="cmd", required=True)
    p = tl.add_parser("check"); p.add_argument("--source", required=True); p.add_argument("--target", required=True)
    p.add_argument("--terms", help="术语表：每行“中文<Tab>英文”"); p.add_argument("--strict", action="store_true")
    p.set_defaults(f=cmd_translate_check)

    rv_sub = top.add_parser("review").add_subparsers(dest="cmd", required=True)
    p = rv_sub.add_parser("verify")
    p.add_argument("--review", required=True); p.add_argument("--manuscript", required=True)
    p.add_argument("--offline", action="store_true"); p.add_argument("--strict", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_review_verify)
    p = rv_sub.add_parser("triage")
    p.add_argument("review", nargs="?"); p.add_argument("--out"); p.add_argument("--validate")
    p.add_argument("--matrix"); p.add_argument("--budget", type=int)
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_review_triage)

    an = top.add_parser("anonymize").add_subparsers(dest="cmd", required=True)
    p = an.add_parser("scan"); p.add_argument("files", nargs="+"); p.add_argument("--names", default="")
    p.add_argument("--supp"); p.add_argument("--manifest"); p.add_argument("--strict", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_anonymize_scan)
    p = an.add_parser("restore-check"); p.add_argument("files", nargs="+"); p.add_argument("--manifest")
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_anonymize_restore_check)

    og = top.add_parser("originality").add_subparsers(dest="cmd", required=True)
    p = og.add_parser("check"); p.add_argument("draft"); p.add_argument("--against", nargs="*", default=[])
    p.add_argument("--k", type=int, default=5); p.add_argument("--threshold", type=float, default=0.05)
    p.add_argument("--distinctive", type=int, default=10); p.add_argument("--strict", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_originality_check)

    vn = top.add_parser("venue").add_subparsers(dest="cmd", required=True)
    p = vn.add_parser("check"); p.add_argument("file"); p.add_argument("--strict", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_venue_check)
    p = vn.add_parser("init"); p.add_argument("slug"); p.add_argument("--name", required=True)
    p.add_argument("--discipline", default="econ", choices=["econ", "mgmt", "soc", "interdisciplinary"])
    p.add_argument("--cfp", default=""); p.add_argument("--source-url", default="")
    p.add_argument("--out", default=""); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_venue_init)

    ln_sub = top.add_parser("length").add_subparsers(dest="cmd", required=True)
    p = ln_sub.add_parser("budget"); p.add_argument("draft")
    p.add_argument("--max-chars", type=int); p.add_argument("--max-words", type=int)
    p.add_argument("--discipline", default="econ", choices=["econ", "mgmt", "soc", "interdisciplinary"])
    p.add_argument("--strict", action="store_true"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_length_budget)

    cr = top.add_parser("camera-ready").add_subparsers(dest="cmd", required=True)
    p = cr.add_parser("check"); p.add_argument("files", nargs="+"); p.add_argument("--manifest")
    p.add_argument("--discipline", default="econ", choices=["econ", "mgmt", "soc", "interdisciplinary"])
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_camera_ready_check)

    ov = top.add_parser("overleaf").add_subparsers(dest="cmd", required=True)
    p = ov.add_parser("status"); p.add_argument("dir"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_overleaf_status)

    ps = top.add_parser("poster").add_subparsers(dest="cmd", required=True)
    p = ps.add_parser("check"); p.add_argument("file")
    p.add_argument("--max-chars", type=int, default=1200); p.add_argument("--max-words", type=int, default=800)
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_poster_check)

    qa = top.add_parser("qa").add_subparsers(dest="cmd", required=True)
    p = qa.add_parser("grade"); p.add_argument("transcript")
    p.add_argument("--target-sec", type=int, default=45); p.add_argument("--max-sec", type=int, default=75)
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_qa_grade)

    pk = top.add_parser("package").add_subparsers(dest="cmd", required=True)
    p = pk.add_parser("check"); p.add_argument("dir"); p.add_argument("--fix", action="store_true")
    p.set_defaults(f=cmd_package_check)

    ly = top.add_parser("layout").add_subparsers(dest="cmd", required=True)
    p = ly.add_parser("check"); p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_layout_check)
    da = top.add_parser("data").add_subparsers(dest="cmd", required=True)
    p = da.add_parser("status"); p.add_argument("files", nargs="*"); p.set_defaults(f=cmd_data_status)
    p = da.add_parser("record"); p.add_argument("files", nargs="+"); p.add_argument("--report", required=True)
    p.add_argument("--scope", required=True); p.set_defaults(f=cmd_data_record)
    fm = top.add_parser("format").add_subparsers(dest="cmd", required=True)
    p = fm.add_parser("check"); p.add_argument("files", nargs="+"); p.set_defaults(f=cmd_format_check)
    p = top.add_parser("build"); p.add_argument("draft"); p.add_argument("-o", "--output"); p.set_defaults(f=cmd_build)
    p = top.add_parser("lint"); p.add_argument("files", nargs="+"); p.set_defaults(f=cmd_lint)
    p = top.add_parser("diff"); p.add_argument("base"); p.add_argument("new"); p.set_defaults(f=cmd_diff)
    p = top.add_parser("sync"); p.add_argument("docx"); p.add_argument("md"); p.set_defaults(f=cmd_sync)
    p = top.add_parser("questions"); p.add_argument("files", nargs="+"); p.set_defaults(f=cmd_questions)
    p = top.add_parser("report"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_report)
    p = top.add_parser("envelope"); p.add_argument("file"); p.add_argument("--section"); p.add_argument("--max-chars", type=int, default=6000); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_envelope)
    p = top.add_parser("handoff"); p.add_argument("file"); p.add_argument("--section"); p.add_argument("--next"); p.add_argument("--write", action="store_true"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_handoff)
    tr = top.add_parser("triad").add_subparsers(dest="cmd", required=True)
    p = tr.add_parser("check"); p.add_argument("--clean", required=True); p.add_argument("--tracked", required=True); p.add_argument("--response", required=True); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_triad_check)
    p = top.add_parser("doctor"); p.add_argument("files", nargs="+"); p.add_argument("--strict", action="store_true"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_doctor)
    a = ap.parse_args(argv)
    a.f(a)
