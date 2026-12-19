---
name: paper-outline
description: "Turn frozen research outputs (design, analysis plan, registered results) into a structured economics paper outline with an Argument Spine: claim list, 8-paragraph QJE introduction blueprint, competing-mechanism plan, threat-to-test robustness mapping, literature clusters and table storytelling plan. Use for 论文大纲、论文框架、论文结构、写作大纲、主张清单、贡献定位、引言怎么布局."
argument-hint: "[project folder, target journal template]"
data_access_level: verified_only
task_type: open-ended
---

# Paper Outline（S8：论文大纲）

## 0. 写作前拷问
先简短复述目标。只问会改变大纲的问题，一次一个并附建议答案；库里查得到的先查。值得问的通常是：一句话贡献、目标期刊、主结果与量级、识别最弱处、与最近文献的差别。研究者说“够了”或“直接写”就停，缺的按合理默认写并标 `⟦问：…⟧`。

## 1. 目标
一份活大纲：让人一眼看出这篇论文主张什么、凭什么、怎么讲。随时可改，旧版自动备份到 `paper/versions/`。

## 2. 前置
读 `PROJECT.md`、`analysis-plan.md`、`analysis-log.md`、结果登记（`python .claude/scripts/paper_tools.py report`）、`Meta/decisions.md` 与期刊模板；对每条核心主张预跑 `python .claude/scripts/kb_search.py context '<主张关键词>' --section literature --vault .`（或 `--section empirical`）核查库内证据覆盖度，返回 `missing`/`weak` 的提前标 `⟦问：…⟧`。没有登记结果时，用现有结果表写并注明来源。

## 3. 写什么（按 `Templates/paper-outline.md`）
1. **主张清单**：`C编号 | 主张 | 类型 | estimand | 证据（res:id 或结果表） | 允许的措辞强度 | 局限与边界 | 假说（H#）`。措辞不高于识别上限；没有证据的写 `⟦问⟧`。“局限与边界”列供内部核查与把握措辞强度，不汇总进稿件。
2. **引言蓝图**：默认 QJE 八段落设计，以宏大叙事开头（八段任务见 `Templates/intro-model-blueprint.md` §二，写法见 `paper-draft/references/intro.md`）。
3. **章节**：默认六部分，期刊另有要求从期刊。理论写清关键推导在正文、求导过程在附录；结果每条指向具体证据；稳健性对准识别威胁；机制至少两条路径。
4. **文献**：引言只放最相关的对话，其余按 2–4 个争论簇组织；待查的写 `作者（确切标题）` 或 `待检索：…`，不猜。
5. **表图**：一表一问，注明回答什么、来自哪里。

引言与模型的结构可参照 `Templates/intro-model-blueprint.md`。

## 4. 收尾
`orchestrator.py links` 查假说、主张与证据是否对得上；`orchestrator.py artifact <路径>` 与 `verify`。向研究者说明主张、缺证据处和待答问题（C1）。

## 5. 底线
不编造文献、结果或贡献；不把没有证据的猜想写成核心主张；不在这里新增分析。
