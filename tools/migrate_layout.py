"""Migrate an old-layout vault: (1) move project files into the project folder, (2) rename the old top-level folders.

  python tools/migrate_layout.py VAULT --rename-dirs          dry run: folder renames, conflicts, files whose paths would be rewritten
  python tools/migrate_layout.py VAULT --rename-dirs --apply  rename and rewrite (stops on any conflict)
  Renames 03-Literature->02-Literature, 06-Data->03-Data, MOC->04-MOC, 02-Areas->05-Areas, 04-Theories->06-Theories,
  05-Methods->07-Methods, 07-Code->09-Code, 09-Writing->10-Writing, 10-Archive->11-Archive (a folder that is absent is skipped; a
  target that already exists and is not empty is a conflict). Path references (paths, [[wikilinks]], frontmatter sources, scripts,
  ledgers) are rewritten in one simultaneous pass; raw data, _sources/, versions/ and Meta/log.md are not touched.
  Same backup / log / CSV conventions as below. Run the project move below first if the vault still has 07-Code/<lang>/<project>.

Project move (default mode): move old-layout project files into the project folder and rewrite path references.

  python tools/migrate_layout.py VAULT                  dry run: moves, conflicts, files whose paths would be rewritten
  python tools/migrate_layout.py VAULT --show           dry run plus every rewritten line
  python tools/migrate_layout.py VAULT --apply          move and rewrite (stops on any conflict)
  --map=OLD=NEW                                         extra move (vault-relative dir or file), e.g. a folder whose
                                                        name is not the project name

Moves 07-Code/<lang>/<project>/ -> 01-Research-Projects/<project>/code/<lang>/ and
06-Data/processed/<project>/ -> 01-Research-Projects/<project>/data/; _shared/ and non-project names are left alone.
Rewrites references in scripts, notes and ledgers (07-Code, 01-Research-Projects, Meta, 08-Research-Notes, 09-Writing,
root files); skips data/, versions/, Meta/log.md. Moved scripts that locate the vault from __file__ get one more "..".
Edited files are backed up to _erc-backups/layout-migration-<time>/; moves are listed in Meta/layout-migration-<time>.csv;
one line is appended to Meta/log.md. Not caught: a directory kept in a variable and joined later
(global PROC ".../06-Data/processed" then "$PROC/x.dta") -- grep for those after applying.
Check afterwards: python tools/migrate_layout.py VAULT --check (every ledger path exists) and results verify --all."""
import os, re, sys, shutil, csv, datetime, json, glob
vault = os.path.abspath(sys.argv[1]); apply = "--apply" in sys.argv
if "--check" in sys.argv:  # every script/data path recorded in the ledgers still exists
    miss, n = {}, 0
    for L in glob.glob(os.path.join(vault, "Meta", "*-ledger.json")) + glob.glob(os.path.join(vault, "01-Research-Projects", "*", "*-ledger.json")):
        for e in (json.load(open(L, encoding="utf-8-sig")).get("entries") or {}).values():
            for k in ("script", "data", "source", "file", "output") if isinstance(e, dict) else ():
                for p in e.get(k) if isinstance(e.get(k), list) else [e.get(k)]:
                    if not isinstance(p, str) or "://" in p or not any(t in p for t in ("09-Code", "03-Data", "07-Code", "06-Data", "01-Research-Projects")):
                        continue
                    n += 1; p = p.split("#")[0].split("::")[0]
                    if not os.path.exists(p if os.path.isabs(p) else os.path.join(vault, p)): miss[p] = miss.get(p, 0) + 1
    print("ledger paths %d, missing %d" % (n, len(miss))); [print("  missing", k, c) for k, c in list(miss.items())[:20]]
    sys.exit(1 if miss else 0)
RENAMES = {"03-Literature": "02-Literature", "06-Data": "03-Data", "MOC": "04-MOC", "02-Areas": "05-Areas", "04-Theories": "06-Theories",
           "05-Methods": "07-Methods", "07-Code": "09-Code", "09-Writing": "10-Writing", "10-Archive": "11-Archive"}
