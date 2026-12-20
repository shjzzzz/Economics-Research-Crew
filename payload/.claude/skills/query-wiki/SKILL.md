---
name: query-wiki
description: "Answer a research question from the accumulated wiki (and project decisions) with traceable citations, separating wiki-sourced facts from inference, and offer to file synthesis notes back into the wiki. Use for 知识库里有什么、库里有哪些证据、根据知识库回答、查一下我们已有的文献."
argument-hint: "[question]"
data_access_level: redacted
task_type: open-ended
---

# Query Wiki（沿图谱检索与证据综合）

## 1. 目标与边界
基于已积累的 Tier 1 知识库与项目决策记录回答研究问题，严格区分“库内一手依据”与“AI 推断”。不用常识补齐库里不存在的事实，AI 推断不冒充库内结论。

## 2. 前置读取与检索顺序
1. 先读 `Meta/purpose.md`、`Meta/decisions.md` 与 `Meta/link-map.md`（优先锁定枢纽页与 `04-MOC/`）；`Meta/index.md` 在 ≤200 行时可直接通读，超过 200 行时改由下述 `kb_search.py orient/search` 定向召回，不整篇灌入上下文；问题落在某个领域时先读 `05-Areas/<领域>.md`（该领域已学到的数据、识别方法、结论与争议），再进入文献卡核对。
2. **前置定向地图（Pre-Query Orientation）**：运行 `python .claude/scripts/kb_search.py orient --vault . '<关键词>'`，一步获取命中的 `Meta/aliases.csv` 同义词组、相关 `04-MOC/` 枢纽页以及**按年份从早到晚排序的候选来源时间线**（便于识别后发论文或税制修订对早期结论的覆盖）。
3. **全文召回（跨文献问答常用）**：运行 `python .claude/scripts/kb_search.py search --vault . '<关键词>' --expand-links 1`（本地 BM25，无模型、无网络；关键词用空格分隔，中文词至少 2 个字，可用 `--mode all` 要求全部命中、`--type literature --year 2015-2022` 过滤；索引随检索自动增量更新）。中英文关键词各试一次；同义词记入 `Meta/aliases.csv`（`canonical,alias`）。**命中只是线索，不是结论**：带 `stale` 字段的命中（页面已被取代，或其事实行已标 `retracted`/过期 `valid_to`）已排在现行证据之后，宜作为旧口径并列说明，不当现行结论；建议打开命中页原文核对，引用时带 `cite_key`、命中的标题路径/行号与文献卡 `locator`。旧税法笔记用 `--scope legacy`。同义改写、概念相近而词面不同的问题，若已建 `.erc-index/cognee`，可加 `--engine cognee` 作补充（只作线索，仍回原文核对）；需要交接给子代理时用 `kb_search.py context '<问题>' --vault .` 生成证据包，只传 `路径#行号`。零命中如实答“库内证据不足”，不用常识补齐。每条命中带 `coverage`（命中块含查询词的比例）；结果 `note` 为 `weak match` 或最高 coverage < 0.5 时按“库内证据不足”倾向处理，除非页面原文确认。
4. 从相关枢纽页（优先读页首 `<!-- current-picture:start/end -->` 若存在）和条目进入正文，再沿 `[[双链]]`（`Meta/link-map.md` 邻接表）向外展开 1–2 跳；若涉及在研项目进展，补充读取 `01-Research-Projects/<项目>/PROJECT.md`。
5. 必要时按目录检索库内既有旧笔记（`kb_search.py` 已自动排除 `.claude`、`.agents`、`_vendor`、`_erc-*`、`03-Data`、`09-Code`）。
6. **ReAct 充分性与止损退出**：已获得带定位锚点的充分依据时立即停止检索并收敛作答；若连续 2 轮换词检索均无新增高相关来源（或 `coverage` 持续低于 0.5），立刻止损并如实答“库内证据不足”，列出已查关键词与盲区。

