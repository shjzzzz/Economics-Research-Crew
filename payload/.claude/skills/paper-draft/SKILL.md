---
name: paper-draft
description: "Draft an economics paper section by section from an approved outline using strictly constrained inputs (registered citations and registered results only), following top-journal section protocols; unsupported claims become researcher questions. Use for 起草论文、写初稿、成稿、分节写作、撰写全文、把大纲写成论文."
argument-hint: "[project folder, sections to draft]"
data_access_level: verified_only
task_type: open-ended
---

# Paper Draft（S10：受限输入的经济学分节成稿）

## 1. 目标与边界
仅依据 **C1 已批准的大纲**分节起草正文。通过**严格限定输入源**从机械层面杜绝幻觉：
| 唯一允许的输入 | 约束规则 |
|---|---|
| `paper/outline.md`（C1 已通过） | 结构、主张清单（含措辞强度上限）、各节要点 |
| `Meta/citation-map.json`（`paper_tools.py cite list`） | **唯一允许引用的文献**，写作 `[@key]` |
| `Meta/results-ledger.json` | **唯一允许出现的实证数字**，写作 `{{res:id}}`、`{{res:id:3}}` 或千分位 `{{res:id:c0}}` |
| `Meta/style-guide.md`、`Templates/venues/*.md` | 文风锚定、术语表、期刊骨架 |

## 2. 前置读取
- **先复述再动笔**：起草或修改任何章节前，先用简短的话复述本次写作需求与目标，等研究者确认没跑偏再执行；写作中允许随时回改 `paper/outline.md`（修改前由 Hook 自动带时间戳备份至 `paper/versions/` 并记入 `change-log.md`）。
- **自动联动 Wiki 卡片与文献卡**：每节动笔前先运行 `python .claude/scripts/kb_search.py orient --vault . '<本节主题词>'`（及 `search`），自动检索并引用库内已整理的知识卡片（`02-Areas/`、`04-Theories/`、`05-Methods/`、`08-Research-Notes/`、`MOC/`）与文献卡（`03-Literature/` + `Meta/citation-map.json`）。
- 运行 `python .claude/scripts/orchestrator.py status` 确认 S8/S9 关卡已通过；运行 `python .claude/scripts/paper_tools.py cite list` 查看可用键（非 `verified`/`confirmed` 状态可暂引但终检会被挡，须提醒研究者核验）。
- 读取 `Meta/style-guide.md`（只读其「读取范围」表列出的章节）完成**文风校准**（目标期刊语域、作者代表作样本锚定、固定中英术语表与因果措辞分级）。

## 3. 核心流程、分节写作规程与委派
- **委派授权**：长节起草可派出隔离上下文的 `paper-writer-agent`（一次一个，按 `Templates/handoff.md` 交接，只给上表 4 类文件路径）。
1. **逐节写作（推荐顺序：主体 → 稳健性与机制 → 结论与展望/政策 → 最后写引言和摘要）**（一次一节，写入 `01-Research-Projects/<项目>/paper/draft.md`）：
   - **制度背景**：紧扣政策外生性、时间节点（发文日 vs 生效日）与处理/对照边界；所有法条用已登记的 `[@key]`，自动引用库内政策/领域卡片。
   - **文献脉络**：基于 Wiki 文献卡与争论簇写成“前人做过什么—局限在哪—本文补什么”的对话，拒绝逐篇罗列。
   - **理论数学模型与命题假说**：紧扣已站稳的因果机制构建理论数学模型、推导命题与假说，写清核心机制与竞争机制的排他推论；按“环境→假设→命题→一句话直觉→编号预测”顺序，见 `Meta/style-guide.md` §IV.10A。
   - **数据与实证策略**：写清样本瀑布、变量口径、描述统计与相关探索、estimand、从相关推进为因果的基准方程、识别假设与聚类层级；主方程逐项定义符号并指定首选设定，见 `Meta/style-guide.md` §IV.10B。
   - **实证结果**：每个结果段落开头加 `<!-- claim: Cn -->`，且**同时报告统计精度与经济量级**（系数、标准误/显著性、占均值/标准差比例或弹性），措辞严禁超过大纲该主张允许的上限；段落按“发现→量级→精度→边界”写，零结果用置信区间界定，见 `Meta/style-guide.md` §IV.10C。
   - **稳健性分析与机制分析**：按威胁—检验映射逐一回应 S4 识别威胁（稳健性分析）；机制分析须呈现**至少两条机制分析路径**（排除竞争性解释 / 多渠道检验），未排除竞争解释时最高写“与……机制一致”。
   - **结论与展望（或结论与政策含义）**：简短换言重述发现、诚实界定外部有效性边界，并给出有证据支撑的政策含义或研究展望，不引入新结果。
   - **引言与摘要（最后撰写）**：待上述全文与数字全部定型后再写——引言严格按大纲 6 步蓝图推进，前 2–3 页内亮出主结果 `{{res:…}}` 与经济量级；摘要先亮核心定量发现与经济量级，再交代数据、识别策略与机制，不评价他人文献。
