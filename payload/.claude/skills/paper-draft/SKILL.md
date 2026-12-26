---
name: paper-draft
description: "Draft an economics, management, sociology or law paper section by section from an approved outline using strictly constrained inputs (registered citations and registered results only), following top-journal section protocols; unsupported claims become researcher questions. Use for 起草论文、写初稿、成稿、分节写作、撰写全文、把大纲写成论文."
argument-hint: "[project folder, sections to draft]"
data_access_level: verified_only
task_type: open-ended
---

# Paper Draft（S10：成稿）

## 1. 目标
把大纲写成可信、好读的论文。写作顺序、分节方式、篇幅和写法由你判断；下面是常用做法与需要留意的事。

| 输入 | 用法 |
|---|---|
| `paper/outline.md` | 结构、主张与措辞强度（可跳过） |
| `Meta/citation-map.json`（`paper_tools.py cite list`） | 可引文献，写 `[@key]` |
| `Meta/results-ledger.json` | 实证数字，写 `{{res:id}}`、`{{res:id:3}}`、`{{res:id:c0}}`，显著性 `{{res:id:sig}}` |
| `references/top-journal-writing.md`、`Meta/style-guide.md`、`Templates/venues/*.md` | 写法参考 |

## 2. 怎么做
- **先复述再动笔**：可简短复述需求，确认没跑偏再写；研究者要求直接做时直接做。
- **按学科专家的方式想和写**：先定主学科，读 `references/expert-voice.md` §0 与对应一节（经济学、管理学、社会学、法学），想清问题、推理与最强反驳再动笔；写完过其 §6 两问。
- **已有稿件时可直接改**：用结果表与作者—年份，不必先补登记，但每个数字要有出处。
- **段落级 Agentic RAG 取证闭环**：需要库内证据时，按该段所属章节运行 `python .claude/scripts/kb_search.py context '<本段论点关键词>' --section background|literature|theory|empirical|results --vault .` 生成带 `ref`（路径#行号）、`cite_key`、`modalities` 与 `evidence_status` 的证据包（跨学科/双语概念自动走 `Meta/aliases.csv` 展开）。`evidence_status` 为 `missing` 或 `weak` 时可换词重查，仍不足则写 `⟦问：缺哪类证据⟧`，不脑补文献或制度细节。
- **研究者口述稿或笔记**：先按“做了什么、发现了什么、哪里出错或改过主意”标出原话，再建议结构；保留研究者的用词、数字和拿不准之处，缺证据写 `⟦问：…⟧`，研究者的经历、判断或结果不编造。
- **先出首句骨架再填血肉（两步写作法）**：每节动笔前可先列若干句 **Topic-Sentence Skeleton**（每句即一段的核心论点），确认无跨节重复（引言与文献不复述 3 遍）、连起来读是一条推理，再展开正文；骨架用来理清思路，成文时首句不必都是论点句。
- **信息预算表（Section Contract，参考）**：
  - **摘要（中文 320–400 字 / 英文 150–180 词）**：只放核心问题（1 句）+ 数据与主识别（1–2 句）+ 基准量级与机制/分配（3 句）+ 政策/理论含义（1 句）；摘要里堆稳健性系数（如替代样本、代答排除）、MDE 或“在 5%/10% 水平显著”会冲淡重点，稳健性收束为一句即可。
  - **文献述评**：比起“A（年）考察了……；B（年）考察了……”的报菜名，**“主题句概括共同点/局限 + 括号合并引用 + 然而……”**更好用。
  - **引言贡献**：可用“相较于 [某支文献]，本文将 [具体维度] 从 [旧边界] 推进至 [新边界]”。
