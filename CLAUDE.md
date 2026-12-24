# CLAUDE.md

Economics Research Crew installer source (not a research vault), built with zero-dependency stdlib Python and PowerShell 5.1/7. Purpose: make evidence, numbers and citations traceable in economics and social-science research, as a Claude Code workflow installable into a research vault.

## Project map

- `payload/.claude/` — canonical single source of truth (Skills, Agents, Hooks, Rules, Scripts, `ECONOMICS-RESEARCH.md`, `pipeline-stages.json`, `routing-triggers.json`)
- `payload/Meta/` — static research standards, philosophy, style guide, and vault templates
- `payload/Templates/` — Markdown, plot-style (`erc.mplstyle`/`erc_theme.R`/`erc_graph.do`), and venue templates
- `tools/` — `manifest.json`, `build_platform.py` (Claude → agy/Codex/Gemini adapter), `erc_cli.py`, `check_upstreams.py`, `upstreams/`, `usage_report.py` (where usage goes), `blind_eval.py` (does a workflow beat a plain prompt)
- `docs/` — `USAGE.md` (operations manual) and `anthropic-engineering-harness.md` (design rationale); read on demand, not preloaded; `docs/SECURITY.md` is the threat model — read it before adding or removing a guard, hook or permission rule
- `tests/` — `run.ps1` (PS regression suite), `repo_lint.py`, `evals/run_evals.py`
- `Install-EconomicsResearchCrew.ps1` / `Test-EconomicsResearchCrew.ps1` / `install.sh` — cross-platform installers and checkers

<important if="you need to run commands to test, lint, verify evals, or check upstreams">

| Command | What it does |
|---|---|
| `powershell -NoProfile -File tests\run.ps1` | Full regression suite (Windows PowerShell 5.1) |
| `powershell -NoProfile -File tests\run.ps1 -Parallel` | Same full suite, sections grouped into parallel processes (default choice before a commit) |
| `powershell -NoProfile -File tests\run.ps1 -Section 18,22` | Run targeted test sections |
| `python -X utf8 tests/evals/run_evals.py --chain --selftest` | Verify manifest/routing/CLI chain, byte budgets, and eval rubrics |
| `python -X utf8 tests/repo_lint.py .` | Verify BOM, line endings, banned paths, manifest sync, and doc counts |
| `python -X utf8 tools/check_upstreams.py verify` | Verify upstream manifests, review records, and test anchors |
| `python -X utf8 tools/erc_cli.py install --vault <path> --platform all --with-hooks --update` | Cross-platform install/upgrade helper |

</important>

<important if="you are adding or modifying skills, agents, hooks, scripts, or rules">
- Edit `payload/.claude/` as the single canonical source; never hand-edit generated `.agents/` copies (see `tools/build_platform.py`).
- Skill and Agent counts are not capped—add vertical Skills or cross-stage/on-demand Agents (`阶段：跨阶段/按需`) freely by function; `routing_hint.py` auto-discovers installed Skills/Agents for zero-explicit-declaration adaptive dispatch in Claude Code.
- Sync core additions/removals in `tools/manifest.json`, `payload/.claude/routing-triggers.json`, and `payload/.claude/ECONOMICS-RESEARCH.md` (avoid hardcoded counts in `README.md` / `docs/USAGE.md`).
- Keep stdlib-only Python (zero external dependencies), keep `CLAUDE.template.md + ECONOMICS-RESEARCH.md <= 14000 B` and `AGENTS.erc.md <= 14000 B`, and keep per-skill Level-1 descriptions concise (`<= max(8000, len(skills)*450) B`, checked by `run_evals.py --chain` and `tests/run.ps1`).
</important>

<important if="you are adopting patterns from an external upstream repository">
- Rewrite design patterns natively; do not copy upstream code or prompts without license compliance.
- Record every audit in `tools/upstreams/<name>.json` and `tools/upstreams/reviews/<name>-<date>.md` with test anchors verified by `tools/check_upstreams.py verify`.
</important>

<important if="you are modifying tests/run.ps1 or tools/manifest.json">
- Update `tools/manifest.json`'s `expected_tests` whenever adding or removing `Ok` assertions in `tests/run.ps1`.
- A new section must run alone: declare what it needs in `$deps`, and add it to `$groups` next to those sections.
- Run `tests/run.ps1 -Parallel` before finishing.
</important>
