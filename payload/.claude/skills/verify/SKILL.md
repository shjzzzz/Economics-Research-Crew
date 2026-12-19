---
name: verify
description: "Run end-to-end deterministic verification before a stage gate, PR or submission: orchestrator doctor, manuscript/citation/results/spec checks, wiki lint, and one negative sanity check. Use for 验一下、全面核验、提交前检查、跑一遍检查、verify."
argument-hint: "[project or manuscript path]"
data_access_level: verified_only
task_type: outcome-gradable
---

# Verify（端到端确定性核验）

在过阶段关卡、开 PR 或投稿前，用本地确定性脚本**真实跑一遍**核验，不凭记忆宣称“已通过”。

## 1. 一键核验清单（按当前改动范围执行）
1. **项目编排与轨道健康度**：
   - `python .claude/scripts/orchestrator.py doctor`（检查残留派发、当前轨道阶段退出缺口、跨阶段链接、`trails` 红线与子代理膨胀）
   - `python .claude/scripts/orchestrator.py verify`（校验当前阶段退出条件）
   - 可选生成离线单文件进度看板：`python .claude/scripts/orchestrator.py dashboard`
2. **稿件、引文、结果与规格同源性**（改动了稿件、结果或计划时）：
   - `python .claude/scripts/paper_tools.py doctor`（聚合检查引文解析、结果登记簿、主张覆盖与过度宣称、格式卫生与未决项 `⟦问：…⟧`）
   - 若准备双盲投稿：`python .claude/scripts/paper_tools.py anonymize scan <稿件> --manifest paper/anonymization-manifest.md`（扫描作者/基金/自引/路径/Office 元数据并生成可逆还原清单）
   - 若需防自我抄袭/文本复用：`python .claude/scripts/paper_tools.py originality check <稿件> --against <既有论文...>`（附诚实范围声明，不能替代知网/iThenticate）
   - 若套用或新建期刊/年会档案：先 `python .claude/scripts/paper_tools.py venue init <slug> --name "<名称>" --discipline <econ|mgmt|soc|interdisciplinary> --cfp <须知文件> --source-url <官网URL>` 抽取社科要素，再用 `python .claude/scripts/paper_tools.py venue check Templates/venues/<期刊>.md` 核验新鲜度
   - 若期刊有篇幅上限：`python .claude/scripts/paper_tools.py length budget <稿件> --max-chars <上限> --discipline <econ|mgmt|soc|interdisciplinary>` 做按节字数/词数诊断与附录拆分建议
   - 若为录用终稿交付：`python .claude/scripts/paper_tools.py camera-ready check <终稿> --discipline <econ|mgmt|soc|interdisciplinary> --manifest paper/anonymization-manifest.md`（检查去匿名残留、致谢/基金、JEL 或 IRB/利益冲突与数据可得性）
   - 若团队采用 Overleaf/LaTeX 或 Word/LaTeX 双轨协作：`python .claude/scripts/paper_tools.py overleaf status <项目目录>`（检查主 `.tex`、缺失子文件/图件、冲突标记与 `.docx` 双轨漂移提醒）
   - 若涉及复现包：`python .claude/scripts/paper_tools.py package check`
3. **知识库与引用完整性**（改动了 Tier 1 笔记或 `Meta/` 时）：
   - `python .claude/scripts/wiki_lint.py lint --vault .`
   - 如有稿件/笔记含 `[source:]` 或 `[@key]`：`python .claude/scripts/kb_search.py check-cites <文件>`
4. **负向自检（防假绿）**：至少确认 1 项“本应失败”的边界条件仍能被拦截，不为了通过检查而弱化断言或跳过门禁。

## 2. Worktree 与 PR 协作检查（可选）
- 若在独立实验/返修分支（`git worktree`）工作，核验通过后可运行 `python .claude/scripts/orchestrator.py pr-brief` 生成结构化摘要，并用 `gh pr create --draft --body-file <文件>` 创建草稿 PR；**绝不自动执行 `gh pr merge`**，合并与关卡决定归研究者。
- 若存在 `REVIEW.md` 或 `Templates/REVIEW.md`，开 PR 前先按其逐项自查（Fatal 归零、Minor 不超过 5 条）。

## 3. 输出格式
按 **核验命令 / 退出码 / 通过项 / 阻断项与修复命令** 汇报真实输出；任何命令失败必须如实报告，不得美化或静默跳过。
