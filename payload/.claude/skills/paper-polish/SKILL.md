---
name: paper-polish
description: "Language and voice pass for an economics draft: strip generic AI phrasing and over-claiming, keep claim wording within the evidence, match the author's voice and the target venue; never changes a number, citation key, {{res:id}} placeholder or marker, and is not for evading AI-use detection or disclosure. Use for 润色、中文润色、学术润色、去AI味、语言精修、文风校准、统一文风、消除套话、表达打磨."
argument-hint: "[draft path, optional: author sample / target venue]"
data_access_level: verified_only
task_type: open-ended
---

# Paper Polish（语言精修）

## 1. 目标
让稿件准确、清楚、专业，像经济学顶刊作者写的。改哪里、改多少由你判断，没有毛病的句子不动。

## 2. 底线
- 不改数字、公式、变量名、法规文号、`{{res:id}}`、`[@key]`、主张与问答标记。**引文规范正确最优先**：作者、年份、括号和文献一律保留。
- 不改原意：不加新事实，不放大结论，按 `.claude/rules/paper-writing.md` 保持正面推进陈述（由 `polish scan` 与 `validate_paper.py` 机检兜底）；证据不足写 `⟦问：…⟧`。
- 去套话不等于口语化，用中性学术动词加数字。
- **表图与正文一一对应**：发现不一致列给研究者，不擅自改数字。
- 不用于规避 AI 检测或免除披露；AI 参与写入 `paper/ai-disclosure.md`。

## 3. 做法
1. 研究者只要检查时只诊断，逐条输出“行号｜原句｜问题｜改法”，不重写全文；要求润色时直接改到 `paper/polished.md`，不覆盖原稿。直接贴来的文字，默认只返回润色后的全文，实质问题列在后面。
2. 中文稿参考 `references/chinese-editing.md`，期刊口吻参考 `Templates/venues/*.md` 或研究者的代表作。
3. `python .claude/scripts/paper_tools.py polish scan <稿件>` 给线索，逐处自行判断，不必清零。“碎段”指连续四个以上单句段：把主张与证据拆开的合并，有意独立的短段保留。
4. `python .claude/scripts/paper_tools.py polish check --before <原稿> --after <改稿>` 核对引文、数字与否定词没有丢失；错误必须改，警告自行判断。再跑 `format check`，排版规则见 `.claude/skills/paper-draft/references/top-journal-writing.md` §7。
5. **可复制测试**：引言、文献评述和政策含义逐段问：这段原封不动放进同主题的另一篇论文还成立吗？成立且不是读者必需的背景，就删掉，或换成本文的数据、制度细节、具体数字或改变判断的证据。大面积不过关说明问题在内容，转 `/paper-refine`，不靠润色补救。
6. **精简时次要发现不另立结论**：压缩或聚焦一段时，每个附带发现只能支撑主论点、作为其限定、用半句标为次要，或在本文不需要时删去；必要的结果、证据与适用条件保留，并告诉研究者降级或删去了哪些。
7. **并列短句**：相邻两句之间试填“因为”“虽然”“所以”；填不进或只能填“同时”的，写明两者关系，不暗示因果。

## 4. 致谢
- 致谢（思路借鉴、原生重写、未复制文本）：`AIScientists-Dev/academic-humanizer`（MIT）、`hanlulong/econ-writing-skill`（MIT）、`redbaronyyyyy-eng/humanizer-zh-academic`（MIT，仅借中文套话分类，**不采用**降 AIGC 目标）；`franklee16/academic-research-skills` 仅作参考未采用内容；`brycewang-stanford/Auto-Empirical-Research-Skills`（CC BY-SA 4.0）仅借“三种模式、改前唯一确认点、否定词与语气保真”的设计，**不采用**其降 AIGC 与去水印目标，未复制文本；`chengqing198-lang/paper-ai-detector`（MIT）仅借词表、段落定位与改稿前后对比的设计，**不采用**其 AI 检测打分，未复制文本。
- Addy Osmani 关于好文章三标准（有用、清晰、属于你）的文章（2026，X 帖，经中文编译稿阅读）：仅借“可复制测试、主张而非主题、伪论证并列句、重写先动结构、口述稿保留原话”的设计，原生改写，未复制文本；**不采用**以 AI 检测分数（Pangram）为目标的做法，也不采用博客式口语化写法。
