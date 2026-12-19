#!/usr/bin/env python3
"""Offline self-test for the empirical line of paper_tools.py (spec ledger, log-point conversion, polish fidelity,
replication package, stage checks specs_logged / package_ready).

Usage: python empirical_selftest.py <path-to-paper_tools.py>
Builds a throw-away vault, prints "  PASS <name>" / "  FAIL <name>" lines (parsed by tests/run.ps1).
Exit 0 only if every check passes. No network, no models.
"""
import concurrent.futures, csv, json, os, shutil, subprocess, sys, tempfile, zipfile
pt = os.path.abspath(sys.argv[1])
v = tempfile.mkdtemp(prefix="emptest-")
proj = "01-Research-Projects/demo"


def w(rel, text):
    p = os.path.join(v, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write(text)
    return p


def run(*a):
    r = subprocess.run([sys.executable, "-X", "utf8", pt, "--vault", v] + list(a), capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


ok = True


def chk(c, n):
    global ok
    print(("  PASS " if c else "  FAIL ") + n)
    ok = ok and c


os.makedirs(os.path.join(v, "Meta"))
code = w(proj + "/replication/code/03_main.do", "reghdfe y d, absorb(id)\n")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(pt))
import paper_tools as P  # noqa: E402

chk(P.stage_check(v, "specs_logged", []) != [], "specs_logged blocks while the spec ledger is empty")
rc, out = run("spec", "log", "--id", "d.s1", "--purpose", "baseline", "--planned", "--estimate", "0.25", "--p", "0.01",
              "--script", proj + "/replication/code/03_main.do")
chk(rc == 0, "spec log baseline")
for i in range(2, 7):
    run("spec", "log", "--id", "d.s%d" % i, "--purpose", "exploration", "--p", {2: "0.02", 3: "0.08"}.get(i, "0.5"))
rc, out = run("results", "register", "--id", "t2.b", "--value", "0.25", "--spec", "d.s1", "--source", proj + "/replication/code/03_main.do")
chk(rc == 0, "results register --spec links a number to its specification")
rc, out = run("results", "register", "--id", "t2.x", "--value", "1", "--spec", "nope")
chk(rc != 0, "results register refuses an unknown spec")
run("results", "register", "--id", "t2.c", "--value", "0.1", "--spec", "d.s2", "--no-source-reason", "test")
rc, out = run("spec", "summary", "--json")
j = json.loads(out[:out.rindex("}") + 1])
chk(j["logged"] == 6 and j["reported"] == 2 and j["reported_unplanned"] == ["d.s2"], "spec summary: tried 6, reported 2, unplanned d.s2")
chk(j["sig_share_all"] == 0.333, "spec summary counts significance at 5% (p=0.08 is not significant)")
chk(not any("选择性报告" in x for x in j["warnings"]), "spec summary raises no selective-reporting signal")
chk(P.stage_check(v, "specs_logged", []) == [], "specs_logged passes once specs are logged")

d = w(proj + "/paper/draft.md", "税收增加 {{res:t2.b}}，即 25%。\n\n换算为 {{res:t2.b:pct}}%。\n")
rc, out = run("results", "check", d)
chk("28.4" in out and "{{res:t2.b:pct}}" in out, "results check catches a log point written as a percentage")
rc, out = run("results", "render", d, "-o", os.path.join(v, "r.md"))
chk("换算为 28.4%" in open(os.path.join(v, "r.md"), encoding="utf-8").read(), "{{res:id:pct}} renders (e^b-1)*100")
run("results", "register", "--id", "t1.n", "--value", "28002.4", "--no-source-reason", "test")
d2 = w(proj + "/paper/n.md", "样本 {{res:t1.n:c0}} 户，均值 {{res:t1.n:c2}}。\n")
run("results", "render", d2, "-o", os.path.join(v, "n.md"))
chk("样本 28,002 户，均值 28,002.40。" in open(os.path.join(v, "n.md"), encoding="utf-8").read(), "{{res:id:c0}} / {{res:id:c2}} render with a thousands separator")
rc1, s1 = run("results", "sample", "--n", "2", "--seed", "7")
rc2, s2 = run("results", "sample", "--n", "2", "--seed", "7")
chk(rc1 == 0 and s1 == s2 and "seed=7" in s1 and s1.count("\n- ") == 2, "results sample picks a reproducible random subset")
run("results", "register", "--id", "t9.lbl", "--value", "h_DA", "--no-source-reason", "test")
rc, s5 = run("results", "sample", "--n", "100", "--seed", "1")
chk("t9.lbl" not in s5 and "跳过 1 条非数值条目" in s5, "results sample draws only numeric entries and reports how many it skipped")
rc, s3 = run("cite", "sample")
run("cite", "add", "--key", "smith2020", "--title", "A test paper", "--year", "2020", "--offline")
rc, s4 = run("cite", "sample", "--n", "3", "--seed", "1")
chk("为空" in s3 and "smith2020" in s4, "cite sample handles an empty map and lists registered keys")

a = w("a.md", "改革可能提高了税收 {{res:t2.b}}，但并非所有地区都不显著。This may not hold.\n")
b = w("b.md", "改革证明提高了税收 {{res:t2.b}}，但并非所有地区都显著。This clearly holds.\n")
c = w("c.md", "改革或许提高了税收 {{res:t2.b}}，但并非所有地区都不显著。This may not hold.\n")
rc, out = run("polish", "check", "--before", a, "--after", b)
chk(rc != 0 and "否定词" in out and "语气变强" in out, "polish check fails on a dropped negation and warns on stronger tone")
rc, out = run("polish", "check", "--before", a, "--after", c)
chk(rc == 0, "polish check passes a meaning-preserving rewrite")

chk(any("README" in e for e in P.stage_check(v, "package_ready", [], project="demo")), "package_ready blocks without README")
w(proj + "/replication/README.md", "# R\n## 数据可得性\n保密\n## 计算环境\nStata 18\n## 运行说明\nrun main.do\n")
rc, out = run("package", "check", os.path.join(v, proj, "replication"))
chk(rc != 0 and "表图对照" in out and "主脚本" in out, "package check lists the missing section and master script")
w(proj + "/replication/README.md", "# R\n## 数据可得性\n保密\n## 计算环境\nStata 18\n## 运行说明\nrun main.do\n## 表图对照\n表1 03_main\n")
w(proj + "/replication/main.do", 'do "code/03_main.do"\ncd "C:\\Users\\me"\n')
w(proj + "/replication/notes.md", "zero\u200bwidth\n")
docx = os.path.join(v, proj, "replication", "paper.docx")
with zipfile.ZipFile(docx, "w") as z:
    z.writestr("docProps/core.xml", "<cp:coreProperties><dc:creator>Zhou</dc:creator><cp:lastModifiedBy>Zhou</cp:lastModifiedBy></cp:coreProperties>")
    z.writestr("word/document.xml", "<w:document/>")
rc, out = run("package", "check", os.path.join(v, proj, "replication"))
chk(rc == 0 and "绝对路径" in out and "隐藏字符" in out and "Zhou" in out, "package check passes with warnings for paths, hidden characters, author metadata")
rc, out = run("package", "check", os.path.join(v, proj, "replication"), "--fix")
core = zipfile.ZipFile(docx).read("docProps/core.xml").decode()
chk("Zhou" not in core and "\u200b" not in open(os.path.join(v, proj, "replication", "notes.md"), encoding="utf-8").read(),
    "package check --fix strips hidden characters and Office author fields")
chk(P.stage_check(v, "package_ready", [], project="demo") == [], "package_ready passes")

# parallel sessions, reproducibility states, undeclared inputs, results link, numbering and lint precision
with concurrent.futures.ThreadPoolExecutor(6) as ex:
    rcs = list(ex.map(lambda i: run("--project", "demo", "results", "register", "--id", "par.x%d" % i, "--value", str(i), "--no-source-reason", "t")[0], range(12)))
led = json.load(open(os.path.join(v, proj, "results-ledger.json"), encoding="utf-8"))["entries"]
chk(rcs == [0] * 12 and sum(k.startswith("par.") for k in led) == 12, "12 parallel registrations all survive in the ledger")
events = [json.loads(x) for x in open(os.path.join(v, "Meta", "run-ledger.jsonl"), encoding="utf-8")]
chk(sum(str(e.get("id", "")).startswith("par.") for e in events) == 12, "parallel sessions keep every run-ledger line")
w(proj + "/data/a.csv", "x\n1\n"); w(proj + "/data/b.csv", "x\n1\n")
scr = w(proj + "/code/python/m.py", "import csv\nP='%s/'\na=open(P+'data/a.csv'); b=open(P+'data/b.csv')\nopen(P+'output/o.csv','w').write('row,coef\\nb,0.1234\\n')\n" % proj)
w(proj + "/output/o.csv", "row,coef\nb,0.1234\n")
imp = ["--project", "demo", "results", "import", proj + "/output/o.csv", "--prefix", "lk", "--script", proj + "/code/python/m.py", "--data", proj + "/data/a.csv"]
rc, out = run(*imp)
rc2, out2 = run(*imp, "--data", proj + "/data/b.csv")
chk(rc == 0 and "b.csv" in out and "a.csv、" not in out and "o.csv" not in out.split("未登记")[-1] and "未登记的输入" not in out2, "results import names the inputs a script reads but --data leaves out")
rc, out = run("--project", "demo", "results", "verify", "--prefix", "lk")
d2 = w(proj + "/paper/r.md", "{{res:lk.b.coef}}\n")
gate = P.stage_check(v, "results_reproduced", [d2], project="demo")
chk(rc == 0 and "matches_output 1" in out and any("尚未重跑" in x for x in gate), "verify without --rerun reports matches_output and does not satisfy results_reproduced")
run("--project", "demo", "results", "verify", "--prefix", "lk", "--rerun", "--yes")
rc, out = run("--project", "demo", "results", "verify", "--prefix", "lk")
chk("reproduced 1" in out and P.stage_check(v, "results_reproduced", [d2], project="demo") == [], "a re-run result stays reproduced when re-read later")
open(scr, "a", encoding="utf-8").write("# edited\n")
chk("matches_output 1" in run("--project", "demo", "results", "verify", "--prefix", "lk")[1], "editing the script withdraws the reproduced status")
for i, b, s in (("e1", "0.1624", "0.0361"), ("e2", "0.1619", "0.0552"), ("e3", "-0.0501", "0.0200")):
    run("--project", "demo", "results", "register", "--id", "lk2." + i, "--value", b, "--se", s, "--no-source-reason", "t")
body = "配偶帮助上升0.162（0.036），另一估计为0.162，下降为-0.050（0.020）。\n\n| | (1) |\n|---|---|\n| 配偶 | 0.162\\*\\* |\n|  | （0.055） |\n"
dl = w(proj + "/paper/link.md", body)
mp = os.path.join(v, "map.csv")
rc, out = run("--project", "demo", "results", "link", dl, "-o", mp)
rows = list(csv.DictReader(open(mp, encoding="utf-8-sig")))
chk(rc == 0 and [(r["text"], r["choice"]) for r in rows] == [
    ("0.162", "{{res:lk2.e1:3}}"), ("0.036", "{{res:lk2.e1:se3}}"), ("0.162", ""), ("-0.050", "{{res:lk2.e3:3}}"), ("0.020", "{{res:lk2.e3:se3}}"),
    ("0.162", "{{res:lk2.e2:3}}"), ("0.055", "{{res:lk2.e2:se3}}")], "results link fills only coefficient and standard error pairs; a lone number is left to the researcher")
rc, out = run("--project", "demo", "results", "link", dl, "--apply", mp)
run("--project", "demo", "results", "render", dl, "-o", os.path.join(v, "link.out.md"))
new = open(dl, encoding="utf-8").read()
chk(rc == 0 and new.count("{{res:") == 6 and open(os.path.join(v, "link.out.md"), encoding="utf-8").read() == body, "results link --apply keeps the rendered text identical")
rc, out = run("--project", "demo", "results", "link", dl, "--apply", mp)
chk(rc != 0 and open(dl, encoding="utf-8").read() == new, "results link --apply refuses a map that no longer fits the draft")
rc, out = run("format", "check", w(proj + "/paper/n1.md", "# 题目\n\n## 1 引言\n\n见第4.2部分。\n\n### 2.1 数据来源说明\n"))
rc2, out2 = run("format", "check", w(proj + "/paper/n2.md", "# 题目\n\n## 一、引言\n\n见第四部分（二）。\n\n### （一）数据来源\n\n#### 1. 样本来源说明\n"))
chk("有 3 处用了阿拉伯数字" in out and "阿拉伯数字" not in out2, "format check asks for 一、（一）1. numbering in Chinese manuscripts")
shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "payload", "Meta", "ai-tells.json"), os.path.join(v, "Meta"))
rc, out = run("polish", "scan", w(proj + "/paper/s.md", "老人在2018年首次报告诊断，首次确诊后家庭照料增加。[^p2016]\n\n[^p2016]: 国务院文件，老人首次参保。\n"))
rc2, out2 = run("polish", "scan", w(proj + "/paper/s2.md", "本文首次考察了这一问题，变量 da0071 缺失较多。\n"))
chk("[夸大" not in out and "[工作记录" not in out and "[夸大" in out2 and "[工作记录" in out2, "polish scan tells 首次报告诊断 and footnote ids from novelty claims and variable codes")

