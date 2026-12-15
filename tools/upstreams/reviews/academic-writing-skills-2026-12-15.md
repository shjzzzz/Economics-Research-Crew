# academic-writing-skills 审计 2026-12-15

- 范围：首次审计，基线 `dda89236`（`WenyuChiou/academic-writing-skills` `main` / `v2.1.0`）。审阅了仓库目录、`README.zh-CN.md` 及核心脚本（`manuscript_check.py`、`audit_revision_triad.py`、`apply_verified_pass.py`、`build_context_envelope.py`、`verify_delegate_numbers.py`）。
- 许可：MIT；严格遵守设计模式借鉴与原生重写，不复制任何上游代码、提示词或 Skill 文件。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 局域改稿全局上下文信封（`build_context_envelope`） | `scripts/build_context_envelope.py` | ADOPT | 解决长稿局部精修跑偏术语/口径的问题；零新 Skill，纯 stdlib 原生实现 | `paper_tools.py envelope` + `/paper-refine` | `paper_tools envelope builds a compact manuscript spine with section neighbors and anchors` |
| R&R 修回三件套对账（`audit_revision_triad`） | `scripts/audit_revision_triad.py` | ADOPT | Clean 稿、Track-Changes `.docx` 接受修订后文本与回复信 `R#C#` 机械对账，补齐 R&R 盲区 | `paper_tools.py triad check` + `/paper-refine` | `paper_tools triad check verifies Clean vs Tracked .docx accepted text and Response R#C# coverage` |
| 数值与极性动词守恒（`verify_delegate_numbers`） | `scripts/verify_delegate_numbers.py` | ADAPT | 捕获“下降5%→上升5%”类符号/方向翻转，直接增强现有 `polish check` | `paper_tools.py polish check` | `paper_tools polish check flags flipped polarity verb on the same number` |
| 一键稿件体检（`manuscript_check`） | `scripts/manuscript_check.py` | INSPIRE | 将 `/paper-draft` 原本 6 次检查合并为单次调用，减少工具轮次 | `paper_tools.py doctor` + `/paper-draft` | `paper_tools doctor aggregates manuscript checks in a single command` |
| `.docx` Fail-Closed 回写（`apply_verified_pass`） | `scripts/apply_verified_pass.py` | ADAPT | ERC 主流程为 Markdown→Word；直改 `.docx` 护栏记为候选 P2 | 候选：`tracked_edit_docx.py` | 候选 |
| 整套写作/审稿 Skill、三语副本、多宿主 shim | `skills/academic-writing-skills*`、`scripts/install_flat_host_shims.py` | REJECT | 与 ERC 现有 18 Skill 与 `build_platform.py` 重叠，会引发路由冲突与 Token 膨胀 | 无 | 不采用（`explicitly_excluded`） |
