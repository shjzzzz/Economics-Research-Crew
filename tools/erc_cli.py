#!/usr/bin/env python3
"""Cross-platform adaptive installer, checker and syncer for Economics Research Crew.

Supports macOS, Windows 11 and Linux using Python standard library only.
Auto-detects OS (adapting hook commands to `python3` on macOS/Linux and `py -3` (fallback `python`) on Windows)
and installed AI CLIs (`claude`, `agy`, `codex`). --update replaces unedited ERC files in place
(overwritten in place, no backup copies) and never leaves .new/.bak files beside them.

Usage:
  python3 tools/erc_cli.py install --vault PATH [--platform auto|claude|agy|codex|all]
                                   [--with-hooks] [--with-extras] [--update] [--dry-run]
                                   [--keep-edited]
  python3 tools/erc_cli.py update-all --root DIR [--dry-run]
  python3 tools/erc_cli.py test --vault PATH
  python3 tools/erc_cli.py sync --vault PATH [--check]
  python3 tools/erc_cli.py check-ars [--out FILE] [--json] [--mock JSON]
  python3 tools/erc_cli.py check-upstreams [--repo NAME] [--out FILE] [--json] [--mock JSON]
"""
import argparse
import io
import contextlib
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_ROOT = os.path.dirname(HERE)
PAYLOAD = os.path.join(PKG_ROOT, "payload")
sys.path.insert(0, HERE)
import build_platform as bp  # noqa: E402
import merge_hooks as mh  # noqa: E402

with open(os.path.join(HERE, "manifest.json"), encoding="utf-8-sig") as _mf:
    MANIFEST = json.load(_mf)

AGENTS = MANIFEST["agents"]
SKILLS = MANIFEST["skills"]
META_REQUIRED = MANIFEST["meta_required"]
RESEARCH_DIRS = MANIFEST["research_dirs"]
REQUIRED_DIRS = MANIFEST["required_dirs"]
LEGACY_DIRS = MANIFEST.get("legacy_dirs", {})
CLAUDE_REQUIRED = MANIFEST["claude_required"]
AGENTS_REQUIRED = MANIFEST["agents_required"]
HOOKS_CLAUDE = MANIFEST["hooks_claude"]
HOOKS_AGY = MANIFEST["hooks_agy"]
STATE_FILE = ".erc-installed.json"
USER_OWNED = MANIFEST["user_owned"]
LOCAL_HEAD = "## 本地补充（升级时自动保留）"
MAP_RE = re.compile(r"<!-- ERC:MAP:BEGIN.*?<!-- ERC:MAP:END -->|<!-- ERC:DOMAIN:BEGIN.*?<!-- ERC:DOMAIN:END -->", re.S)  # vault-owned blocks


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_os_label(override=None):
    if override:
        return override
    s = platform.system().lower()
    if s == "darwin":
        return "macos"
    if s == "windows":
        return "windows"
    return s or "unix"


def resolve_python_cmd(os_label, explicit=None):
    if explicit:
        return explicit
    if os_label == "windows":
        return bp.windows_python_cmd()
    return "python3" if shutil.which("python3") else "python"


def load_state(vault):
    """Fingerprints of what the installer last wrote (.erc-installed.json)."""
    p = os.path.join(vault, *STATE_FILE.split("/"))
    try:
        with open(p, encoding="utf-8-sig") as fh:
            st = json.load(fh)
    except (OSError, ValueError):
        st = {}
    st.setdefault("files", {})
    return st