# citation ledger under slow or rate-limited Crossref, PDF fonts, fragmented paragraphs
import io, urllib.error, urllib.request, zlib
calls, waits = [], []


def limited(req, timeout=0):
    calls.append(1)
    if len(calls) < 3:
        raise urllib.error.HTTPError("u", 429, "slow down", {"Retry-After": "7"}, None)
    return io.BytesIO(b'{"message": {"title": ["T"], "reference": [{"DOI": "10.1/ABC"}, {"key": "no doi"}]}}')


real_open, real_sleep = urllib.request.urlopen, P.time.sleep
mocked = os.environ.pop("ERC_CROSSREF_MOCK", None)
urllib.request.urlopen, P.time.sleep = limited, waits.append
refs = P._crossref_refs("10.1/x")
urllib.request.urlopen, P.time.sleep = real_open, real_sleep
if mocked:
    os.environ["ERC_CROSSREF_MOCK"] = mocked
chk(len(calls) == 3 and waits == [7, 7], "a rate-limited Crossref answer is retried after the wait the server asks for")
chk(refs == {"10.1/abc"}, "cite relevance reads the core paper's reference list from Crossref")
cm = os.path.join(v, "Meta", "citation-map.json")


def put(status):
    w("Meta/citation-map.json", json.dumps({"version": 1, "entries": {"k1": {"key": "k1", "title": "T", "status": status}}}))