2. **硬性占位纪律**：
   - 数字只写 `{{res:id}}`（保留小数写 `{{res:id:3}}`，千分位写 `{{res:id:c0}}`），严禁心算或手写登记簿外的数字。
   - **表图与正文数字同源**：表格单元格与正文解释必须出自同一个登记 id，杜绝更新表格后正文对不上。① 表格不手敲：回归表 CSV 用 `results import <表.csv> --prefix t2` 登记（id 形如 `t2.<行>.<列>`），稿中表格单元格写 `{{res:t2.did.m3}}`；正文解释同一数字时引用**同一个 id**，不得另抄数值。② 图：作图数据另存 CSV 并 `results import --prefix f1`；正文提到图中数值（处理前均值、事件期系数、峰值）只用这些 id；只能目测的形态（“处理后逐期上升”）不写具体数字。③ 正文引用写明位置（“表 2 第(3)列”“图 1 第 t+2 期”），便于逐条核对。④ 表或图更新后，按原 prefix 与行列名重新 `results import` → `results render` → `results check`，并逐句复核方向、显著性与“大于/小于”等措辞是否仍与新数值一致。
   - 引用只写 `[@key]`（且 `citation-map.json` 应带 `locator` 防 L3 错配）；缺失文献写 `⟦问：需要引用…，请先登记⟧`。
   - 证据不足写 `⟦问：…⟧`，绝不用“显然/众所周知”绕过，绝不擅自补分析。
3. **成稿机械审计与质检**（每节或全稿完成后依次运行）：
   - `python .claude/scripts/paper_tools.py cite check paper/draft.md`
   - `python .claude/scripts/paper_tools.py results check paper/draft.md`
   - `python .claude/scripts/paper_tools.py claim check paper/draft.md`（核对 `locator` 锚点、`<!-- claim: Cn -->` 覆盖度、大纲主张匹配与因果动词越界）
   - `python .claude/scripts/paper_tools.py questions paper/draft.md`
   - 对照 `Meta/style-guide.md` 去 AI 味负面清单清理机械套话。
4. **生成主张—证据对照表**（C3 检查点用）：主张编号 → 正文节/段 → 结果 id → 实际措辞强度 → 是否符合大纲上限 → 覆盖状态。

## 4. 产出与停点（C3 检查点）
- 运行 `python .claude/scripts/orchestrator.py artifact paper/draft.md` 与 `verify`。
- 向研究者汇报主张—证据对照表、主张覆盖度、未核验引文与未回答 `⟦问⟧`。**C3 检查点：等研究者表态并在稿内写 `⟦答：…⟧` 后再修改或推进。**

## 5. 硬性禁止
禁止把相关写成因果；禁止引用不在 `citation-map.json` 的文献；禁止手写不在 `results-ledger.json` 的核心数字；禁止无来源断言（“大量研究表明”）；禁止替研究者做 A3 决策。