def save_state(vault, st):
    p = os.path.join(vault, *STATE_FILE.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(st, fh, ensure_ascii=False, indent=1, sort_keys=True)


def copy_payload(src_dir, dst_dir, ctx):
    """Copy new files. With --update, a file that differs from the release is:
    user-owned ledger -> left alone; program file (.claude/.agents) or unedited since the last
    install -> replaced in place (no backup copy); edited spec/template -> kept and listed.
    With --keep-edited, edited program files are kept and listed too. Nothing is left beside the original."""
    if not os.path.isdir(src_dir):
        return
    vault, st = ctx["vault"], ctx["state"]["files"]
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in sorted(dirs) if d != "__pycache__"]
        for f in sorted(files):
            s = os.path.join(root, f)
            d = os.path.join(dst_dir, os.path.relpath(s, src_dir))
            rel = os.path.relpath(d, vault).replace("\\", "/")
            new = sha256_file(s)
            if os.path.exists(d):
                cur = sha256_file(d)
                if cur == new:
                    ctx["seen"][rel] = new
                elif not ctx["update"]:
                    print("  跳过(已存在): %s" % rel)
                elif any(rel == u or (u.endswith("/") and rel.startswith(u)) for u in USER_OWNED):
                    pass  # researcher's ledger: never touched by upgrades
                elif st.get(rel) == cur or (rel.startswith((".claude/", ".agents/")) and not ctx["keep_edited"]):
                    if not ctx["dry_run"]:
                        shutil.copyfile(s, d)
                    ctx["seen"][rel] = new
                    ctx["replaced"].append(rel)
                else:
                    ctx["incoming"].append(rel)  # 你改过，未覆盖
                continue
            if not ctx["dry_run"]:
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.copyfile(s, d)
            ctx["seen"][rel] = new
    if not ctx["dry_run"]:  # record now: if a later step fails, our own files must not look researcher-edited next time
        st.update(ctx["seen"])
        save_state(vault, ctx["state"])


def merge_claude_md(cur, tpl_body, base, no_keep=False):
    """New template + the lines of the current CLAUDE.local.md found in neither the new template nor the
    template it was installed from (base), appended under LOCAL_HEAD. Keeps the vault's map and research domain."""
    def lines(t):
        return [l.rstrip() for l in MAP_RE.sub("", t or "").split("\n")]
    known = set(lines(tpl_body)) | set(lines(base)) | {LOCAL_HEAD}
    keep = []
    for l in lines(cur):
        if l.strip() and l not in known and l not in keep:
            keep.append(l)
    body = bp._with_map(tpl_body.rstrip(), bp._map_body(cur))
    body = bp._with_block(body, bp._block_body(cur, bp.DOMAIN_BEGIN, bp.DOMAIN_END), bp.DOMAIN_BEGIN, bp.DOMAIN_END)
    if keep and not no_keep:
        body += "\n\n" + LOCAL_HEAD + "\n" + "\n".join(keep)
    return body + "\n", len(keep), keep


def prune_retired(vault, dry_run=False):
    """Remove program files (.claude/.agents) that an earlier release installed and this one no longer ships.
    Only a file still identical to its install fingerprint is removed; an edited one is kept and returned second."""
    state = load_state(vault)
    if os.path.isdir(os.path.join(vault, "_vendor", "My-Brain-Is-Full-Crew")):
        return [], []  # -WithUpstream files are fingerprinted too, but are not in this payload
    roots = [os.path.join(PAYLOAD, ".claude"), os.path.join(PKG_ROOT, "payload-extras")]
    gone = [r for r in sorted(state["files"])
            if r.startswith((".claude/", ".agents/")) and ".." not in r.split("/")
            and not any(os.path.isfile(os.path.join(d, *r.split("/")[1:])) for d in roots)]
    if any(r.startswith(".agents/") for r in gone):  # some .agents files are generated, not copied
        stage = tempfile.mkdtemp(prefix="erc-platform-")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                bp.build(PAYLOAD, stage, {"agy", "codex", "gemini"}, "python")
            gone = [r for r in gone if not os.path.isfile(os.path.join(stage, *r.split("/")))]
        finally:
            shutil.rmtree(stage, ignore_errors=True)
    removed, kept = [], []
    for r in gone:
        p = os.path.join(vault, *r.split("/"))
        if os.path.isfile(p):
            if sha256_file(p) != state["files"][r].lower():
                kept.append(r)
                continue
            removed.append(r)
            if not dry_run:
                os.remove(p)
                d = os.path.dirname(p)
                while os.path.dirname(d) != vault and not os.listdir(d):
                    os.rmdir(d)
                    d = os.path.dirname(d)
        if not dry_run:
            del state["files"][r]
    if gone and not dry_run:
        save_state(vault, state)
    return removed, kept


