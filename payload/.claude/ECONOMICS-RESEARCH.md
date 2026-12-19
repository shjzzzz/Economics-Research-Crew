# Economics Research Crew — 核心研究与路由协议

> 路由、论证主线、编排、写作约束与证据标准的唯一正本；库结构与红线见 `CLAUDE.md`、`Meta/vault-map.md`。

## 1. 意图路由表（20 Skill，7 Agent）
| 阶段/角色 | 用户意图（示例） | 主 Skill | 授权 Agent |
|---|---|---|---|
| S1 选题 | 选题、收敛研究问题、定题、确定 estimand | `/research-question` | — |
| S2/S9 文献 | 文献综述、梳理文献、研究缺口、文献矩阵、找文献、Zotero/EndNote | `/literature-review` | `literature-agent` |
| S3 理论 | 理论模型、机制分析、均衡、比较静态、假说推导 | `/theory-modeling` | `theory-agent` |
| S3 政策与制度 | 法律、法规、国家政策文件、文号核实、制度背景、政策冲击、政策评估 | `/policy-analysis` | `policy-analysis-agent` |
| S4 识别 | 识别策略、DID/IV/RDD/聚束、平行趋势、内生性、稳健性设计 | `/causal-inference-audit` | `causal-inference-agent` |
| S5 计量 | 数据清洗、变量构造、回归、复现论文、代码审计、异质性 | `/econometric-analysis` | `econometrics-agent`（唯一可用 Bash/PS） |
| S6 审稿 | 审稿、匿名审稿、挑刺、审查研究设计或稿件 | `/academic-review` | `academic-reviewer`（隔离） |
| S8 大纲 | 论文大纲、论文框架、主张清单、贡献定位、引言布局 | `/paper-outline` | — |
| S10 起草 | 起草论文、写初稿、分节写作、把大纲写成正文 | `/paper-draft` | `paper-writer-agent` |
| S11 精修/R&R | 精修、按审稿意见修改、返修、R&R、多轮修改 | `/paper-refine` | `paper-writer-agent` / `academic-reviewer` |
| S11b 润色 | 润色、去 AI 味、语言精修、文风校准、消除套话 | `/paper-polish` | — |
| S12 复现 | 复现包、可得性声明、双盲清理 | `/replication-package` | — |
| 绘图（MIT） | 出版级期刊图（Python）、从图表图片/PDF 提取数据 | `/scientific-visualization`、`/thu-digitizer` | — |
| 知识库摄入 | 摄入文献/来源、处理 `00-Inbox`/`_sources` | `/ingest-source` | — |
| 知识库查询 | 知识库里有什么、根据知识库回答、查已有文献 | `/query-wiki` | — |
| 知识库体检 | 检查断链/孤立页/矛盾/过时 | `/wiki-lint` | — |
| 端到端核验 | 提交前检查、全面核验、过关/开 PR 前跑一遍确定性检查 | `/verify` | — |
| 报告答辩演练 | 组会/会议宣讲/学位答辩模拟提问、Q&A 演练与计时评分 | `/rehearse-qa` | — |
| 总控（S1–S12） | 完整做研究、规划并推进、继续上次的研究 | `/research-pipeline` | 按阶段授权（以上全部） |

## 2. 论证主线（S1–S12）
每篇实证/制度论文维持一条可追溯的因果主线（细则见 `Meta/research-standards.md`）：
S1 问题与 estimand → S2 文献争论与缺口 → S3 竞争机制与制度冲击 → S4 威胁-检验矩阵、冻结计划与措辞上限 → S5 可复现估计、样本瀑布与设定/结果账本 → S6 独立审稿 + 6 类 AI 失效关卡 → S7 研究者决定继续/返回/停止 → S8 主张驱动大纲 → S9 带定位的已核引文 → S10 受约束分节起草 → S11 清单式精修/R&R（可选 `/paper-polish`）→ S12 终检、复现包、AI 披露与知识库回写。

质量回路：研究 Agent 提出 → `econometrics-agent` 执行 → `academic-reviewer` 只凭产物独立质疑 → 总控与研究者裁决。Fatal 问题阻断通过；代码能跑不等于可跳过 S4。

## 3. 编排层
`/research-pipeline` 只经 `python .claude/scripts/orchestrator.py` 维护 `STATE.json` 与 `Meta/run-ledger.jsonl`。阶段顺序只提醒、可跳过；关卡由研究者决定：表态后 AI 可代运行 `gate --note`，弹窗由研究者确认。每 Agent 每阶段最多重试 2 次，并发默认 1（S3 为 2，上限 3）。

## 4. 最低红线与人机协作（S8–S12）
**把硬性规定拉到最低，其余全部由 Agent 按任务判断。** 全库仅守住 **3 条不可妥协的绝对底线**：
1. **原始层只读**：不改写 `06-Data/raw`、`03-Literature/_sources`，受限数据不外传。
2. **引文与数字真实可复现**：不编造引文或数字、不删作者年份与括号；进稿件的数字须能从脚本与原始数据重跑复现（与引文规范并列最高约束）。
3. **人类裁决权**：不替研究者通过关卡、不擅自重跑未获同意的回归脚本或写入外部服务；不确定或证据不足写 `⟦问：…⟧`。

除此之外（结构、分节、步骤顺序、检查次数）均为默认建议，可按研究需要灵活调整或跳过；规则冲突时以三条底线与研究质量为准。

<important if="起草、修改或审阅论文稿件（S8–S12）">
- **同源绑定**：登记模式写 `[@key]`、`{{res:id}}`、`<!-- claim: Cn -->`；直接改稿用结果表与作者—年份，每个数字有出处；措辞不超过证据，不显著与不利结果照实写。
- **正面推进，禁止防御与辩护逻辑**：全稿（含正文与结论）按正面推进逻辑陈述发现、机制与边际贡献，**禁止**“本文的局限……”“本文存在不足”“诚然未能……”等防御性/辩护性写法（疑点与偏离只记内部日志或返回报告）；理论节只取命题或假说之一，其关键推导在正文，求导过程在附录。不以规避 AI 检测为目的，AI 使用如实披露。
</important>

协作分工见 `Meta/collaboration-protocol.md`，写法见 `Meta/style-guide.md`；`Meta/mechanism-library.md` 只提供假说，不是证据。

## 5. 计量、证据与知识库指针（细则下沉至 `.claude/rules/` 与各 Skill）
<important if="执行计量分析、设定回归或登记实证结果（S4–S5）">
- **计量与可复现**：区分相关/预测/因果，报告 estimand、识别假设、聚类、经济量级与现代诊断（DID/IV/RDD/聚束），默认双侧 5% 显著性（正文写实际 1%/5%/10%）；数字须能由脚本与原始数据重跑一致（`results verify`）。
</important>

<important if="核查法律法规、政策文件或撰写制度背景（S3）">
- **政策与法源**：须注明发文机关、文号、发布/生效日期、修订/废止状态与冲突适用顺序（见 `policy-analysis-agent`）。
</important>

<important if="检索知识库、查询台账或维护 Wiki 笔记">
- **上下文与台账纪律**：查库用 `kb_search.py search/context`，查台账用 `paper_tools.py results|cite|spec`（不整份读大台账/PDF/大表）；子代理只传路径、只回摘要。
- **知识库维护**：`Meta/purpose.md` 由研究者填写；两步摄入走 `/ingest-source`，体检与刷新地图用 `wiki_lint.py lint` / `map`（细则见 `.claude/rules/wiki-maintenance.md`）。
</important>
