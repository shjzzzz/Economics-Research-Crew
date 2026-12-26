---
name: paper-polish
description: "Language and voice pass for an economics draft: strip generic AI phrasing and over-claiming, keep claim wording within the evidence, match the author's voice and the target venue; never changes a number, citation key, {{res:id}} placeholder or marker, and is not for evading AI-use detection or disclosure. Use for 润色、中文润色、学术润色、去AI味、语言精修、文风校准、统一文风、消除套话、表达打磨、去防御性表达、论文翻译、中译英、英译中."
argument-hint: "[draft path, optional: author sample / target venue]"
data_access_level: verified_only
task_type: open-ended
---

# Paper Polish（语言精修）

## 1. 目标
让稿件准确、清楚、专业，像本学科（经济学、管理学、社会学、法学）的资深作者写的。改哪里、改多少由你判断，没有毛病的句子不动。

## 2. 保护
- 不改数字、公式、变量名、法规文号、`{{res:id}}`、`[@key]`、主张与问答标记。**引文规范正确最优先**：作者、年份、括号和文献一律保留。
- 不改原意：不加新事实，不放大结论，按 `.claude/rules/paper-writing.md` 保持正面推进陈述（`polish scan` 与 `validate_paper.py` 可机检）；证据不足写 `⟦问：…⟧`。
- 去套话不等于口语化，用中性学术动词加数字。
- **表图与正文一一对应**：发现不一致列给研究者，数字由研究者核定。
- 不用于规避 AI 检测或免除披露；AI 参与写入 `paper/ai-disclosure.md`。

## 3. 做法
1. 研究者只要检查时只诊断，逐条输出“行号｜原句｜问题｜改法”，不重写全文；要求润色时直接改到 `paper/polished.md`，不覆盖原稿。直接贴来的文字，默认只返回润色后的全文，实质问题列在后面。
2. 先按主学科读 `.claude/skills/paper-draft/references/expert-voice.md`（对应一节与 §5）；文气不对往往是推理方式不对，先调论证顺序和轻重，再改词句。中文稿参考 `references/chinese-editing.md`，期刊口吻参考 `Templates/venues/*.md` 或研究者的代表作。
3. `python .claude/scripts/paper_tools.py polish scan <稿件>` 给线索，逐处自行判断，不必清零。改掉一种毛病时别造出相反的毛病：连接词删光会成碎句，短句全合并会成长串，限定语删光会言过其实；改完把整段重读一遍。“碎段”指连续四个以上单句段：把主张与证据拆开的合并，有意独立的短段保留。
4. `python .claude/scripts/paper_tools.py polish check --before <原稿> --after <改稿>` 核对引文、数字与否定词没有丢失；研究者已批准改动引文时加 `--citations-approved`，引文变化只提示不报错；错误要改，警告自行判断。再跑 `format check`，排版规则见 `.claude/skills/paper-draft/references/top-journal-writing.md` §7。
5. **可复制测试**：引言、文献评述和政策含义逐段问：这段原封不动放进同主题的另一篇论文还成立吗？成立且不是读者必需的背景，就删掉，或换成本文的数据、制度细节、具体数字或改变判断的证据。大面积不过关说明问题在内容，转 `/paper-refine`，不靠润色补救。
6. **精简时次要发现不另立结论**：压缩或聚焦一段时，附带发现可支撑主论点、作为其限定、用半句标为次要，或在不需要时删去；必要的结果、证据与适用条件保留，并告诉研究者降级或删去了哪些。
7. **并列短句**：相邻两句之间试填“因为”“虽然”“所以”；填不进或只能填“同时”的，写明两者关系，不暗示因果。
8. **翻译（中译英、英译中）**：先列术语表（每行“中文<Tab>英文”，变量名、机构名、方法名固定译法），有歧义的一次问完；逐段译，段落数与原文一致，保留 `[@key]`、`{{res:id}}`、公式和编号；译文存为 `<原名>.en.md` 或 `<原名>.zh.md`。译完运行 `python .claude/scripts/paper_tools.py translate check --source <原稿> --target <译稿> --terms <术语表>`，逐条看：是错就改，合理差异说明原因。它只比对数字、引文、公式、编号、否定和术语，译得是否准确仍要通读。
9. **三件交付**：正式稿润色交付润色稿、修改对照表、事实一致性审计报告，不覆盖原稿；`paper_tools.py polish report --before <原稿> --after <润色稿>`（.md 或 .docx）生成后两件。研究者要用 `aigc-reduce` 时，先按 `references/polish-delivery.md` 用测试文本验证，再处理论文。
10. **防御性表达**：自贬、免责声明和叠加的保留词，按 §4 的分类表处理（`.claude/skills/paper-draft/references/top-journal-writing.md`）。扫描只提示“自贬套话”“免责声明”“层叠限定”，具体的局限不在其内。改后 `polish check` 若提示限定语变少，逐条确认结论没有因此变强。