IGNORE_BEGIN, IGNORE_END = "# ERC:BEGIN 旧文件不进全文搜索（rg / Claude Code Grep）；直接给路径仍可读", "# ERC:END"
IGNORE_RULES = """/11-Archive/
/_erc-tmp*/
/_erc-trash/
/_erc-backups/
/01-Research-Projects/*/paper/versions/
/01-Research-Projects/*/tmp/
/01-Research-Projects/**/_archive/
/01-Research-Projects/**/archive/
/01-Research-Projects/**/legacy/
/01-Research-Projects/**/_legacy/
/01-Research-Projects/**/bak/
/01-Research-Projects/**/bak_*/"""


def write_ignore(vault):
    """Add or refresh the ERC block of <vault>/.ignore; the researcher's own lines stay. True when the file changed."""
    p = os.path.join(vault, ".ignore")
    cur = ""
    if os.path.isfile(p):
        with open(p, encoding="utf-8-sig") as fh:
            cur = fh.read()
    block = IGNORE_BEGIN + "\n" + IGNORE_RULES + "\n" + IGNORE_END
    pat = re.compile(r"(?ms)^# ERC:BEGIN.*?^# ERC:END[^\n]*")
    new = pat.sub(lambda _m: block, cur, count=1) if pat.search(cur) else (cur.rstrip() + "\n\n" + block + "\n").lstrip()
    if new == cur:
        return False
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(new)
    return True


def cmd_ignore(a):
    write_ignore(os.path.abspath(os.path.expanduser(a.vault)))
    return 0


def cmd_prune(a):
    removed, kept = prune_retired(os.path.abspath(os.path.expanduser(a.vault)), a.dry_run)
    if removed:
        print("%s %d 个新版已撤下的文件：%s" % ("将清理" if a.dry_run else "已清理", len(removed), "、".join(removed)))
    if kept:
        print("新版已撤下、但你改过所以保留：%s" % "、".join(kept))
    return 0


STAGES = None  # update-all sets a dict: the generated tree depends only on (platforms, python command), so vaults share it


