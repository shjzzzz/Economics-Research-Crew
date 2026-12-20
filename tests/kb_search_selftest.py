#!/usr/bin/env python3
"""Offline self-test for payload/.claude/scripts/kb_search.py.

Usage: python kb_search_selftest.py <path-to-kb_search.py>
Builds a throw-away vault in the temp dir, runs index/search/stats through the CLI and prints
"  PASS <name>" / "  FAIL <name>" lines (parsed by tests/run.ps1). Exit 0 only if every check passes.
No network, no models.
"""
import os, re, sys, json, subprocess, tempfile, shutil
kb = sys.argv[1]
v = tempfile.mkdtemp(prefix="kbtest-")
def w(rel, text):
    p = os.path.join(v, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write(text)
w("02-Literature/smith2020.md", "---\ntype: literature\ncite_key: smith2020\ntitle: Tax Compliance and Audit Threats\nauthors: [Smith, Jones]\nyear: 2020\nkeywords: [tax compliance, 纳税遵从]\nverification: verified\n---\n# 研究问题\n本文研究税收遵从度与稽查威慑的关系，使用双重差分设计。\n\n## Identification\nWe use staggered DID. See [[chen2018]].\n\n"+("填充文字。\n"*10))
w("02-Literature/chen2018.md", "---\ntype: literature\ncite_key: chen2018\ntitle: 增值税改革与企业投资\nyear: 2018\nclaim_scope: 独特样本口径甲乙\nverification: unverified\n---\n# 摘要\n增值税转型显著提高了企业投资，识别策略为断点回归。 back to [[smith2020]]\n")
w("06-Theories/mech.md", "---\ntype: theory\ntitle: Deterrence mechanism\n---\n# Mechanism\nAudit probability raises compliance. See [[smith2020]].\n")
w("旧税法笔记.md", "增值税暂行条例 legacy note\n")
w("02-Literature/_sources/raw.md", "raw source about 稽查威慑\n")
w("03-Data/raw/x.md", "稽查威慑 should not be indexed\n")
w(".claude/skills/a.md", "稽查威慑 hidden\n")
w("Meta/aliases.csv", "canonical,alias\n纳税遵从,tax compliance\n税收遵从,纳税遵从\n")
def run(*a):
    r = subprocess.run([sys.executable, "-X", "utf8", kb] + list(a) + ["--vault", v], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout, r.stderr
ok = True
def chk(c, n):
    global ok
    print(("  PASS " if c else "  FAIL ") + n); ok = ok and c
rc, out, err = run("index"); chk(rc == 0 and "indexed 5" in out, "index first run: " + out.strip())
rc, out, err = run("index"); chk("indexed 0, unchanged 5" in out, "incremental no-op: " + out.strip())
rc, out, _ = run("search", "遵从"); j = json.loads(out)
chk(rc == 0 and any(h["cite_key"] == "smith2020" for h in j["hits"]), "2-char CJK hit")
chk(all(h["path"] != "旧税法笔记.md" for h in j["hits"]), "legacy not in default scope")
rc, out, _ = run("search", "tax", "compliance"); j = json.loads(out)
chk(j["hits"] and j["hits"][0]["cite_key"] == "smith2020", "english hit ranks smith2020 first")
rc, out, _ = run("search", "样本口径"); j = json.loads(out)
chk(any(h["cite_key"] == "chen2018" and h["heading_path"] == "(frontmatter)" for h in j["hits"]), "claim_scope in frontmatter is searchable")
rc, out, _ = run("search", "纳税遵从"); j = json.loads(out)
chk(any(h["cite_key"] == "smith2020" for h in j["hits"]) and "tax compliance" in j["expanded"], "alias expansion zh->en: " + str(j["expanded"]))
rc, out, _ = run("search", "稽查威慑"); j = json.loads(out)
paths = [h["path"] for h in j["hits"]]
chk("03-Data/raw/x.md" not in paths and ".claude/skills/a.md" not in paths and "02-Literature/_sources/raw.md" not in paths, "excluded dirs / raw tier not returned: " + str(paths))
rc, out, _ = run("search", "稽查威慑", "--scope", "all"); j = json.loads(out)
paths = [h["path"] for h in j["hits"]]
chk("02-Literature/_sources/raw.md" in paths and "03-Data/raw/x.md" not in paths, "scope all includes raw, still excludes 03-Data")
rc, out, _ = run("search", "增值税", "--scope", "legacy"); j = json.loads(out)
chk(any(h["path"] == "旧税法笔记.md" for h in j["hits"]), "scope legacy finds root note")
h = j["hits"][0]
chk(all(k in h for k in ("cite_key","path","heading_path","line_start","line_end","score","verification","snippet","tier")), "anchor fields present")
rc, out, _ = run("search", "断点回归", "--year", "2015-2019"); j = json.loads(out)
chk(len(j["hits"]) == 1 and j["hits"][0]["cite_key"] == "chen2018", "year filter keeps 2018")
rc, out, _ = run("search", "断点回归", "--year", "2020"); j = json.loads(out)
chk(j["hits"] == [] and j.get("note") == "no match", "year filter excludes -> no match note")
rc, out, _ = run("search", "断点回归", "--type", "theory"); j = json.loads(out)
chk(j["hits"] == [], "type filter")
rc, out, _ = run("search", "断点回归", "--expand-links", "1"); j = json.loads(out)
links = [h for h in j["hits"] if h["via"] == "link"]
chk(any(h["cite_key"] == "smith2020" for h in links), "expand-links adds neighbour: " + str([h["path"] for h in links]))
rc, out, _ = run("search", "遵从", "火星", "殖民"); j = json.loads(out)
chk(j["hits"] and j["hits"][0]["coverage"] < 0.5 and j.get("note", "").startswith("weak match"), "partial match reports low coverage and a weak-match note")
rc, out, _ = run("search", "税收遵从", "稽查威慑"); j = json.loads(out)
chk(j["hits"] and j["hits"][0]["coverage"] == 1.0 and "note" not in j, "full match has coverage 1.0 and no note")
rc, out, _ = run("search", "完全不存在的词语"); j = json.loads(out)
chk(rc == 0 and j["hits"] == [] and j["note"] == "no match", "no match output")
rc, out, _ = run("search", "Callaway Sant'Anna Wooldridge" ); chk(rc == 0, "odd query does not crash")
rc, out, _ = run("search", '"staggered DID"', "--mode", "all"); j = json.loads(out); chk(len(j["hits"]) >= 1, "quoted phrase")
v2 = tempfile.mkdtemp(prefix="kbtest2-")
os.makedirs(os.path.join(v2, "02-Literature"))
for i in range(30):
    open(os.path.join(v2, "02-Literature", "n%d.md" % i), "w", encoding="utf-8").write("# t%d\n共同词汇 并发测试 %d\n" % (i, i))
procs = [subprocess.Popen([sys.executable, "-X", "utf8", kb, "search", "并发测试", "--vault", v2], stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(4)]
res = [(p.communicate(), p.returncode) for p in procs]
chk(all(rc == 0 and json.loads(o.decode("utf-8"))["total"] > 0 for (o, e), rc in res), "4 concurrent first-time searches all succeed")
out5 = subprocess.run([sys.executable, "-X", "utf8", kb, "search", "并发测试", "--vault", v2, "--limit", "5"], capture_output=True, text=True, encoding="utf-8").stdout
chk(len({h["path"] for h in json.loads(out5)["hits"]}) == 5, "--limit counts documents, not chunks")
shutil.rmtree(v2, ignore_errors=True)
v3 = tempfile.mkdtemp(prefix="kbtest3-")  # separate vault: the counts checked below stay those of v
def w3(rel, text):
    p = os.path.join(v3, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write(text)
def run3(*a):
    r = subprocess.run([sys.executable, "-X", "utf8", kb] + list(a) + ["--vault", v3], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout, r.stderr
w3("08-Research-Notes/old-view.md", "---\ntype: synthesis\nsuperseded_by: \"[[new-view]]\"\n---\n# 旧结论\n留抵退税效应很大 独特词语戊己。\n")
w3("08-Research-Notes/new-view.md", "---\ntype: synthesis\n---\n# 新结论\n留抵退税效应有限 独特词语戊己。\n")
w3("08-Research-Notes/old2.md", "---\ntype: synthesis\n---\n# 旧口径\n起征点 独特词语庚辛。\n")
w3("08-Research-Notes/new2.md", "---\ntype: synthesis\nsupersedes: [\"[[old2]]\"]\n---\n# 新口径\n独特词语庚辛。\n")
w3("07-Methods/fact.md", "---\ntype: method\n---\n# 规定\n独特词语壬癸 税率 3% [source: law1 | valid_to: 2019-12-31]\n")
rc, out, _ = run3("search", "戊己"); j = json.loads(out)
st = [(h["path"], h.get("stale")) for h in j["hits"]]
chk([p for p, _ in st][:2] == ["08-Research-Notes/new-view.md", "08-Research-Notes/old-view.md"] and st[1][1] and "new-view" in st[1][1], "superseded_by page ranks after its replacement with a stale reason: " + str(st))
rc, out, _ = run3("search", "起征点", "庚辛"); j = json.loads(out)
st = [(h["path"], h.get("stale")) for h in j["hits"]]
chk(st and st[-1][0] == "08-Research-Notes/old2.md" and "new2" in (st[-1][1] or ""), "a page listed under supersedes: is demoted: " + str(st))
rc, out, _ = run3("search", "壬癸"); j = json.loads(out)
chk(j["hits"] and "valid_to" in (j["hits"][0].get("stale") or ""), "chunk whose fact lines are past valid_to is marked stale")
shutil.rmtree(v3, ignore_errors=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(kb))); sys.dont_write_bytecode = True
import wiki_lint as _wl
fm = _wl.parse_frontmatter("---\nstatus: superseded # old view\ntitle: 'A # B'\nyear: 2020  # approx\ntags: [a, b]  # x\nlang: C#\n---\n")[0]
chk(fm == {"status": "superseded", "title": "A # B", "year": "2020", "tags": ["a", "b"], "lang": "C#"}, "frontmatter: a trailing ' # comment' is not part of the value; quoted '#' and C# are kept: " + str(fm))
qr = os.path.join(v, "qrels.json")
open(qr, "w", encoding="utf-8").write(json.dumps([{"q": "增值税转型", "expect": ["chen2018"]}, {"q": "稽查威慑", "expect": ["mech"], "hop": True}], ensure_ascii=False))
rc, out, _ = run("eval", qr); j = json.loads(out)
chk(j.get("cases") == 1 and j.get("hop_cases") == 1 and j.get("hop_recall_plain", {}).get("@10") == 0.0 and j.get("hop_found_expand1") == 1.0, "eval scores hop cases apart, with and without link expansion: " + out.strip()[:200])
w("05-Areas/fresh.md", "---\ntype: area\n---\n# 新页\n独特词汇甲乙丙丁。\n")
rc, out, _ = run("search", "甲乙丙丁"); j = json.loads(out)
chk(any(h["path"] == "05-Areas/fresh.md" for h in j["hits"]), "search sees a new note without a separate index run")
os.remove(os.path.join(v, "05-Areas/fresh.md"))
run("index")
# incremental: change one file
w("02-Literature/chen2018.md", "---\ntype: literature\ncite_key: chen2018\nyear: 2018\n---\n# 摘要\n全新内容 工具变量。\n")
rc, out, _ = run("index"); chk("indexed 1, unchanged 4" in out, "changed file re-indexed only: " + out.strip())
rc, out, _ = run("search", "断点回归"); chk(json.loads(out)["hits"] == [], "old content gone after reindex")
os.remove(os.path.join(v, "06-Theories/mech.md"))
rc, out, _ = run("index"); chk("removed 1" in out, "deleted file removed: " + out.strip())
rc, out, _ = run("stats"); s = json.loads(out); chk(s["docs"] == 4 and "wiki" in s["by_tier"], "stats")
chk(os.path.exists(os.path.join(v, ".erc-index", ".gitignore")), ".erc-index/.gitignore written")
w("Meta/spec-ledger.json", json.dumps({"version": 1, "entries": {"p.s1": {"id": "p.s1", "purpose": "baseline", "outcome": "ln_vat", "treatment": "merger"}}}))
rc, out, _ = run("search", "ln_vat", "--scope", "meta"); j = json.loads(out)
chk(any(h["path"] == "Meta/spec-ledger.json" and h["heading_path"] == "p.s1" for h in j["hits"]), "spec ledger indexed one section per entry")
w("01-Research-Projects/pA/results-ledger.json", json.dumps({"version": 1, "entries": {"did_main": {"id": "did_main", "value": "0.142", "label": "vat_rebate_effect"}}}))
rc, out, _ = run("search", "vat_rebate_effect", "--scope", "project"); j = json.loads(out)
chk(any(h["path"] == "01-Research-Projects/pA/results-ledger.json" and h["heading_path"] == "did_main" for h in j["hits"]), "per-project results ledger indexed under project scope")
q = os.path.join(v, "qrels.json")
open(q, "w", encoding="utf-8").write(json.dumps([
    {"q": "稽查威慑", "expect": ["smith2020"]},
    {"q": "tax compliance", "expect": ["smith2020"]},
    {"q": "火星殖民", "expect": ["smith2020"]},
    {"q": "完全不存在的外星税制", "expect": [], "trap": True},
    {"q": "遵从 火星 殖民", "expect": [], "trap": True},
], ensure_ascii=False))
rc, out, _ = run("eval", q, "--k", "1,5"); j = json.loads(out)
chk(rc == 0 and j["cases"] == 3 and j["recall"]["@5"] == 0.667 and j["misses"] == ["火星殖民"], "eval: recall@5 = 2/3 and the miss is listed")
chk(j.get("trap_cases") == 2 and j.get("trap_refused") == 2 and j.get("trap_refusal_rate") == 1.0, "eval: trap cases refused (no match + weak match)")
def run_env(extra, *a):
    env = {k: x for k, x in os.environ.items() if k != "ERC_SEARCH_LOG"}; env.update(extra)
    r = subprocess.run([sys.executable, "-X", "utf8", kb] + list(a) + ["--vault", v], capture_output=True, text=True, encoding="utf-8", env=env)
    return r.returncode, r.stdout
logp = os.path.join(v, ".erc-index", "search-log.jsonl")
run_env({}, "search", "tax compliance")
off = not os.path.exists(logp)
run_env({"ERC_SEARCH_LOG": "1"}, "search", "tax compliance")
run_env({"ERC_SEARCH_LOG": "1"}, "search", "tax compliance")
run_env({"ERC_SEARCH_LOG": "1"}, "search", "完全不存在的外星税制")
lg = [json.loads(x) for x in open(logp, encoding="utf-8").read().splitlines()] if os.path.exists(logp) else []
chk(off and len(lg) == 3 and lg[0]["query"] == "tax compliance" and lg[0]["scope"] == "wiki" and lg[0]["hits"] > 0
    and lg[0]["top"][0] == "02-Literature/smith2020.md" and len(lg[0]["top"]) <= 5 and lg[2]["hits"] == 0
    and "snippet" not in open(logp, encoding="utf-8").read(),
    "search log is off by default and records query, hit count and top paths when ERC_SEARCH_LOG=1")
dr = os.path.join(v, "draft.json")
rc, out, _ = run("eval-draft", "--out", dr); d = json.load(open(dr, encoding="utf-8")) if os.path.exists(dr) else []
rc2, o2, _ = run("eval", dr); j2 = json.loads(o2) if rc2 == 0 else {}
chk(rc == 0 and len(d) == 2 and all(c["needs_review"] for c in d)
    and any(c["q"] == "tax compliance" and c["expect"] == ["smith2020"] for c in d)
    and any(c["q"] == "完全不存在的外星税制" and c["expect"] == [] for c in d)
    and j2.get("cases") == 1 and j2.get("trap_refused") == 1,
    "eval-draft turns the search log into needs_review cases, zero-hit queries as traps")
q2 = os.path.join(v, "qrels2.json")
open(q2, "w", encoding="utf-8").write(json.dumps([
    {"q": "tax compliance", "expect": ["smith2020"], "category": "en"},
    {"q": "稽查威慑", "expect": ["smith2020"], "category": "zh"},
    {"q": "火星殖民", "expect": ["smith2020"], "category": "zh"}], ensure_ascii=False))
rc, out, _ = run("eval", q2, "--k", "5"); j = json.loads(out)
bc = j.get("by_category", {})
plain = json.loads(run("eval", q, "--k", "5")[1])
chk(rc == 0 and j["ndcg"]["@5"] > 0 and bc.get("en") == {"cases": 1, "recall": {"@5": 1.0}, "mrr": 1.0}
    and bc.get("zh", {}).get("cases") == 2 and bc["zh"]["recall"]["@5"] == 0.5
    and "by_category" not in plain and "ndcg" in plain,
    "eval reports ndcg and per-category recall")
w("04-MOC/tax-moc.md", "---\ntype: moc\ntitle: 税收遵从总览\n---\n# MOC\n[[smith2020]] [[chen2018]]\n")
rc, out, _ = run("orient", "纳税遵从", "工具变量"); j = json.loads(out)
years = [x["year"] for x in j["timeline"] if x["year"] is not None]
chk(rc == 0 and j["matched_aliases"] and any(m["path"] == "04-MOC/tax-moc.md" for m in j["mocs"]) and years == sorted(years) and len(years) >= 2,
    "orient: returns matched aliases, MOCs, and chronological timeline")
ans_ok = os.path.join(v, "ans_ok.md")
open(ans_ok, "w", encoding="utf-8").write("- 稽查威慑提高遵从 [source: smith2020 | as-of: 2026-11-27]\n见 [@chen2018]。\n")
rc, out, _ = run("check-cites", ans_ok); j = json.loads(out)
chk(rc == 0 and j["ok"] and set(j["valid"]) == {"smith2020", "chen2018"}, "check-cites passes on valid vault sources")
ans_bad = os.path.join(v, "ans_bad.md")
open(ans_bad, "w", encoding="utf-8").write("- 幻觉引用 [source: ghost9999 | as-of: 2026-11-27]\n见 [@missing2025]。\n")
rc, out, _ = run("check-cites", ans_bad); j = json.loads(out)
chk(rc == 1 and not j["ok"] and set(j["unknown"]) == {"ghost9999", "missing2025"}, "check-cites fails on unknown sources")
rc, out, _ = run("context", "稽查威慑", "--limit", "3"); j = json.loads(out)
chk(rc == 0 and j["items"] and all(re.match(r".+#L\d+-L\d+$", i["ref"]) and i["excerpt"] for i in j["items"]) and not any("raw.md" in i["path"] or "03-Data" in i["path"] for i in j["items"]),
    "context pack: refs path#Lx-Ly with excerpts, no raw/data")
rc, out, _ = run("context", "完全不存在的外星税制"); j = json.loads(out)
chk(rc == 0 and j["items"] == [] and "no match" in j["note"], "context pack: no match says so")
env = dict(os.environ, ERC_COGNEE_PYTHON=os.path.join(v, "no-such-python"))
r = subprocess.run([sys.executable, "-X", "utf8", kb, "search", "遵从", "--engine", "cognee", "--vault", v], capture_output=True, text=True, encoding="utf-8", env=env)
chk(r.returncode in (3, 0) and (r.returncode == 0 or ("cognee" in r.stderr and "3.14" in r.stderr and "torch" in r.stderr.lower())),
    "cognee engine without cognee: install hint (Python 3.14, one torch), exit 3")
sys.path.insert(0, os.path.dirname(os.path.abspath(kb)))
import importlib.util
sp = importlib.util.spec_from_file_location("kbmod", kb); km = importlib.util.module_from_spec(sp); sp.loader.exec_module(km)
recs, stamps = km.cognee_records(__import__("pathlib").Path(v), ["wiki"])
blob = "\n".join(recs)
chk(recs and "smith2020.md#L" in blob and "raw source" not in blob and "不应" not in blob and "旧税法" not in blob and "should not be indexed" not in blob and "hidden" not in blob,
    "cognee scope: only Tier 1 wiki records, each anchored to path#Lx-Ly; raw/legacy/data/skills excluded")
try:
    km.cognee_records(__import__("pathlib").Path(v), ["raw"]); bad = False
except SystemExit:
    bad = True
chk(bad, "cognee scope: raw tier refused")
os.environ.update(OPENAI_API_KEY="sk-test", LLM_API_KEY="k", LLM_ENDPOINT="http://x", HF_TOKEN="keepme")
_, removed = km.cognee_scrub(__import__("pathlib").Path(v))
chk({"OPENAI_API_KEY", "LLM_API_KEY", "LLM_ENDPOINT"} <= set(removed) and os.environ.get("HF_TOKEN") == "keepme" and os.environ["TELEMETRY_DISABLED"] == "1"
    and os.environ["GRAPH_EXTRACTOR"] == "gliner_demo", "cognee local guard: remote keys/endpoints removed, telemetry off, local extractor")
shutil.rmtree(v, ignore_errors=True)
print("kb_search selftest: " + ("ALL OK" if ok else "SOME FAILED"))
sys.exit(0 if ok else 1)
