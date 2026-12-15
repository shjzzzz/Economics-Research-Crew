#!/usr/bin/env python3
"""PostToolUse hook: sanity-check YAML frontmatter of Markdown files just written.

Checks: closing '---' present, no tab characters in frontmatter. The write has
already happened, so this cannot undo it; exit 2 only feeds the message back
to Claude so it can fix the file. Skips .claude/ and non-.md files. Fails open.
"""
import json
import os
import re
import sys

SECRET_RE = re.compile(
    r"(?:\bsk-[A-Za-z0-9_\-]{20,}\b|\bghp_[A-Za-z0-9]{20,}\b|\bAIza[0-9A-Za-z_\-]{20,}\b|"
    r"\bAKIA[0-9A-Z]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace"))  # UTF-8 regardless of locale
    except Exception:
        sys.exit(0)
    ti = data.get("tool_input", {}) or {}
    fp = ti.get("file_path", "") or ""
    if not fp.lower().endswith(".md"):
        sys.exit(0)
    n = fp.replace("\\", "/").lower()
    if any((d in n or n.startswith(d.lstrip("/"))) for d in ("/.claude/", "/.agents/", "/_erc-backups/")):
        sys.exit(0)
    cwd = data.get("cwd") or os.getcwd()
    path = fp if os.path.isabs(fp) else os.path.join(cwd, fp)
    if not os.path.isfile(path):
        sys.exit(0)
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            text = fh.read()
    except OSError:
        sys.exit(0)
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is None:
            sys.stderr.buffer.write(("WARNING: frontmatter in %s has no closing '---'; Obsidian will not parse it. Please fix.\n" % os.path.basename(path)).encode("utf-8"))
            sys.exit(2)
        for i in range(1, end):
            if "\t" in lines[i]:
                sys.stderr.buffer.write(("WARNING: frontmatter in %s line %d contains a tab; YAML needs spaces. Please fix.\n" % (os.path.basename(path), i + 1)).encode("utf-8"))
                sys.exit(2)
    if SECRET_RE.search(text):
        sys.stderr.buffer.write(("WARNING: %s appears to contain a plaintext API key / token / private key. Never store secrets in Obsidian notes; move it to an environment variable.\n" % os.path.basename(path)).encode("utf-8"))
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