def cmd_install(a):
    vault = os.path.abspath(os.path.expanduser(a.vault))
    if not os.path.isdir(vault):
        sys.exit("知识库目录不存在：%s" % vault)
    proj_name = " ".join((a.name or os.path.basename(vault.rstrip("/\\")) or "Research").split())
    if not os.path.isdir(PAYLOAD):
        sys.exit("未找到 payload 目录：%s" % PAYLOAD)

    os_label = detect_os_label(a.target_os)
    py_cmd = resolve_python_cmd(os_label, a.python_cmd)
    detected = [c for c in ("claude", "agy", "codex", "gemini") if shutil.which(c)]
    if a.platform == "auto":
        platforms = detected if detected else ["claude"]
    elif a.platform == "all":
        platforms = ["claude", "agy", "codex", "gemini"]
    else:
        platforms = [a.platform]
    do_claude = "claude" in platforms
    do_agents = any(p in platforms for p in ("agy", "codex", "gemini"))
    print("系统：%s（hook python=%s）；平台：%s（--platform %s；本机检测到：%s）" % (
        os_label, py_cmd, ", ".join(platforms), a.platform, ", ".join(detected) or "无"))

    ctx = {"vault": vault, "update": a.update, "dry_run": a.dry_run, "keep_edited": a.keep_edited,
           "state": load_state(vault), "seen": {}, "replaced": [], "incoming": []}
    notes = []

    # 2. Core payload
    claude_dir = os.path.join(vault, ".claude")
    if do_claude:
        copy_payload(os.path.join(PAYLOAD, ".claude"), claude_dir, ctx)
    copy_payload(os.path.join(PAYLOAD, "Meta"), os.path.join(vault, "Meta"), ctx)
    copy_payload(os.path.join(PAYLOAD, "Templates"), os.path.join(vault, "Templates"), ctx)

    # 3. agy / Codex generated files
    stale = False
    if do_agents:
        agent_plats = {p for p in platforms if p != "claude"}
        key = (tuple(sorted(agent_plats)), py_cmd)
        stage = (STAGES or {}).get(key) or tempfile.mkdtemp(prefix="erc-platform-")
        try:
            if key not in (STAGES or {}):
                bp.build(PAYLOAD, stage, agent_plats, py_cmd)
                if STAGES is not None:
                    STAGES[key] = stage
            copy_payload(os.path.join(stage, ".agents"), os.path.join(vault, ".agents"), ctx)
            if not a.dry_run:
                if ("agy" in platforms) or ("codex" in platforms):
                    agents_md = os.path.join(vault, "AGENTS.md")
                    res = bp.merge_agents_md(agents_md, os.path.join(stage, "AGENTS.erc.md"), a.update)
                    stale = res == "stale"
                    if res == "updated":
                        notes.append("AGENTS.md 的 ERC 区块已更新（区块外内容不动）")
                if "gemini" in platforms:
                    gemini_md = os.path.join(vault, "GEMINI.md")
                    res = bp.merge_agents_md(gemini_md, os.path.join(stage, "AGENTS.erc.md"), a.update)
                    stale = stale or res == "stale"
                    if res == "updated":
                        notes.append("GEMINI.md 的 ERC 区块已更新（区块外内容不动）")
            if a.with_hooks and "agy" in platforms and not a.dry_run:
                agy_hooks = os.path.join(vault, ".agents", "hooks.json")
                os.makedirs(os.path.dirname(agy_hooks), exist_ok=True)
                bp.merge_agy_hooks(agy_hooks, os.path.join(stage, "hooks.erc.json"))
        finally:
            if stage not in (STAGES or {}).values():
                shutil.rmtree(stage, ignore_errors=True)

    # 4. Optional extras
    if a.with_extras:
        extras = os.path.join(PKG_ROOT, "payload-extras")
        if not os.path.isdir(extras):
            sys.exit("--with-extras 需要 payload-extras 目录。")
        if do_claude:
            copy_payload(os.path.join(extras, "skills"), os.path.join(claude_dir, "skills"), ctx)
            copy_payload(os.path.join(extras, "agents"), os.path.join(claude_dir, "agents"), ctx)
        if do_agents:
            copy_payload(os.path.join(extras, "skills"), os.path.join(vault, ".agents", "skills"), ctx)
            copy_payload(os.path.join(extras, "agents"), os.path.join(vault, ".agents", "agents"), ctx)
        copy_payload(os.path.join(extras, "extras"), os.path.join(vault, "Meta", "extras"), ctx)

    # 5. Claude hooks
    if a.with_hooks and do_claude and not a.dry_run:
        rc = mh.main(os.path.join(claude_dir, "settings.json"),
                     os.path.join(PAYLOAD, ".claude", "settings.hooks.json"), py_cmd)
        if rc != 0:
            sys.exit(rc)

    # 6. ERC's Claude rules go to the vault root CLAUDE.local.md (auto-loaded by Claude Code);
    #    the root CLAUDE.md belongs to the researcher: never created, never rewritten (except the -Update migration)
    import_line = "@.claude/ECONOMICS-RESEARCH.md"
    root_claude = os.path.join(vault, "CLAUDE.md")
    root_local = os.path.join(vault, "CLAUDE.local.md")
    tpl_path = os.path.join(PAYLOAD, "CLAUDE.template.md")
    title_re = r"(?m)^# (.+) Research Workspace\s*$"
    if do_claude and not a.dry_run:
        tpl_raw = bp.rd(tpl_path).rstrip()
        if not os.path.exists(root_local):
            # legacy vault: -Update and the root CLAUDE.md was generated by ERC (ERC:MAP marker or the import line)
            legacy = None
            if a.update and os.path.exists(root_claude):
                lc = bp.rd(root_claude)
                if "ERC:MAP:BEGIN" in lc or import_line in lc:
                    legacy = lc
            nm = proj_name
            if legacy and not a.name:
                mt = re.search(title_re, legacy)
                if mt:
                    nm = mt.group(1)
            tpl_body = tpl_raw.replace("{{PROJECT_NAME}}", nm)
            if legacy:
                merged, _kept, keep_lines = merge_claude_md(legacy, tpl_body, ctx["state"].get("claude_base"), True)
                bp.wr(root_local, merged)
                if keep_lines:
                    bp.wr(root_claude, "\n".join(keep_lines) + "\n")
                    notes.append("ERC 规则已迁到 CLAUDE.local.md；原 CLAUDE.md 只留下 %d 行你自己的内容" % len(keep_lines))
                else:
                    os.remove(root_claude)
                    notes.append("ERC 规则已迁到 CLAUDE.local.md；原 CLAUDE.md 没有你自己的内容，已删除（可用 /init 另建）")
            else:
                body = tpl_body if import_line in tpl_body else (tpl_body + "\n\n" + import_line)
                bp.wr(root_local, body + "\n")
            ctx["state"]["claude_base"] = tpl_body
        else:
            cur = bp.rd(root_local)
            if a.update:
                tpl_body = tpl_raw.replace("{{PROJECT_NAME}}", proj_name)
                if not a.name:  # keep the name already in the title
                    mt = re.search(title_re, cur)
                    if mt:
                        tpl_body = tpl_raw.replace("{{PROJECT_NAME}}", mt.group(1))
                if MAP_RE.sub("MAP", cur).rstrip() != MAP_RE.sub("MAP", tpl_body).rstrip():
                    base = ctx["state"].get("claude_base")
                    merged, kept, _keep = merge_claude_md(cur, tpl_body, base)
                    if merged != cur:
                        cur = merged
                        bp.wr(root_local, cur)
                        notes.append("CLAUDE.local.md 已换成新模板，%d 行本地内容保留在“%s”一节%s" % (
                        kept, LOCAL_HEAD[3:], "" if base or not kept else "；首次合并没有旧模板基线，请检查该节是否混入旧模板的行"))
                ctx["state"]["claude_base"] = tpl_body
            if import_line not in cur:
                bp.wr(root_local, cur.rstrip() + "\n\n" + import_line + "\n")

    # 7. Research directories
    if not a.dry_run:
        legacy = []
        for d in RESEARCH_DIRS:
            top = d.split("/")[0]
            old = LEGACY_DIRS.get(top)
            if old and os.path.isdir(os.path.join(vault, old)) and not os.path.isdir(os.path.join(vault, top)):
                if old not in legacy:
                    legacy.append(old)
                continue
            os.makedirs(os.path.join(vault, *d.split("/")), exist_ok=True)
        if legacy:
            notes.append("发现旧版目录 %s，未新建对应的新目录。迁移（先看再执行）：python tools/migrate_layout.py <库路径> --rename-dirs，确认后加 --apply" % "、".join(legacy))

    # 8. Keep old files out of full-text search, then refresh maps
    if not a.dry_run:
        write_ignore(vault)
        lint_py = os.path.join(vault, ".claude", "scripts", "wiki_lint.py")
        if not os.path.isfile(lint_py):
            lint_py = os.path.join(vault, ".agents", "scripts", "wiki_lint.py")
        if os.path.isfile(lint_py):
            subprocess.run([sys.executable, lint_py, "map", "--vault", vault], check=False)

    # 9. CLAUDE.local.md is final now: carry the vault's own rules into the AGENTS.md / GEMINI.md block
    if do_agents and not a.dry_run and not stale and os.path.exists(root_local) and os.path.exists(os.path.join(vault, "AGENTS.md")):
        try:
            bp.sync_vault(vault, False)
        except SystemExit as e:
            notes.append("AGENTS.md / GEMINI.md 未同步本地规则：%s" % e)

    if not a.dry_run:
        ctx["state"]["files"].update(ctx["seen"])
        save_state(vault, ctx["state"])
    if a.update:
        cmd_prune(a)
    for n in notes:
        print(n)
    if ctx["replaced"]:
        print("已就地更新 %d 个文件（未留备份）" % len(ctx["replaced"]))
    if ctx["incoming"]:
        print("以下文件你改过，未覆盖；新版见 ERC 仓库 payload，比对后自行采用：")
        for p in ctx["incoming"]:
            print("  " + p)
    print("完成。%s" % ("（dry-run，未写入文件）" if a.dry_run else ""))
    return 0


