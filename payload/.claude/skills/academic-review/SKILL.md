---
name: academic-review
description: "Conduct a skeptical, independent peer review of an economics manuscript, proposal or empirical strategy with numbered issues (F1/M1/m1), 5-dimension scores, Frame-Lock Check, Concession Threshold and 6-Mode AI Failure Gate. Use for 审稿、匿名审稿、挑刺、审查研究设计、审查论文、投稿前自查."
argument-hint: "[manuscript, proposal or design]"
data_access_level: verified_only
task_type: open-ended
---

# Academic Review（S6 / S11：独立审稿）

## 1. 目标
让一个没有参与写作的审稿人判断研究是否站得住。审稿方不改稿；审什么、怎么分级、报告格式以 `academic-reviewer` 的定义为准，本 Skill 只管前后衔接。

## 2. 做法
1. **先机检**（主会话跑，审稿 Agent 没有 Shell）：`python .claude/scripts/paper_tools.py` 的 `cite check <稿件>`、`report`、`spec summary`，把输出原样交给审稿人。
2. **派出 `academic-reviewer`**（按 `Templates/handoff.md`）：只给产物路径和机检输出，不给作者的推理。当前会话参与过写作时必须派独立上下文；做不到就在报告开头声明“独立性降低”。
3. **核验报告**：`paper_tools.py review verify --review <报告> --manuscript <稿件>`，剔除误读与虚构文献，再原样呈现；有异议另列，不改报告。
4. **研究者裁决**：存在 Fatal 时建议退回，不直接接受；Major 改后复审。

写作层面参照 `Meta/style-guide.md` §IV.10D；6 类 AI 失效见 `Meta/research-standards.md` 第 5 节。

## 3. 底线
意见要落到具体段落、表或代码；指出稿件与大纲、数据、表格或意见书不一致时，两边原文都摘出来，一方缺失则写明查过哪里，摘不出就不报缺陷，措辞不同而意思一致的不算；不编造引述和文献；不因客气让步；**禁止**把“未在正文/脚注标注事后设定、事后补充、预先登记或分析计划偏离”列为问题，也不要求加写“本文的局限”段落。