def verify(e):
    free.append(not P.orc._HELD)
    e["status"], e["note_verify"] = "verified", "ok"
    if len(free) == 2:
        put("confirmed")  # the researcher confirms it in another session while Crossref is being asked


free = []
put("unverified")
P.update_entry(v, "k1", verify)
first = json.load(open(cm, encoding="utf-8"))["entries"]["k1"]["status"]
put("unverified")
P.update_entry(v, "k1", verify)
chk(free == [True, True] and not P.orc._HELD and first == "verified" and json.load(open(cm, encoding="utf-8"))["entries"]["k1"]["status"] == "confirmed",
    "cite verify asks Crossref without holding the lock and keeps a confirmation made meanwhile")
for name, body in (("t3", b"<< /Type /Font /Subtype /Type3 >>"), ("tt", b"<< /Type /Font /Subtype /TrueType >>"),
                   ("t3z", b"<< /Type /ObjStm /N 1 >>\nstream\n" + zlib.compress(b"<< /Subtype /Type3 >>") + b"\nendstream")):
    w(proj + "/output/figures/%s.pdf" % name, "")
    open(os.path.join(v, proj, "output", "figures", name + ".pdf"), "wb").write(b"%PDF-1.5\n" + body)
t3 = [x for x in P.layout_problems(v)[1] if "Type 3" in x]
chk(len(t3) == 2 and not any("/tt.pdf" in x for x in t3), "layout check flags Type 3 fonts in PDF figures, object streams included")
frag = "## 一、引言\n\n" + "\n\n".join("这是第%s个单句段。" % c for c in "甲乙丙丁")
runs = P.fragment_runs(frag, 4), P.fragment_runs(frag.replace("这是第丙", "## 二、背景\n\n这是第丙"), 4), P.fragment_runs(frag.replace("这是第丙个单句段。", "注：表注。"), 4)
chk(runs == ([(3, 4)], [], []), "polish scan reports a run of one-sentence paragraphs but not across headings or notes")

shutil.rmtree(v, ignore_errors=True)
print("empirical selftest: " + ("ALL OK" if ok else "SOME FAILED"))
sys.exit(0 if ok else 1)