def cmd_update_all(a):
    """install --update on every direct subdirectory of --root that ERC was installed into; a failure never stops the rest."""
    root = os.path.abspath(os.path.expanduser(a.root))
    if not os.path.isdir(root):
        sys.exit("目录不存在：%s" % root)
    vaults = [v for v in (os.path.join(root, n) for n in sorted(os.listdir(root))) if os.path.isfile(os.path.join(v, STATE_FILE))]
    failed = []
    global STAGES
    STAGES = {}
    try:
        for v in vaults:
            print("\n== %s" % v, flush=True)
            try:
                rc = main(["install", "--vault", v, "--platform", "auto", "--with-hooks", "--update", "--keep-edited"]
                          + (["--dry-run"] if a.dry_run else []))
            except (Exception, SystemExit) as e:
                rc = e
            if rc != 0:
                print("  失败：%s" % rc)
                failed.append(v)
    finally:
        for stage in STAGES.values():
            shutil.rmtree(stage, ignore_errors=True)
        STAGES = None
    print("\n共 %d 个库，失败 %d 个%s" % (len(vaults), len(failed), "：" + "、".join(failed) if failed else ""))
    return 1 if failed else 0


def parse_frontmatter_simple(path):
    txt = bp.rd(path)
    m = re.match(r"^---\n(.*?)\n---", txt, re.S)
    if not m:
        return None
    out = {}
    for ln in m.group(1).splitlines():
        kv = re.match(r"^([\w-]+):\s*(.*)$", ln)
        if kv:
            out[kv.group(1)] = kv.group(2).strip().strip('"')
    return out