if "--rename-dirs" in sys.argv:
    # old and new names are disjoint, so the folder renames never chain; the text pass is one regex over a dict (no sequential replace)
    todo = [(o, n) for o, n in RENAMES.items() if os.path.isdir(os.path.join(vault, o))]
    conflicts = [n for o, n in todo if os.path.exists(os.path.join(vault, n)) and (not os.path.isdir(os.path.join(vault, n)) or os.listdir(os.path.join(vault, n)))]
    rx = re.compile(r"(?<![\w-])(?:(%s)(?![\w-])|(MOC)(?=[/\\]))" % "|".join(re.escape(o) for o in RENAMES if o != "MOC"))
    rx_moc = re.compile(r"(?m)^(moc:\s*)MOC(\s*)$")
    TEXT = {".py", ".r", ".do", ".ado", ".ipynb", ".md", ".json", ".jsonl", ".yaml", ".yml", ".txt", ".qmd", ".rmd", ".sh", ".ps1", ".bat", ".csv"}
    edits = []
    for root, dirs, fs in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "_vendor", "versions", "_sources"} and not d.startswith(("_erc", ".erc", ".obsidian", ".claude", ".agents"))]
        if os.path.relpath(root, vault).replace("\\", "/").lower().startswith(("06-data/raw", "03-data/raw")): continue
        for f in fs:
            p = os.path.join(root, f); rel = os.path.relpath(p, vault).replace("\\", "/")
            if os.path.splitext(f)[1].lower() not in TEXT or rel == "Meta/log.md" or rel.startswith("Meta/layout-migration-"): continue
            if os.path.getsize(p) > 5_000_000 and not f.endswith(("-ledger.json", "-ledger.jsonl")): continue
            try: s = open(p, encoding="utf-8", newline="").read()
            except (UnicodeDecodeError, OSError): continue
            t = rx.sub(lambda m: RENAMES[m.group(1) or m.group(2)], s)
            if rel == "Meta/vault-map.md": t = rx_moc.sub(r"\g<1>04-MOC\2", t)
            if t != s: edits.append((p, s, t))
    print(json.dumps({"renames": todo, "conflicts": conflicts, "edited_files": [os.path.relpath(p, vault).replace("\\", "/") for p, _, _ in edits]}, ensure_ascii=False, indent=1))
    if "--show" in sys.argv:
        import difflib
        for p, s, t in edits:
            for l in difflib.unified_diff(s.splitlines(), t.splitlines(), lineterm="", n=0):
                if l[:1] in "+-" and l[:3] not in ("+++", "---"): print(os.path.basename(p), l[:200])
    if not apply or conflicts: sys.exit(0 if not conflicts else 3)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = os.path.join(vault, "_erc-backups", "layout-migration-" + stamp)
    for p, s, t in edits:
        b = os.path.join(bak, os.path.relpath(p, vault)); os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copy2(p, b)
        open(p, "w", encoding="utf-8", newline="").write(t)
    man = os.path.join(vault, "Meta", "layout-migration-%s.csv" % stamp); os.makedirs(os.path.join(vault, "Meta"), exist_ok=True)
    with open(man, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["old", "new"])
        for o, n in todo:
            dst = os.path.join(vault, n)
            if os.path.isdir(dst): os.rmdir(dst)  # empty, checked above
            os.rename(os.path.join(vault, o), dst); w.writerow([o, n])
    with open(os.path.join(vault, "Meta", "log.md"), "a", encoding="utf-8") as fh:
        fh.write("\n- %s 目录改名：%s；%d 个文本文件的路径引用已改写（原件备份 %s）；清单 %s\n"
                 % (datetime.date.today(), "、".join("%s->%s" % m for m in todo) or "无", len(edits), os.path.relpath(bak, vault).replace("\\", "/"), os.path.relpath(man, vault).replace("\\", "/")))
    print("APPLIED", len(todo), "folders renamed;", len(edits), "files rewritten")
    sys.exit(0)
CODE, DATA = ("07-Code", "06-Data") if os.path.isdir(os.path.join(vault, "07-Code")) or os.path.isdir(os.path.join(vault, "06-Data")) else ("09-Code", "03-Data")  # old or renamed vault
P = os.path.join(vault, "01-Research-Projects")
projects = {d for d in os.listdir(P) if os.path.isdir(os.path.join(P, d))} if os.path.isdir(P) else set()
moves, skipped = [], []
for lang in ("python", "R", "stata"):
    base = os.path.join(vault, CODE, lang)
    for d in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if d == "_shared" or not os.path.isdir(os.path.join(base, d)): continue
        if d in projects: moves.append((f"{CODE}/{lang}/{d}", f"01-Research-Projects/{d}/code/{lang}"))
        else: skipped.append(f"{CODE}/{lang}/{d}（不是项目名，未动）")
base = os.path.join(vault, DATA, "processed")
for d in sorted(os.listdir(base)) if os.path.isdir(base) else []:
    if d == "_shared" or not os.path.isdir(os.path.join(base, d)): continue
    if d in projects: moves.append((f"{DATA}/processed/{d}", f"01-Research-Projects/{d}/data"))
    else: skipped.append(f"{DATA}/processed/{d}（不是项目名，未动）")
for a in sys.argv:
    if a.startswith("--map="):
        o, n = a[6:].split("=", 1); moves.append((o, n)); skipped[:] = [s for s in skipped if not s.startswith(o + "（")]
