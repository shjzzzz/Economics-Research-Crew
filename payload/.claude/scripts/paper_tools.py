#!/usr/bin/env python3
"""Command-line entry point of the manuscript toolkit; the code and the full command list are in paper_tools_core.py.

Python never caches the bytecode of the script it is started with. Keeping this file small lets the large module be
compiled once and reused, so every command starts faster. "import paper_tools" returns the core module itself.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paper_tools_core as _core  # noqa: E402

if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    _core.main()
else:
    sys.modules[__name__] = _core
