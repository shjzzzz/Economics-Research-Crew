#!/usr/bin/env python3
"""Mechanical repo checks. Usage: repo_lint.py [repo] | repo_lint.py --selftest"""
import json, os, re, subprocess, sys, tempfile

BOM = b"\xef\xbb\xbf"
COUNT_RE = re.compile(r"(?<!第三方)(?<!第三方 )(\d+)\s*个(?:必装)?\s*(Skill|Agent|Hook)s?")


def bom(files):
    return [f"missing UTF-8 BOM: {p}" for p, b in files.items() if p.endswith(".ps1") and not b.startswith(BOM)]


def eol(lines):
    """lines: git ls-files --eol output; flag index CRLF/mixed in .sh/.py/.ps1."""
    out = []
    for ln in lines:
        info, _, p = ln.partition("	")
        if p.endswith((".sh", ".py", ".ps1")) and info.split() and info.split()[0] in ("i/crlf", "i/mixed"):
            out.append(f"index line ending {info.split()[0]}: {p}")
    return out


def bare_cr(files):
    cr, lf = bytes([13]), bytes([10])
    return [f"bare CR (not part of CRLF) in {p}" for p, b in files.items() if b.replace(cr + lf, b'').count(cr)]


def banned(paths):
    out = []
    for p in paths:
        if p.startswith(("_erc-backups/", "tasks/")) or (p.startswith("payload-extras/") and p != "payload-extras/README.md"):
            out.append(f"tracked path not allowed: {p}")
    return out


def manifest(root, man):
    out = []
    pc = os.path.join(root, "payload", ".claude")

    def cmp(label, want, d, pick):
        have = {pick(n) for n in os.listdir(os.path.join(pc, d)) if pick(n)} if os.path.isdir(os.path.join(pc, d)) else set()
        for n in sorted(set(want) - have):
            out.append(f"manifest {label} missing on disk: {n}")
        for n in sorted(have - set(want)):
            out.append(f"{label} on disk not in manifest: {n}")

    cmp("skill", man["skills"], "skills", lambda n: n if os.path.isdir(os.path.join(pc, "skills", n)) else None)
    cmp("agent", man["agents"], "agents", lambda n: n[:-3] if n.endswith(".md") else None)
    cmp("hook", man["hooks_claude"], "hooks", lambda n: n if n.endswith(".py") else None)
    return out


def stray(root):
    """Editing leftovers under payload/ would be installed into every vault (tracked by git or not)."""
    return [f"stray file in payload: {os.path.relpath(os.path.join(d, n), root)}"
            for d, _, ns in os.walk(os.path.join(root, "payload")) for n in ns
            if n.endswith((".b64", ".bak", ".new", ".orig", ".tmp", "~"))]


def counts(name, text, man):
    want = {"Skill": len(man["skills"]), "Agent": len(man["agents"]), "Hook": len(man["hooks_claude"])}
    return [f"{name}: '{m.group(0)}' but manifest has {want[m.group(2)]}"
            for m in COUNT_RE.finditer(text) if int(m.group(1)) != want[m.group(2)]]


def run(root):
    try:
        r = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        print("repo_lint: not a git checkout, skipped")
        return 0
    paths = [p for p in r.stdout.decode("utf-8").split("\0") if p]
    files = {}
    for p in paths:
        if p.endswith((".sh", ".py", ".ps1")):
            with open(os.path.join(root, p), "rb") as f:
                files[p] = f.read()
    with open(os.path.join(root, "tools", "manifest.json"), encoding="utf-8") as f:
        man = json.load(f)
    v = bom(files) + bare_cr(files) + banned(paths) + manifest(root, man) + stray(root) + eol(subprocess.run(["git", "ls-files", "--eol"], cwd=root, capture_output=True, text=True, encoding="utf-8").stdout.splitlines())
    for d in ("README.md", "docs/USAGE.md"):
        with open(os.path.join(root, d), encoding="utf-8") as f:
            v += counts(d, f.read(), man)
    for line in v:
        print(line)
    return 1 if v else 0


def selftest():
    man = {"skills": ["a"], "agents": ["b"], "hooks_claude": ["c.py"]}
    assert bom({"x.ps1": b"abc"}) and not bom({"x.ps1": BOM + b"abc"}), "b"
    assert banned(["tasks/x"]) and banned(["payload-extras/skills/x"]) and not banned(["payload-extras/README.md"]), "c"
    assert counts("t", "99 个 Skill", man) and counts("t", "2 个必装 Agent", man) and counts("t", "2 个 Hooks", man), "e"
    assert not counts("t", "1 个 Skill, 1 个必装 Agent, 1 个 Hooks, 24 个第三方 Skill", man), "e-ok"
    with tempfile.TemporaryDirectory() as d:
        for sub in ("skills/z", "agents", "hooks"):
            os.makedirs(os.path.join(d, "payload", ".claude", sub), exist_ok=True)
        assert len(manifest(d, man)) >= 3, "d"
        assert not stray(d), "h-ok"
        open(os.path.join(d, "payload", "x.md.b64"), "w").close()
        assert stray(d), "h"
    assert eol(["i/crlf  w/crlf attr/ 	x.ps1", "i/mixed w/lf attr/ 	y.py"]) and not eol(["i/lf    w/crlf attr/ 	x.py", "i/crlf  w/crlf attr/ 	x.md"]), "f"
    assert bare_cr({"x.ps1": b"a" + bytes([13]) + b"b"}) and not bare_cr({"x.ps1": b"a" + bytes([13, 10]) + b"b"}), "g"
    print("selftest ok")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        sys.exit(selftest())
    sys.exit(run(os.path.abspath(a[0] if a else ".")))
