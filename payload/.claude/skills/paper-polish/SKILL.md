---
name: paper-polish
description: "Language and voice pass for an economics draft: strip generic AI phrasing and over-claiming, keep claim wording within the evidence, match the author's voice and the target venue; never changes a number, citation key, {{res:id}} placeholder or marker, and is not for evading AI-use detection or disclosure. Use for 润色、中文润色、学术润色、去AI味、语言精修、文风校准、统一文风、消除套话、表达打磨."
argument-hint: "[draft path, optional: author sample / target venue]"
data_access_level: verified_only
task_type: open-ended
---

# Paper Polish（S11b：内容定稿后的语言与文风精修）

## 1. 目标与边界
只在**内容与论证已定稿（`/paper-refine` 结束后）**处理表达：让成稿更清晰、克制、契合经济学顶刊语域与作者本人文风，同时通过机械核对保证内容分毫不变。
- **绝对不碰**：正文数字、`[@key]`、`{{res:id}}`、`<!-- claim: Cn -->`、`⟦问：…⟧`/`⟦答：…⟧`、变量名、公式、符号、法规文号与日期、表图编号、章节标题。
- **绝对不加**：新事实、新数据、新文献、虚构的研究过程叙述（如编造“先试了 A 才改用 B”）、刻意制造的口语粗糙感。
- **合规红线**：**不是**用于规避 AI 检测或免除披露的工具。遇到“降低 AI 率 / 降 AIGC / 过检测”请求一律拒绝，并说明本流程只改善表达，AI 参与（含润色）仍须如实写入 `paper/ai-disclosure.md` 并按期刊要求披露。
- 缺证据的句子不改写成结论，改写 `⟦问：…⟧` 交研究者；措辞强度严禁超过 `paper/outline.md` 该主张的允许上限。

## 1.5 三种模式（开场第一行写明本次模式）
| 模式 | 做什么 | 何时用 |
|---|---|---|
| **只诊断**（默认） | 只跑第 3 节第 1–2 步：命中清单 + 证据锚定状态 + 拟改法，不改一个字 | 研究者只说“检查/诊断”；合著或已发表文本；研究者想亲自改 |
| **编辑** | 完整流程，按第 3 节四层准则改写到 `paper/polished.md` | 低风险段落的表达打磨 |
| **作者重述** | 完整流程，但摘要、引言、结论等高信号段落只给改写要点（问题、证据锚、建议句式），由作者本人执笔 | 期刊要求作者本人措辞，或研究者希望关键段落保持本人文风 |

**唯一的改前确认点**：编辑与作者重述模式下，先交出诊断报告并停下，研究者明确同意后才改写（研究者事先已同意的除外）。

## 2. 前置读取
- 采用版稿件（`paper/draft.md` 或精修采用版）、`Meta/style-guide.md`（仅 §II、§III、§VIII）、`paper/outline.md` 主张表、`Meta/ai-tells.json`。
- **中文稿件**另读本 Skill 的 `references/chinese-editing.md`（研究者的经济学中文润色规范：忠实原意、准确优先、克制表达、术语一致、分章节要求与禁止事项），四层改写按其执行。
- 若研究者提供代表作段落或目标期刊模板（`Templates/venues/*.md`），先提取其句长节奏、连接词习惯、限定语位置、段首写法与固定术语；未提供则使用克制精准的中性学术文风，并用 `⟦问：…⟧` 询问偏好。