files, conflicts = [], []
for o, n in moves:
    if os.path.isfile(os.path.join(vault, o)):
        dst = os.path.join(vault, n); (conflicts if os.path.exists(dst) else files).append((os.path.join(vault, o), dst)); continue
    for root, _, fs in os.walk(os.path.join(vault, o)):
        for f in fs:
            src = os.path.join(root, f); dst = os.path.join(vault, n, os.path.relpath(src, os.path.join(vault, o)))
            (conflicts if os.path.exists(dst) else files).append((src, dst))
SEP = r"(?:\\\\|\\|/)"
rules = [(re.compile(r"(?<![\w-])" + SEP.join(re.escape(x) for x in o.split("/")) + r"(?![\w-])"), o, n) for o, n in moves]
def sub(m, n):
    g = m.group(0); sep = "\\\\" if "\\\\" in g else "\\" if "\\" in g else "/"
    return n.replace("/", sep)
TEXT = {".py", ".r", ".do", ".ado", ".ipynb", ".md", ".json", ".jsonl", ".yaml", ".yml", ".txt", ".qmd", ".rmd", ".sh", ".ps1", ".bat"}
SKIP = {".git", "node_modules", "_vendor", "versions"}
edits = []
moved_roots = [os.path.normcase(os.path.join(vault, o)) + os.sep for o, n in moves if o.startswith(CODE)]
for root, dirs, fs in os.walk(vault):
    dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(("_erc", ".erc", ".obsidian", ".claude", ".agents"))]
    if os.path.relpath(root, vault).replace("\\", "/").startswith(DATA + "/raw"): continue
    for f in fs:
        if os.path.splitext(f)[1].lower() not in TEXT: continue
        p = os.path.join(root, f); rel = os.path.relpath(p, vault).replace("\\", "/")
        if rel == "Meta/log.md" or rel.startswith("Meta/layout-migration-") or (os.path.getsize(p) > 5_000_000 and not f.endswith(("-ledger.json", "-ledger.jsonl"))): continue
        try: s = open(p, encoding="utf-8", newline="").read()
        except (UnicodeDecodeError, OSError): continue
        t = s
        for rx, o, n in rules: t = rx.sub(lambda m, n=n: sub(m, n), t)
        if any(os.path.normcase(p).startswith(r) for r in moved_roots) and "__file__" in t:
            t = re.sub(r'(["\'])\.\./\.\./\.\.\1', r'\1../../../..\1', t)
            t = t.replace("parents[3]", "parents[4]")
        if t != s: edits.append((p, s, t))
print(json.dumps({"moves": moves, "skipped": skipped, "files": len(files), "conflicts": [os.path.relpath(d, vault) for _, d in conflicts][:20],
                  "edited_files": [os.path.relpath(p, vault) for p, _, _ in edits]}, ensure_ascii=False, indent=1))
if "--show" in sys.argv:
    import difflib
    for p, s, t in edits:
        for l in difflib.unified_diff(s.splitlines(), t.splitlines(), lineterm="", n=0):
            if l[:1] in "+-" and l[:3] not in ("+++", "---"): print(os.path.basename(p), l[:200])
if not apply or conflicts: sys.exit(0 if not conflicts else 3)
stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
bak = os.path.join(vault, "_erc-backups", "layout-migration-" + stamp)
for p, s, t in edits:
    b = os.path.join(bak, os.path.relpath(p, vault)); os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copy2(p, b)
    open(p, "w", encoding="utf-8", newline="").write(t)
man = os.path.join(vault, "Meta", "layout-migration-%s.csv" % stamp)
with open(man, "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh); w.writerow(["old", "new"])
    for src, dst in files:
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.move(src, dst)
        w.writerow([os.path.relpath(src, vault).replace("\\", "/"), os.path.relpath(dst, vault).replace("\\", "/")])
for o, _ in [m for m in moves if os.path.isdir(os.path.join(vault, m[0]))]:
    for root, dirs, fs in sorted(os.walk(os.path.join(vault, o)), key=lambda x: -len(x[0])):
        if os.path.isdir(root) and not os.listdir(root): os.rmdir(root)
with open(os.path.join(vault, "Meta", "log.md"), "a", encoding="utf-8") as fh:
    fh.write("\n- %s 布局迁移：%d 个文件从 07-Code/<lang>/<项目>/、06-Data/processed/<项目>/ 移入项目文件夹 code/、data/；%d 个文本文件的路径引用已改写（原件备份 %s）；移动清单 %s\n"
             % (datetime.date.today(), len(files), len(edits), os.path.relpath(bak, vault).replace("\\", "/"), os.path.relpath(man, vault).replace("\\", "/")))
print("APPLIED", len(files), "files moved;", len(edits), "files rewritten")
