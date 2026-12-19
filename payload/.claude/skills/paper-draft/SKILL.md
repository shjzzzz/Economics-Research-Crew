---
name: paper-draft
description: "Draft an economics paper section by section from an approved outline using strictly constrained inputs (registered citations and registered results only), following top-journal section protocols; unsupported claims become researcher questions. Use for 起草论文、写初稿、成稿、分节写作、撰写全文、把大纲写成论文."
argument-hint: "[project folder, sections to draft]"
data_access_level: verified_only
task_type: open-ended
---

# Paper Draft（S10：成稿）

## 1. 目标
把大纲写成可信、好读的论文。写作顺序、分节方式、篇幅和写法由你判断；以下只列必须守住的约束。

| 输入 | 用法 |
|---|---|
| `paper/outline.md` | 结构、主张与措辞上限（研究者可跳过，提醒一次即可） |
| `Meta/citation-map.json`（`paper_tools.py cite list`） | 可引文献，写 `[@key]` |
| `Meta/results-ledger.json` | 实证数字，写 `{{res:id}}`、`{{res:id:3}}`、`{{res:id:c0}}`，显著性 `{{res:id:sig}}` |
| `references/top-journal-writing.md`、`Meta/style-guide.md`、`Templates/venues/*.md` | 写法参考 |

## 2. 怎么做
- **先复述再动笔**：简短复述需求，确认没跑偏再写；研究者要求直接做或跳过某步时，提醒一次就照办。
- **已有稿件时可直接改**：用结果表与作者—年份，不必先补登记，但每个数字要有出处。
- **段落级 Agentic RAG 取证闭环**：写每一段前，按该段所属章节运行 `python .claude/scripts/kb_search.py context '<本段论点关键词>' --section background|literature|theory|empirical|results --vault .` 生成带 `ref`（路径#行号）、`cite_key`、`modalities` 与 `evidence_status` 的证据包（跨学科/双语概念自动走 `Meta/aliases.csv` 展开）。`evidence_status` 为 `missing` 或 `weak` 时最多换词重查 1 轮，仍不足则写 `⟦问：缺哪类证据⟧`，绝不脑补文献或制度细节。
- **研究者口述稿或笔记**：先按“做了什么、发现了什么、哪里出错或改过主意”标出原话，再建议结构；保留研究者的用词、数字和拿不准之处，缺证据写 `⟦问：…⟧`，不替研究者编造经历、判断或结果。
- **先出首句骨架再填血肉（两步写作法）**：每节动笔前先列 5–8 句 **Topic-Sentence Skeleton**（每句即一段的核心论点），确认无跨节重复（引言与文献不复述 3 遍）、有“承接→转折→推进”的弧线，再展开正文。
- **信息预算表（Section Contract）**：
  - **摘要（中文 320–400 字 / 英文 150–180 词）**：只放核心问题（1 句）+ 数据与主识别（1–2 句）+ 基准量级与机制/分配（3 句）+ 政策/理论含义（1 句）；**硬禁**在摘要中堆砌稳健性系数（如替代样本、代答排除）、MDE 或写“在 5%/10% 水平显著”（稳健性统一收束为一句）。
  - **文献述评**：严禁“A（年）考察了……；B（年）考察了……”报菜名，一律采用 **“主题句概括共同点/局限 + 括号合并引用 + 然而……”**。
  - **引言贡献**：每条采用“相较于 [某支文献]，本文将 [具体维度] 从 [旧边界] 推进至 [新边界]”。
- **顶刊标杆校准（Few-Shot）**：若库内已维护 `Templates/exemplars.md`（或目标刊范文），按当前章节只加载对应槽位的 1–2 段真顶刊原文，对齐句长节奏、动词密度与引用嵌套方式。
- 长节可派 `paper-writer-agent`（一次一个，按 `Templates/handoff.md`）。写入项目的 `paper/draft.md`；改已有稿时 hook 自动备份。**防上下文膨胀**：每完成 1 个章节后运行 `python .claude/scripts/paper_tools.py handoff paper/draft.md --section "<刚完成节>" --next "<下一节>" --write` 生成紧凑交接胶囊 `paper/HANDOFF.md`，并在切节前带焦点执行 `/compact`（或新开会话只读 `HANDOFF.md` + `envelope --section`），避免长稿与历史草稿在主会话中累积导致注意力衰减。
- 默认先写主体，再写稳健性与至少两条机制、结论与政策，最后写引言和摘要。理论、实证策略与结果的写法参考 `Meta/style-guide.md` §IV.10A、§IV.10B、§IV.10C。结果段前标 `<!-- claim: Cn -->`。排版硬规则见 `references/top-journal-writing.md` §7。写某一节前读 `references/` 下对应的文件：`intro.md`、`abstract.md`、`theory.md`、`empirics.md`、`robustness.md`（稳健性、机制、异质性）、`results-tables-figures.md`（结果、表、图的解释，按经济学、管理学、社会学口径）、`conclusion.md`；目标是社会学刊时另读 `theory-sociology.md`。

## 3. 底线
- **引文规范正确最优先**：不删文献、作者、年份和括号，不虚构；缺文献写 `⟦问：需要引用…⟧`。
- **比例要有分母依据**：比例和份额只写来源报告过的，或来源计数能证明分母就是句子所指整体的；否则给计数并标 `⟦问：分母⟧`。
- **表图与正文数字同源**：同一数字用同一登记 id（表用 `results import <表.csv> --prefix t2`，图的作图数据同样登记），不手抄；已有稿件里的手写数字用 `results link <稿件>` 生成对照表，核对后 `--apply` 换成占位符；表图更新后 `results refresh`，按提示重读受影响的判断。
- **措辞不超过证据**：相关不写成因果；证据不足写 `⟦问：…⟧`，不替研究者决定。
- **正面推进逻辑**：遵循 `.claude/rules/paper-writing.md` 与 `validate_paper.py` 机检，正文与结论保持正面推进陈述，不写入内部偏离日志与防御性套话。
- **理论模型**：理论节只取命题或假说之一，其关键推导放正文，逐步求导与完整证明放附录。

## 4. 收尾
运行 `paper_tools.py doctor <稿件>`（一键聚合 `cite check`、`results check`、`claim check`、`format check`、`lint`、`questions`；也可单项运行；导出 Word 用 `build`，改已有稿后用 `diff` 对基准稿）（均在 `.claude/scripts/`）。改掉错误，提醒自行判断。向研究者说明主要主张与证据、未核文献和待答问题；C3 检查点由研究者决定。
