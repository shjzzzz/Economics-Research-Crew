# Economics Research Crew — 核心研究与路由协议

> 路由、论证主线、编排、写作约束与证据标准的唯一正本；库结构与红线见 `CLAUDE.md`、`Meta/vault-map.md`。

## 1. 意图路由表（18 Skill，7 Agent）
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

## 5. 计量、政策文件与证据纪律
<important if="执行计量分析、核查政策法源或检索知识库">
- **可复现**：每个进稿件的数字都能追到登记簿里的脚本、输入数据（含 SHA256）、软件版本与随机种子，并能重跑一致（`results verify`）；手工改表、复制粘贴数字、不留脚本的探索结果都不算数。
- **计量**：区分相关、预测与因果；报告 estimand、假设、聚类层级、样本瀑布、经济量级（相对均值/标准差或弹性）与软件版本。做现代诊断：交错 DID（CS/SA/Bacon/HonestDiD）、IV（有效 F/AR/排他性/LATE）、RDD/聚束（连续性/操纵/带宽）；机器学习因果估计（DML、因果森林、双重稳健 DID）只估计干扰函数或异质性，不提供识别、不提高因果措辞上限。处理组与对照组入样条件必须一致；固定效应或前趋势不显著都不能证明因果；不得静默筛样本、缩尾或 p-hacking。**显著性默认双侧 5%、置信区间 95%**；10% 水平可接受，措辞弱于 5%；用 90% 区间在图注表注写明；正文写实际达到的 1%/5%/10% 水平。
- **证据与政策文件**：区分事实、模型解释与假说；保留 DOI/URL 与页/表/式定位。法律、法规和国家政策文件须注明发文机关、文号、发布/生效日期、修订/废止状态、适用范围与冲突适用顺序（见 `policy-analysis-agent`）。
- **上下文纪律**：查库先用 `kb_search.py search` / `context`；文献原文、数据表与图表留在本地，正文只写 `{{res:...}}`、`[@key]` 与图片路径指针并由本地脚本渲染，主会话不整篇读 PDF、大表或批量载图。`Meta/results-ledger.json`、`citation-map.json` 等大台账不整份读取，用 `paper_tools.py results|cite|spec` 子命令查询；`Meta/style-guide.md` 按其顶部「读取范围」只读相关章节；子代理只传路径、只回摘要，不回传全文。
- **问答与写作**：先读相关的 `Meta/domains/*.md` 和所在目录的 `DOMAIN.md`；给数字、因果或法条结论时按 `Meta/collaboration-protocol.md`「问答核查与依据」办。
</important>

## 6. 知识库维护
- `Meta/purpose.md` 为空时提醒研究者，不得自定研究方向。
- 路由与更新：`Meta/index.md` 同时路由文件系统（`Meta/folder-map.md`）与知识图谱（`Meta/link-map.md` 枢纽 → `[[双链]]`）；每次摄入/体检/整理都更新 `Meta/index.md` 并追加 `Meta/log.md`。
- Tier 1 frontmatter：`type`（`literature|theory|method|synthesis|query|research-project|dataset|analysis-plan|analysis-log`）、`sources`、`updated`、`verification`（`verified|unverified`）；文献卡加 `cite_key`。
- 两步摄入（`/ingest-source`）：先分析并等批准 → 写入并交叉链接 → 更新 `Meta/index.md`、`Meta/source-registry.md`（SHA256）与 `Meta/log.md`；矛盾记入 `Meta/review-queue.md`。
- 确定性检查与地图：先 `python .claude/scripts/wiki_lint.py lint --vault .`，再 `map`。S12 后经研究者同意，把关键发现沉淀到 `08-Research-Notes/`（`type: synthesis`）。
