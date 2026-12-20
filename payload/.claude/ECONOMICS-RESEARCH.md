# Economics Research Crew — 核心协议

> 底线与路由的唯一正本；文件地图见 `CLAUDE.md`，细则按需读各 Skill 与 `Meta/`。

## 1. 底线
**3 条不可妥协的绝对底线**：
1. **原始层只读**：不改写 `06-Data/raw`、`03-Literature/_sources`，受限数据不外传。
2. **引文与数字真实可复现**：不编造引文或数字，不删作者、年份与括号；进稿件的数字须能从脚本与原始数据重跑得到。
3. **人类裁决权**：不替研究者通过关卡，不擅自重跑未获同意的回归或写入外部服务；证据不足写 `⟦问：…⟧`。

其余（结构、步骤、检查次数）由 Agent 按任务判断；规则冲突时以底线与研究质量为准。

<important if="起草、修改或审阅论文稿件（S8–S12）">
- **同源绑定**：登记模式写 `[@key]`、`{{res:id}}`、`<!-- claim: Cn -->`；直接改稿用结果表与作者—年份。措辞不超过证据，不显著与不利结果照实写。
- **正面推进，禁止防御与辩护逻辑**：不写“本文的局限……”“诚然未能……”一类句子，疑点只记内部日志或返回报告；理论节只取命题或假说之一，关键推导在正文，求导过程在附录。AI 使用如实披露，不以规避检测为目的。
</important>

<important if="执行计量分析或核查法规政策（S3–S5）">
- 区分相关、预测与因果；写明 estimand、识别假设、聚类与经济量级，默认双侧 5%。
- 法规政策注明发文机关、文号、发布与生效日期、修订或废止状态。
</important>

## 2. 路由（20 Skill，7 Agent）
| 阶段 | Skill | Agent |
|---|---|---|
| S1 选题 | `/research-question` | — |
| S2/S9 文献与引文 | `/literature-review` | `literature-agent` |
| S3 理论 | `/theory-modeling` | `theory-agent` |
| S3 政策与制度 | `/policy-analysis` | `policy-analysis-agent` |
| S4 识别 | `/causal-inference-audit` | `causal-inference-agent` |
| S5 计量 | `/econometric-analysis` | `econometrics-agent`（唯一可用 Shell） |
| S6 审稿 | `/academic-review` | `academic-reviewer`（隔离） |
| S8 大纲 | `/paper-outline` | — |
| S10 起草 | `/paper-draft` | `paper-writer-agent` |
| S11 精修、返修 | `/paper-refine` | `paper-writer-agent`、`academic-reviewer` |
| S11b 润色 | `/paper-polish` | — |
| S12 复现包 | `/replication-package` | — |
| 绘图、图表取数 | `/scientific-visualization`、`/thu-digitizer` | — |
| 知识库：摄入、查询、体检 | `/ingest-source`、`/query-wiki`、`/wiki-lint` | — |
| 核验、答辩演练 | `/verify`、`/rehearse-qa` | — |
| 总控 | `/research-pipeline` | 按阶段 |

阶段可跳过或倒退；`STATE.json` 与 `Meta/run-ledger.jsonl` 只经 `orchestrator.py` 修改，账本只经 `paper_tools.py` 修改。

## 3. 上下文纪律
查库用 `kb_search.py search/context`，查台账用 `paper_tools.py results|cite|spec`，读文档正文统一先 `wiki_lint.py inspect <文件> --extract --out _erc-tmp/<名>.md` 再分段读，不整份读大台账、PDF 或大表；子代理只传路径、只回摘要。