def cmd_test(a):
    vault = os.path.abspath(os.path.expanduser(a.vault))
    errors = []
    valid_access = {"raw", "redacted", "verified_only"}
    valid_task = {"open-ended", "outcome-gradable"}

    def req_files(paths):
        for rel in paths:
            if not os.path.exists(os.path.join(vault, *rel.split("/"))):
                errors.append("缺少文件: " + rel)

    def check_defs(root):
        for ag in AGENTS:
            p = os.path.join(vault, root, "agents", ag + ".md")
            if not os.path.isfile(p):
                errors.append("缺少 agent: %s/agents/%s.md" % (root, ag))
                continue
            fm = parse_frontmatter_simple(p)
            if not fm or fm.get("name") != ag or not fm.get("description"):
                errors.append("agent frontmatter 无效: %s/agents/%s.md" % (root, ag))
            if fm and fm.get("task_type") not in valid_task:
                errors.append("agent 缺少或无效的 task_type: %s/agents/%s.md" % (root, ag))
        for sk in SKILLS:
            p = os.path.join(vault, root, "skills", sk, "SKILL.md")
            if not os.path.isfile(p):
                errors.append("缺少 skill: %s/skills/%s" % (root, sk))
                continue
            fm = parse_frontmatter_simple(p)
            if not fm or fm.get("name") != sk or not fm.get("description"):
                errors.append("skill frontmatter 无效: %s/skills/%s" % (root, sk))
            if fm and (fm.get("data_access_level") not in valid_access or fm.get("task_type") not in valid_task):
                errors.append("skill 缺少或无效的 data_access_level/task_type: %s/skills/%s" % (root, sk))

    has_claude = (os.path.isdir(os.path.join(vault, ".claude", "skills")) or os.path.isfile(os.path.join(vault, "CLAUDE.local.md"))
                  or os.path.isfile(os.path.join(vault, "CLAUDE.md")))
    has_agents = (os.path.isdir(os.path.join(vault, ".agents", "skills")) or os.path.isfile(os.path.join(vault, "AGENTS.md"))
                  or os.path.isfile(os.path.join(vault, "GEMINI.md")))
    if not (has_claude or has_agents):
        errors.append("未发现任何平台的安装（.claude/ 或 .agents/）")

    req_files(META_REQUIRED)
    for d in REQUIRED_DIRS:
        if not os.path.isdir(os.path.join(vault, *d.split("/"))):
            if os.path.isdir(os.path.join(vault, LEGACY_DIRS.get(d.split("/")[0], "\0"))):
                print("  旧版目录 %s 尚未迁移（migrate_layout.py --rename-dirs），跳过检查: %s" % (LEGACY_DIRS[d.split("/")[0]], d))
            else:
                errors.append("缺少目录: " + d)

    if has_claude:
        check_defs(".claude")
        req_files(CLAUDE_REQUIRED)
        imp = "@.claude/ECONOMICS-RESEARCH.md"
        if not any(os.path.isfile(os.path.join(vault, f)) and imp in bp.rd(os.path.join(vault, f))
                   for f in ("CLAUDE.local.md", "CLAUDE.md")):
            errors.append("根 CLAUDE.local.md（或旧版 CLAUDE.md）未 import ECONOMICS-RESEARCH.md")
        sj = os.path.join(vault, ".claude", "settings.json")
        if os.path.isfile(sj):
            st = bp.rd(sj)
            for h in HOOKS_CLAUDE:
                if h in st and not os.path.isfile(os.path.join(vault, ".claude", "hooks", h)):
                    errors.append("settings.json 引用了 hook 但文件缺失: " + h)
        claude_bin = shutil.which("claude")
        if claude_bin and os.path.isdir(os.path.join(vault, ".claude")):
            r = subprocess.run([claude_bin, "plugin", "validate", os.path.join(vault, ".claude")],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode != 0:
                errors.append("claude plugin validate 未通过: " + (r.stdout + r.stderr).strip()[:300])

    if has_agents:
        check_defs(".agents")
        req_files(AGENTS_REQUIRED)
        am = os.path.join(vault, "AGENTS.md")
        gm = os.path.join(vault, "GEMINI.md")
        if not os.path.isfile(am) and not os.path.isfile(gm):
            errors.append("缺少根 AGENTS.md 或 GEMINI.md")
        for rf in (am, gm):
            if os.path.isfile(rf):
                sz = os.path.getsize(rf)
                if "ERC:BEGIN" not in bp.rd(rf):
                    errors.append("%s 中没有 Economics Research Crew 区块" % os.path.basename(rf))
                if sz > bp.AGENTS_MD_LIMIT:
                    errors.append("%s 为 %d 字节，超过上限 %d" % (os.path.basename(rf), sz, bp.AGENTS_MD_LIMIT))
        hj = os.path.join(vault, ".agents", "hooks.json")
        if os.path.isfile(hj):
            ht = bp.rd(hj)
            try:
                json.loads(ht)
            except ValueError:
                errors.append(".agents/hooks.json 不是有效 JSON")
            for h in HOOKS_AGY:
                if h in ht and not os.path.isfile(os.path.join(vault, ".agents", "hooks", h)):
                    errors.append("hooks.json 引用了 hook 但文件缺失: " + h)

    if errors:
        for e in errors:
            print(" x " + e)
        return 1
    where = ([] if not has_claude else ["Claude Code(.claude)"]) + ([] if not has_agents else ["Antigravity/Codex/Gemini(.agents + AGENTS.md/GEMINI.md)"])
    print("结构检查通过（%d agents, %d skills；平台：%s）。" % (len(AGENTS), len(SKILLS), "、".join(where)))
    return 0


def cmd_sync(a):
    vault = os.path.abspath(os.path.expanduser(a.vault))
    bp.sync_vault(vault, a.check)
    return 0


def cmd_check_ars(a):
    import check_ars_updates as cau
    argv = ["check"]
    if a.out:
        argv += ["--out", a.out]
    if a.json:
        argv += ["--json"]
    if a.mock:
        argv += ["--mock", a.mock]
    return cau.main(argv)


def cmd_check_upstreams(a):
    import check_upstreams as cu
    argv = ["check"]
    if a.repo:
        argv += ["--repo", a.repo]
    if a.out:
        argv += ["--out", a.out]
    if a.json:
        argv += ["--json"]
    if a.mock:
        argv += ["--mock", a.mock]
    return cu.main(argv)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("install")
    pi.add_argument("--vault", required=True)
    pi.add_argument("--name", default="", help="project name for the CLAUDE.local.md title (default: vault folder name)")
    pi.add_argument("--platform", default="auto", choices=["auto", "claude", "agy", "codex", "gemini", "all"])
    pi.add_argument("--with-hooks", action="store_true")
    pi.add_argument("--with-extras", action="store_true")
    pi.add_argument("--update", action="store_true")
    pi.add_argument("--keep-edited", action="store_true", help="with --update: keep .claude/.agents files edited since the last install")
    pi.add_argument("--dry-run", action="store_true")
    pi.add_argument("--target-os", choices=["macos", "windows", "linux"], help="Override OS detection (for testing)")
    pi.add_argument("--python-cmd", help="Override hook python command (e.g. python3, python or 'py -3')")
    pi.set_defaults(f=cmd_install)

    pa = sub.add_parser("update-all")
    pa.add_argument("--root", required=True, help="folder whose direct subfolders are vaults")
    pa.add_argument("--dry-run", action="store_true")
    pa.set_defaults(f=cmd_update_all)

    pr = sub.add_parser("prune", help="remove unedited program files this release no longer ships")
    pr.add_argument("--vault", required=True)
    pr.add_argument("--dry-run", action="store_true")
    pr.set_defaults(f=cmd_prune)

    pg = sub.add_parser("ignore", help="write the ERC block of the vault's .ignore")
    pg.add_argument("--vault", required=True)
    pg.set_defaults(f=cmd_ignore)

    pt = sub.add_parser("test")
    pt.add_argument("--vault", required=True)
    pt.set_defaults(f=cmd_test)

    ps = sub.add_parser("sync")
    ps.add_argument("--vault", required=True)
    ps.add_argument("--check", action="store_true")
    ps.set_defaults(f=cmd_sync)

    pa = sub.add_parser("check-ars")
    pa.add_argument("--out")
    pa.add_argument("--json", action="store_true")
    pa.add_argument("--mock")
    pa.set_defaults(f=cmd_check_ars)

    pu = sub.add_parser("check-upstreams")
    pu.add_argument("--repo")
    pu.add_argument("--out")
    pu.add_argument("--json", action="store_true")
    pu.add_argument("--mock")
    pu.set_defaults(f=cmd_check_upstreams)

    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    sys.exit(main())