- **顶刊标杆校准（Few-Shot）**：若库内已维护 `Templates/exemplars.md`（或目标刊范文），按当前章节只加载对应槽位的 1–2 段真顶刊原文，对齐句长节奏、动词密度与引用嵌套方式。
- **分节智能自适应调用子智能体（Adaptive Subagent Dispatch）**：写每一节前与写作中，按当前章节任务与实际缺口**自适应按需调度**所有已安装的专业子智能体（不限于下表，含按功能新增的自定义/扩展 Agent；**尽量无需用户显式声明 `/skill` 或 Agent 名**，均按 `Templates/handoff.md` 传路径、回摘要；已有充分已核验产物时直接执笔，不机械每节必派）：
  | 正在写的章节 / 触发信号 | 自适应调用子智能体 | 何时触发 |
  |---|---|---|
  | 引言与文献综述 | `literature-agent`、`citation-auditor` | 需核查文献争论簇、补查漏引，或核对原文引文忠实度与归因准确性 |
  | 制度背景与政策梳理 | `policy-analysis-agent` | 涉及发文机关、文号、试点批次、生效/修订时点或法源效力未核实 |
  | 理论模型与机制假说 | `theory-agent`、`theory-verifier-agent` | 需补齐推导/比较静态，或独立对抗执行 L1 假设消融与 L2 `theory/verify_model.py` 边界反例搜索 |
  | 实证策略与识别设计 | `causal-inference-agent` | 需核查 estimand、识别假设、威胁—检验矩阵或校准因果措辞强度 |
  | 实证结果、稳健性与异质性 | `literature-agent`、`citation-auditor`、`econometrics-agent` | 对话表缺最接近或相反的文献、要核对对方估计值；或发现结果账本缺项、需补跑规格/稳健性或核查口径/交互项/分母 |
  | 任意长节隔离执笔 | `paper-writer-agent` | 单节篇幅较长或需隔离上下文保节奏；执笔中遇专业缺口回传升级清单由主控派驻上述代理 |
  | 核心节写完 / 成稿收口前 | `academic-reviewer` | 对高风险核心节（理论命题、主识别、主结果）或全稿做独立对抗审查（含理论边界与反例攻击） |
- 写入项目的 `paper/draft.md`；改已有稿时 hook 自动备份。每写完一节按 `.claude/rules/paper-writing.md` 的“防上下文膨胀”生成 `paper/HANDOFF.md`。
- 常见顺序：先写主体，再写稳健性与机制、结论与政策，最后写引言和摘要。理论、实证策略与结果的写法参考 `Meta/style-guide.md` §IV.10A、§IV.10B、§IV.10C。结果段前标 `<!-- claim: Cn -->`。排版参考见 `references/top-journal-writing.md` §7。写某一节前可读 `references/` 下对应的文件：`intro.md`、`abstract.md`、`theory.md`、`empirics.md`、`data-description.md`（数据、变量处理与样本筛选的细节清单）、`robustness.md`（稳健性、机制、异质性）、`results-dialogue.md`（结果怎样与文献对话，写任何结果节前必读）、`results-tables-figures.md`（结果、表、图的解释，按经济学、管理学、社会学口径）、`conclusion.md`；目标是社会学刊时另读 `theory-sociology.md`。

## 3. 要留意的事
- 开写正文前若还没有独立审查记录，提一句可以先做模拟审稿与识别审查（`/academic-review`、`causal-inference-agent`）；研究者不需要就直接写，意见不改变其设计选择。
- **引文**：文献、作者、年份和括号默认不删（研究者批准后可改），不虚构；缺文献写 `⟦问：需要引用…⟧`。带数字、比较或因果的引文句，在稿件同目录的 `citation-evidence.json` 记一条依据（`claim` 稿件原句、`key`、`quote` 原文摘录、`source` 文本文件路径、`locator` 页码或表号、`verdict` 为 supported/partial/contradicts，没拿到全文记 no_fulltext），再运行 `python .claude/scripts/paper_tools.py cite evidence <稿件>` 核对摘录真在原文里；来源是 PDF 时先用 `wiki_lint.py inspect --extract --out` 提取文本。读不到原文就如实标未核实。
- **比例要有分母依据**：比例和份额写来源报告过的，或来源计数能证明分母就是句子所指整体的；否则给计数并标 `⟦问：分母⟧`。
- **图表更新后**按 `references/figure-table-sync.md` 同步正文、脚注与表注图注的解释。
- **表图与正文数字同源**：同一数字用同一登记 id（表用 `results import <表.csv> --prefix t2`，图的作图数据同样登记），不手抄；已有稿件里的手写数字用 `results link <稿件>` 生成对照表，核对后 `--apply` 换成占位符；表图更新后 `results refresh`，按提示重读受影响的判断。
- **措辞与证据相称**：相关不写成因果；证据不足写 `⟦问：…⟧`。

## 4. 收尾
运行 `paper_tools.py doctor <稿件>`（一键聚合 `cite check`、`results check`、`claim check`、`format check`、`lint`、`questions`，并自动提示引文依据与译稿对照的问题；也可单项运行；导出 Word 用 `build`，改已有稿后用 `diff` 对基准稿）（均在 `.claude/scripts/`）。错误改掉，提醒项自行判断。向研究者说明主要主张与证据、未核文献和待答问题；C3 检查点由研究者决定。