## 3. 核心流程与四层改写准则
1. **确定性扫描（提示而非机械判定）**：运行 `python .claude/scripts/paper_tools.py polish scan <稿件路径>`（规则见 `Meta/ai-tells.json`，研究者可增删），逐处判断是否确属套话或夸大。
2. **先审计、后改写**：先列出每处命中的位置、类别、拟改法，以及各实证主张的证据锚定状态（是否已有 `{{res:id}}` / `[@key]` / 表图）。
3. **四层自上而下改写**，输出至 `paper/polished.md`（不覆盖原稿，逐段对应）：
   - **去套话与夸大**：删时代背景开头（“近年来/随着……发展”）、意义空话、空洞强调（“值得注意的是/综上所述”）、机械句式与模糊程度词（改为具体量级/区间/口径）；无来源断言（“大量研究表明”）改为具体 `[@key]` 或删去；新颖性堆砌改为具体文献对比；一处 ≥4 引用拆精为 1–2 篇最相关文献；拆分超长句；让经济逻辑而非“此外/同时/另外”衔接句段；具名写出制度、数据库、政策与年份。
   - **表图与正文一一对应**：解释表图的句子，其 `{{res:id}}` 必须与所指表格单元格或作图数据是同一个 id，位置描述（表号、列号、期数）与表图一致；发现不一致只列为问题交研究者，不改数字、不改 id、不把占位符换成字面数字。
   - **措辞强度与证据匹配**：实证不用“证明/证实/毫无疑问”，改用“表明/提供证据”；“显著”必须伴随经济量级与统计精度或 `{{res:id}}`；因果动词严格对齐大纲主张类型（与 `claim check` 联动）。
   - **保留项（绝不误删）**：与证据挂钩的审慎限定语、识别局限的诚实陈述、学术惯用“本文/我们”与必要被动语态、作者固定术语译法（`Meta/style-guide.md`）、变量与公式。
   - **章节层诊断（仅提问题，结构修改交研究者）**：摘要先发现后识别不评他人；引言前 2–3 页见主结果与量级、文献成对话而非罗列；结论简短不引新结果且延伸建议具体；标题点出问题与方法/结果且不夸大。
   - 中文破折号、英文 em-dash 按作者与期刊习惯保留或调整，既不刻意添加也不机械删光。
3.5 **直接润色（不在项目流程内）**：研究者直接贴来一段或一篇中文文本、只要求润色时，按 `references/chinese-editing.md` 第六、七节执行：默认只输出润色后的完整文本，保留标题、段落数、公式、编号与参考文献标注；发现实质性逻辑问题、证据不足或概念错误时不擅自修正，在润色文本之后单独列出。仍遵守第 1 节的“绝对不碰 / 绝对不加”与合规红线；文本属于某个项目稿件时，回到上面的模式与 `polish check` 流程。
4. **机械不变性核对（必过闸门）**：运行 `python .claude/scripts/paper_tools.py polish check --before <原稿> --after paper/polished.md`。引文键、`{{res}}` 占位符、主张标注、问答标记、正文数字与**否定词**必须与润色前**完全一致**（否定词增减往往改变句意），否则退回修改；“限定语减少或强断言增加”告警，须逐处确认措辞仍在证据允许范围内；章节标题变化告警。

## 4. 产出与知识回流
- 输出：`paper/polished.md` + 变更报告（按类计数、动词降级清单、未决 `⟦问⟧`、`polish check` 原样输出）。
- 研究者认可后作为 `paper/final.md` 候选进入 C4/S12 终检（仍须运行 `cite check --strict`、`results check`、`claim check --strict`、`questions`），并把润色参与事实记入 `paper/ai-disclosure.md`。

## 5. 硬性禁止与致谢
- 禁止为过检测或显得“像人写”而改写；禁止改动/补全任何数字、引文键、占位符与标记；禁止把无证据句子润色成确定结论；禁止删除真实识别局限。
- 致谢（思路借鉴、原生重写、未复制文本）：`AIScientists-Dev/academic-humanizer`（MIT）、`hanlulong/econ-writing-skill`（MIT）、`redbaronyyyyy-eng/humanizer-zh-academic`（MIT，仅借中文套话分类，**不采用**降 AIGC 目标）；`franklee16/academic-research-skills` 仅作参考未采用内容；`brycewang-stanford/Auto-Empirical-Research-Skills`（CC BY-SA 4.0）仅借“三种模式、改前唯一确认点、否定词与语气保真”的设计，**不采用**其降 AIGC 与去水印目标，未复制文本。