## 3. 核心回答结构
1. **核心结论**：先给直接、克制的结论（不足以定论则直说“库内证据不足”）。严格区分**已报告实证值 / 现行有效法条**与**预测值 / 模拟估算 / 已废止旧口径（`valid_to` / `retracted`）**：当问题问实际已报告数字或现行规定而库内仅有预测或旧口径时，先答“库内证据不足”，再说明存在预测或旧口径。
2. **库内依据（Fact）**：每条主张标明 `[[页面]]` 与其 `sources` 中的原始来源及定位锚点（页码/表/节/文号）；若用于论文写作准备，顺带列出各文献卡的 `cite_key`（回存笔记后可用 `python .claude/scripts/kb_search.py check-cites <笔记路径> --vault .` 机检所有 `[source: ...]` 与 `[@key]` 真实存在）。
3. **综合推断（Inference）**：显式单独标注基于上述依据做出的归纳或演绎，说明适用条件，不与原文事实混写。
4. **未核实项与来源冲突**：引用 `verification: unverified` 页面、遇到 `CONFLICT:` 行或存在 `Meta/review-queue.md` 未决矛盾时**双边并列汇报两侧主张与来源**，不擅自裁决；法规结论须注明发文机关、文号、生效/废止状态，并提醒本地资料不自动等于现行有效法。
5. **知识库盲区与下一步**：明确列出“库中没有覆盖的部分”，建议对应 `/literature-review` 或 `/ingest-source`。

## 4. 产出与知识回流
- 回答结束后询问研究者是否回存为笔记：
  - 一般问答 → `08-Research-Notes/`（`type: query`）；
  - 面向 `/paper-outline` 的跨文献证据综合 → `08-Research-Notes/`（`type: synthesis`，附 `[[双链]]` 与文献簇归纳）。
- **经研究者同意才写入**；写入后更新 `Meta/index.md`、在 `Meta/log.md` 追加 `## [YYYY-MM-DD] query | 问题`（或 `synthesis`），并运行 `python .claude/scripts/wiki_lint.py map --vault .`。

## 4b. 检索自测模式（研究者要求“测一下检索”时）
从库内随机抽 5–10 页，各出一个只能由该页回答的问题，另出 2–3 个库内确无答案的问题；按本 Skill 流程作答，统计是否找到正确页（并记录目标页在 `kb_search.py search` 结果中的名次：Top-5 / Top-10 / 未召回）、无答案题是否如实答“库内证据不足”。把漏检原因（页面缺双链、未入 `Meta/index.md`、标题不含关键词、`tags` 未同时写中英文、`Meta/aliases.csv` 缺同义条目）列为建议，**只报告，不改页面**。

## 4c. 前提核查模式（研究者明确要求“核查这条主张的前提”时）
只在研究者点名某一条主张并要求核查其前提时使用；普通问答或一次列出多条主张逐条判断时不用。
1. 把主张拆成 1–4 个前提，逐条写出；条件多于 4 个时如实写“拆分不完整，以下只覆盖前 4 个”，不硬塞。
2. 标出哪些前提是主张**必需**的（缺了主张就不成立），哪些只是附带。
3. 每个前提对照库内**已核实**来源（文献卡 `verification: verified`、引文表 `verified/confirmed` 或带文号的法规）标为：**成立**（写来源、摘录与 `locator`）、**无依据**（写明读过哪些页、哪些部分）、**相反**（写出相反证据）。只有摘要时，`locator` 写“仅摘要”，不当作已读全文。
4. 结论只由必需前提决定，按顺序判断：有必需前提“相反” → 写明主张为何不成立，再列出其余“无依据”的必需前提；没有“相反”但有“无依据” → 主张“未确立”（不等于被推翻）；必需前提全部“成立” → 只说明前提站得住，主张本身是否成立仍要看整体证据（通常需要多个独立来源），本表不代替；没有任何前提被标为必需 → 不下结论，说明原因。附带前提失败另行提示。
5. 报告前提核查结果即可，接受或拒绝这条主张由研究者定；这是单个 AI 的判断，建议研究者抽查原文。
