# 使用说明

本说明面向已把 Economics Research Crew 安装到研究库（下称 Vault，例如 `D:\MyVault`）的使用者。安装与升级命令见 [README](../README.md)。

## 1. 它是什么
一组面向经济学、管理学、财政学、社会学等实证社会科学的通用 AI 研究与写作框架，不绑定具体研究主题：
- **专业 Subagent**（`.claude/agents/` / `.agents/agents/`，可按功能扩展）：各有职责，工具继承主会话（frontmatter 不设 `tools` 或 `disallowedTools`），effort 均为 medium。
- **必装 Skill**（`.claude/skills/` / `.agents/skills/`，可按功能扩展）：覆盖 S1–S12 研究写作、数据体检、稳健性边界、端到端核验、答辩演练、知识库与出版级绘图，默认由自然语言意图自动触发，也可用 `/名称` 显式调用。
- **单源项目规则**（`CLAUDE.local.md` + `.claude/ECONOMICS-RESEARCH.md`，同步生成多平台 `AGENTS.md`）：定义路由、四层知识架构与论证脊柱。
- **规范与模板**（`Meta/`、`Templates/`）：研究方向（`purpose`）、目录（`index`）、决定记录（`decisions`）、机制库、风格指南、AI 套话库，以及大纲/分析计划/日志/数据卡/文献卡/R&R 返修矩阵模板，和引言八段与理论模型写作蓝图（`Templates/intro-model-blueprint.md`）。
- **确定性脚本与 10 个 Hooks**（`.claude/scripts/`、`.claude/hooks/`）：`orchestrator.py`（状态机与关卡）、`paper_tools.py`（引文/结果/主张/精修/润色校验）、`wiki_lint.py`（体检与双地图）、`kb_search.py`（本地全文召回）、`evolve.py`（从运行记录生成 Skill / Agent 改进提案）；可选的会话/压缩状态恢复、原始材料保护、研究者确认类命令的询问、改稿自动备份、草稿与 frontmatter 校验、数据与变量说明缺项提醒（`data_description.py`，只提醒不拦截，也查脚本生成的 Word 稿；手动检查用 `python .claude/scripts/data_section.py <稿件>`）、意图路由提示、脚本自动归入 `09-Code/<语言>/<项目>/`。

它不包含计量软件，也不会擅自运行回归；它确保每项研究遵循“识别先行、数字与引文机械可追溯、研究者把关”的纪律。

## 2. 开始一次会话
```powershell
Set-Location D:\MyVault
claude
```
首次使用先做只读检查：
```text
请读取 CLAUDE.local.md、.claude/ECONOMICS-RESEARCH.md、Meta/vault-map.md、Meta/research-standards.md。
只检查配置与目录，不修改知识库。报告已发现的 Agent、Skills、路径与潜在冲突。
```
再用 `/agents` 确认已安装 Agent，`/skills` 确认已安装 Skill。

## 3. 必装 Skill 速查
| 命令 | 阶段 / 何时用 | 核心产出 |
|---|---|---|
| `/research-question <主题>` | S1：主题收敛为可检验研究问题与 estimand | 候选问题、理想 vs 准实验对比、可行性评估、`PROJECT.md` |
| `/literature-review <范围>` | S2/S9：争论簇文献梳理与三层定位锚点引文登记 | 检索记录、2–4 簇文献矩阵、精确缺口、未核实清单、`citation-map.json` |
| `/theory-modeling <机制>` | S3：形式化建模与竞争性机制推导 | 假设表、逐步推导、比较静态、竞争机制排他推论、简化式映射 |
| `/policy-analysis <政策>` | S3：法律、法规与国家政策文件的效力与时点、规则冲突、受影响主体与政策冲击抽取 | 来源与效力表（含证据等级）、影响渠道、政策冲击识别要素表 |
| `/causal-inference-audit <设计>` | S4：DID/IV/RDD/聚束/SCM 识别审查（侧重设计，回归交 S5） | 识别核查、现代诊断清单、威胁—检验—证伪矩阵、`analysis-plan.md` 与因果措辞强度 |
| `/codebook-audit <数据/项目>` | S5 前置：微观数据字典、跨波次口径漂移、分布/缩尾敏感性与样本筛选瀑布体检 | `data/codebook-audit.md`、审计脚本与样本瀑布表 |
| `/text-as-data <语料/概念>` | S5 前置：政策文件、年报、新闻等文本转为回归变量，含编码手册、盲标验证、冻结后全量与误标处理 | `data/text-labels.md`、标签数据与验证指标 |
| `/econometric-analysis <任务>` | S5：数据审计、计量实现、论文复现与代码审计 | 8 步标准产出与 M1→M6 主表、样本瀑布、`analysis-log.md`、每个规格入 `spec-ledger.json`、机读 CSV 并入簿 `results-ledger.json` |
| `/robustness-audit <项目/设计>` | S5/S6：按识别家族生成系统化稳健性矩阵、HonestDiD/Oster/带宽敏感性边界与规格曲线 | `output/robustness-matrix.md` 并全量入 `spec-ledger.json` |
| `/academic-review <稿件/设计>` | S6/S11：独立对抗审稿（只审不改） | 编辑初审三问 + 规格账本核查 + 编号清单 `F1/M1/m1` + 5 维评分 + 框架锁定检测 + 6 类 AI 失效核查 |
| `/paper-outline <项目>` | S8：把冻结研究产物转为可校验论文架构 | `paper/outline.md`（主张清单、八段引言蓝图、文献布局、图表叙事计划） |
| `/paper-draft <项目>` | S10：成稿（登记模式或在已有稿上直接改） | `paper/draft.md`（只用 `[@key]`、`{{res:id}}`、`<!-- claim -->`）与主张对照表 |
| `/paper-refine <项目>` | S11：清单复核多轮精修（≤3 轮）与外部期刊 R&R 返修 | `paper/versions/`、`reviews.json`、`worklog-vN.md`、`rebuttal-matrix.md` |
| `/paper-polish <稿件>` | S11b：内容定稿后的语言与文风精修（守住引文与数字，其余由 agent 判断；不用于过 AI 检测） | 诊断报告或 `paper/polished.md`、变更报告、`polish check` 不变性核对结果（含否定词与语气） |
| `/replication-package <项目>` | S12：复现包组装与审计（保密数据写获取途径，不入包） | `replication/`（README 四节、主脚本、表图对照）、`package check` 结果 |
| `/research-pipeline <主题/项目>` | S1–S12 全流程编排、恢复进度、关卡与结项知识回流 | 阶段计划、`STATE.json`、质量闭环与 `08-Research-Notes/` 综合页回流 |
| Office 文档 | 默认 pandoc + officecli | `.docx` 用 `pandoc -t gfm` 读入；Word 稿由 `results render` 写到 `_erc-tmp/` 的 `final.rendered.md` 经 `pandoc` 导出（导出后删掉），再用 `officecli validate` / `view issues` 检查、`officecli set` 微调；Excel/PowerPoint 用 `officecli view`；读取文档正文先走 `wiki_lint.py inspect <文件> --extract --out _erc-tmp/<名>.md`（装了可选的 OpenDocKit 时 PDF/Word/PPT/HWP 等自动经它转换，见第 11 节） |
| `/ingest-source <文件>` | 两步摄入 `02-Literature/_sources/` 来源到 wiki | 按 focus（默认取项目研究问题，可指定）先分析停下等确认；确认后写文献卡；同一来源换 focus 重新摄入时只在原卡追加 focus 小节（含 `cite_key`）、关联概念页、刷新双地图；说“学习这篇”走**学习模式**：只记数据、识别与方法、结论三项（`Templates/paper-study.md`），并在对应 `07-Methods/` 方法页与 `05-Areas/<领域>.md` 领域学习页（`Templates/area-page.md`：常用数据 / 识别与方法 / 主要结论 / 争议）各追加一行 |
| `/query-wiki <问题>` | 沿 `index` + `link-map` 枢纽页检索库内证据 | 区分事实与推断的带引用回答，可回存 `query` / `synthesis` 笔记 |
| `/wiki-lint` | 知识库确定性体检、论文指标联动与语义审计 | 断链/孤立页/重名/矛盾/过时/知识回流报告，批准后再修 |
| `/scientific-visualization` | 期刊投稿级 Python 多子图、误差棒与显著性标注 | 顶刊格式 PDF/SVG/TIFF 图件 |
| `/thu-digitizer` | 从图表图片/PDF 校准坐标轴并本地提取可复核数值数据 | 校准提取 CSV/JSON + 残差校验报告 |
| `/rehearse-qa <稿件/PPT>` | 学术报告、组会与学位答辩 Q&A 对抗演练与评分 | 最怕被问清单、分角色逐题演练、`qa grade` 评分报告与宣讲前小抄 |

## 4. 路由与角色映射
收到请求时按序路由：
1. 概念性/事实性短问题 → 直接回答。
2. 单项研究任务 → 先激活对应项目 Skill（含中文意图触发词与 `routing_hint.py` 提示）。
3. 完整研究、多阶段、“继续上次的研究” → `/research-pipeline`。
4. Agent 由 Skill 或 pipeline 在内部按需派出（一次一个）；调用 Skill 即视为授权派出其指定 Agent。
5. 本库内项目 Skill 优先于范围重叠的全局插件技能；研究者显式点名其他技能时以研究者为准。

### 8 角色 + Director 映射
| 角色 | 承担者 | 工具与权限特点 |
|---|---|---|
| Research Director | `/research-pipeline` | 阶段状态机、关卡把控、质量闭环、知识回流 |
| 01 文献研究 | `/literature-review`、`literature-agent`、`/ingest-source` | 读、搜、联网（`redacted`） |
| 02 理论建模 | `/theory-modeling`、`theory-agent` | 读、写、编辑（`verified_only`） |
| 03 数据工程 & 04 计量 & 06 复现 | `/econometric-analysis`、`econometrics-agent`；识别由 `/causal-inference-audit`、`causal-inference-agent` 负责 | 仅 `econometrics-agent` 具备 Bash/PowerShell 执行权限（`raw`） |
| 05 政策与制度 | `/policy-analysis`、`policy-analysis-agent` | 读、搜、联网（`redacted`），内置法律与政策文件冲突处理规则 |
| 07 学术写作 | `/paper-outline`、`/paper-draft`、`/paper-refine`、`/paper-polish`、`paper-writer-agent` | 读、写、编辑（`verified_only`），严格受限于大纲/引文表/结果登记簿 |
| 08 学术审稿 | `/academic-review`、`academic-reviewer`（独立上下文） | 独立上下文、可联网，只出审稿意见、不改稿 |

质量闭环：研究 Agent 提方案 → `econometrics-agent` 执行并入簿 → `academic-reviewer` 独立质疑（只收产物不收推理）→ Director 与研究者决策；存在 Fatal Flaw 不得接受。

## 5. 四层知识架构与论证脊柱（推荐工作流）
目录按**四层知识流 + Meta 控制面**分工（详见 `Meta/vault-map.md`）：
- **Tier 0 原始只读层**：`02-Literature/_sources/`、`03-Data/raw/`、库内既有笔记（文献库/知识库；不移动、不改写，不进双链图）。
- **Tier 1 跨项目复利层**：`02-Literature/`（含 `cite_key` 与 `locator`）、`04-MOC/`、`05-Areas/`（长期职责与主题领域）、`06-Theories/`、`07-Methods/`、`08-Research-Notes/`（`synthesis`/`query`）。
- **Tier 2 项目执行与手稿层**：`01-Research-Projects/<项目>/`（`PROJECT.md` 为唯一进索引/双链图的项目入口；`STATE.json`、`analysis-plan.md`、`analysis-log.md` 与 `paper/` 子目录为项目工作产物，不污染全库双链图与多项目重名检查）、`03-Data/{processed,metadata}`、`09-Code/{stata,python,R}/<项目>/`；结果表与图放 `01-Research-Projects/<项目>/output/{tables,figures}/`，文件名固定不带版本后缀，`paper_tools.py layout check` 只报告放错的位置；出版图样式在 `Templates/plot-style/`（matplotlib、ggplot2、Stata 各一份）。
- **Tier 3 独立交付与归档层**：`10-Writing/`（仅放非完整研究项目的政策简报、书评、讲义与投稿导出包）、`11-Archive/`。

全周期论证脊柱（S1–S12）：
1. **S1 定题**：`/research-question` 锁定问题、estimand、理想 vs 准实验 → `PROJECT.md`。
2. **S2 文献**：`/literature-review` 建 2–4 个争论簇矩阵与精确缺口 → `02-Literature/`。
3. **S3 机制与制度**：`/theory-modeling` 推竞争性假说与简化式映射；`/policy-analysis` 核验法律与政策文件并抽取政策冲击要素。
4. **S4 识别与冻结计划**：`/causal-inference-audit` 产出威胁—检验—证伪矩阵与因果措辞上限 → 冻结 `analysis-plan.md`（切勿跳过）。
5. **S5 实证执行与入簿**：`/econometric-analysis` 按计划跑脚本、记样本瀑布与经济量级 → `analysis-log.md` 并 `paper_tools.py results import` 入簿。
6. **S6–S7 独立审查与裁决**：`/academic-review` 输出 `F1/M1/m1` + 5 维分 + 6 类失效核查 → 研究者决定接受/退回/停止。
7. **S8–S12 论文写作与知识回流**：`/paper-outline`（C1）→ `paper_tools.py cite from-note/add`（C2）→ `/paper-draft`（C3）→ `/paper-refine`（C4）→ 可选 `/paper-polish` → S12 终检、`paper/ai-disclosure.md`（C5）并将综合结论回流至 `08-Research-Notes/` 刷新双地图。

## 6. 知识库维护（可积累的 Wiki）
- **先填 `Meta/purpose.md`**：研究方向、核心问题、范围边界；研究者关键决定记入 `Meta/decisions.md`；对 AI 的纠正（一条一行）记入 `Meta/constraints.md`，所有 Skill/Agent 开工前都会读；同一概念的不同叫法记入 `Meta/aliases.csv`（`canonical,alias`），摄入前先查、`wiki_lint.py lint` 会报疑似重复页。
- **两步摄入（`/ingest-source`）**：原始文件放 `02-Literature/_sources/`，先算 SHA256 去重并输出分析（含拟定 `cite_key` 与拟关联概念页），**等你确认后**才写卡、更新 `Meta/index.md`/`source-registry.md`/`log.md` 并刷新双地图；可一键用 `paper_tools.py cite from-note` 桥接入论文引文表。
- **图谱检索（`/query-wiki`）**：先用 `python .claude/scripts/kb_search.py search --vault . '<关键词>' --expand-links 1` 做全文召回（本地 BM25，无模型无网络；索引随检索自动增量更新；中文词至少 2 字；默认只搜 Tier 1，旧笔记用 `--scope legacy`），再读 `Meta/index.md` 与 `Meta/link-map.md` 枢纽页，沿 `[[双链]]` 展开，回答区分“事实”与“推断”。命中只是线索，必须回到原文核对；命中带 `coverage`（含查询词的比例），整体偏低会给出 `weak match` 提示；中英文同义词记入 `Meta/aliases.csv`，文献卡 `tags` 建议中英文并写，以弥补无向量检索对同义词的弱点。索引在库内 `.erc-index/`（自动忽略，可删除后重建）。
- **证据包与可选语义引擎**：交接给子代理或写作前，用 `kb_search.py context '<任务>' --vault .` 生成证据包：每条是 `路径#起止行`＋从原文读出的摘录（不是摘要），交接只传 ref。可选的本地语义/图引擎（cognee，全部 CPU/GPU 本地模型，不调 LLM、不发遥测）：先 `kb_search.py cognee-index --vault .`，再 `search|context --engine cognee`。只索引 Tier 1（`--scope wiki[,meta]`），永不索引 `_sources`、03-Data、项目草稿与旧笔记；索引在 `.erc-index/cognee/`，可删除重建，笔记变更后 search 会提示 `stale`。若检测到远程 LLM key 或云端地址环境变量，会在进程内清除，保证本地。安装（Python 固定 3.14，PyTorch 只装一个）：`uv venv ~/.erc/cognee-venv --python 3.14`；有 NVIDIA GPU 先装 GPU 版 `uv pip install --python <venv> torch --index-url https://download.pytorch.org/whl/cu130`，再 `uv pip install --python <venv> "cognee[gliner]" --index-strategy unsafe-best-match`；无 GPU 直接装 cognee[gliner]。不装不影响默认引擎。
- **规则记忆（自动存、自动调）**：你在对话里说出长期适用的要求（“以后……都”“优先……”“默认……”“作为规则”等），会自动记入 `Meta/memory/writing-rules.md` 并告诉你编号；写引言、数据、设计、结果、图表等部分或载入相应 Skill 时，只调出对应的规则，同一会话每条只出现一次，压缩后重新调出。你定的规则优先于 ERC 自带规则（`rule-memory.md`）。说“列出规则”“删除规则 R3”即可管理；针对某一段、某张表的一次性要求、提问和含密码的句子不记。
- **记忆分工**：`Meta/memory/` 是唯一正本（研究者画像、规则、已确认经验）；cognee-memory 插件是每台机器各自的会话回忆（派生物，不入库、不当事实）；cognee 图索引只是检索加速。不设第三层记忆；冲突时以 `Meta/memory/` 与原文为准。
- **体检与双地图（`/wiki-lint`）**：`python .claude/scripts/wiki_lint.py lint --vault .` 与 `map --vault .` 生成 `Meta/folder-map.md`、`Meta/link-map.md` 并刷新 `CLAUDE.local.md`/`AGENTS.md` 中的 `ERC:MAP` 区块；自动排除库根目录既有笔记、`paper/versions/` 与项目过程稿的孤立/重名噪音。

## 7. Hooks（可选，`-WithHooks` 启用）
合并进 `.claude/settings.json`（合并前备份、幂等、非法 JSON 拒绝改动；需要 PATH 中有 `python`）：

| Hook | 事件 | 作用 |
|---|---|---|
| `session_context.py` | SessionStart（含 startup / resume / compact；agy 新会话同样生效） | 零 LLM 额度注入当前活跃项目阶段、缺口数、未填 `Meta/purpose.md` 提示，以及 `Meta/memory/` 中 frontmatter 标 `inject: true` 的文件（默认 `MEMORY.md`、`rules.md`）的有效内容（≤3 KB；空模板时静默） |
| `protect_raw.py` | PreToolUse（Write/Edit/Bash/PowerShell） | 弹窗请研究者确认后才覆盖/修改 `03-Data/raw` 与 `02-Literature/_sources` 中已存在文件（允许 Write 新建导入） |
| `routing_hint.py`（`[design]` 行） | UserPromptSubmit | 提到研究设计、回归、DID、RD、合成控制（或在 S4/S5 说“继续”）时，要求先读设计手册和对应模板并向研究者说明；只提示，不拦截 |
| `orchestrator_guard.py` | PreToolUse（Agent/Task/Bash/PowerShell/Write/Edit） | 派 Agent 不拦截，只记录到 run ledger；直接编辑 `citation-map.json`、`results-ledger.json`，以及 `cite confirm`、`results confirm|waive`、`cite zotero-note --yes`，弹窗由研究者放行或拒绝 |
| `validate_frontmatter.py` | PostToolUse（Write/Edit） | 检查写入 `.md` 的 YAML frontmatter 是否闭合、有无 Tab（反馈修正，不撤回） |
| `validate_paper.py` | PostToolUse（Write/Edit） | 写入 `01-Research-Projects/*/paper/*.md` 后立即告警未知 `[@key]` 与未知 `{{res:id}}` |
| `data_description.py` | PostToolUse（Write/Edit）、Stop | 稿件（`paper/` 下的 `.md`、`.docx`）的数据、变量与样本小节缺少处理细节（匹配、逐步筛选数、变量公式、缺失值、异常值、平减、对数零值、跨轮口径、权重、变量定义与测量的文献依据等），或结果小节没有引文、逐段念表时提醒研究者和 Claude；另提醒：文内引文没按“句中 Name（year）、句末（Name，year）”书写（`--cites` 可手动查）；工具变量结果没给第一阶段 F 或合格检验；检验表里有不合格项（收工时提示，按 `iv-remedies.md` 逐项补救，含 Heckman 自选择与内生转换模型）；研究设计的公式没编号，或图表注释没写估计的是哪个公式；程序里新增回归时先看必要性（项目首批回归不提醒，同一文件每天一次）；收工时图表比稿件新，提醒同步正文；润色稿缺对照表或审计报告。提醒直接显示给研究者；按关键词和文件时间判断，只提醒不拦截，同样的缺项只提醒一次 |
| `route_code.py` | PreToolUse（Write；仅 Claude Code） | 新建 `.do/.ado`、`.R/.Rmd`、`.py/.ipynb` 脚本时自动改写为 `09-Code/<stata\|R\|python>/<项目>/…`（项目取自 `01-Research-Projects/<项目>/` 路径，或唯一进行中的项目）并提示模型新路径；项目无法判断则弹窗询问；`.claude`/`.agents`/`_*`/`thesis`/`Meta`/`03-Data`/`<项目>/replication/` 与已存在文件不动；研究者可用 `ERC_ALLOW_ANY_CODE_PATH=1` 跳过；Edit 与 Bash 写文件不拦截 |
| `require_outline.py` | PreToolUse（Write/Edit/MultiEdit；agy 同样生效） | 修改已有的 `paper/outline.md`、`draft*.md`、`polished.md`、`final.md` 前自动备份到 `paper/versions/` 并记 `change-log.md`；不提醒、不拦截；异常输入 fail-open |
| `routing_hint.py`（`[step]` 行） | UserPromptSubmit、PostToolUse（Skill；仅 Claude Code） | 每一步写明同时调用哪些 Skill / Agent、做完接哪一步；只说“继续”“按建议推进”时按活跃项目的当前阶段给出；Skill 载入后再提示一次，由此逐步衔接。衔接表是 `routing-triggers.json` 的 `handoffs`，可自行增改；只提示，不拦截 |
| `routing_hint.py` | UserPromptSubmit（agy 为 PreInvocation） | 按 `routing-triggers.json` 注入匹配 Skill 的确定性路由提示；研究类提问另按 `Meta/thinking-paradigms.md` 的触发词自动注入若干（通常不超过 3 个）不同领域的思维范式；`capabilities` 列表里的 MCP / CLI / 插件（如 `statspai`、`context7`、`playwright-cli`）只在提示词匹配且本机已装时提示可用，只读名称、不输出配置（不阻断） |
| `orchestrator_record.py` | SubagentStart / SubagentStop | 将 Agent 派出起止追加记录至 `Meta/run-ledger.jsonl`（不存消息正文） |

**局限**：对 Bash/PowerShell 仅做关键字启发式识别，无法覆盖所有 shell 写法；异常输入 fail-open。无人应答的运行（如 `claude -p`）中弹窗等于拒绝；agy 没有等价的强制弹窗，`protect_raw` 在 agy 仍直接拒绝。Hooks 是安全增强层而非沙箱，Git 与备份仍不可替代。

## 8. 编排层：状态、关卡与恢复
- 常用命令（库根目录）：
  - `python .claude/scripts/orchestrator.py status`（项目进度）
  - `python .claude/scripts/orchestrator.py next`（当前阶段缺口与上次失败原因）
  - `python .claude/scripts/orchestrator.py verify`（检查退出条件与机械检查项）
  - `python .claude/scripts/orchestrator.py log -n 20`（最近派出与关卡记录）
  - `python .claude/scripts/orchestrator.py current`（显示并核对各项目的现行清单 `CURRENT.md`；`--init --project <项目>` 新建。会话开始时自动载入）
  - `python .claude/scripts/orchestrator.py cleanup`（只读列出旧稿、临时文件，以及已放弃、重复、带版本后缀、没被引用的程序；确认后用 `--archive` 归档，`--restore` 移回）
  - `python .claude/scripts/orchestrator.py links`（跨阶段衔接：假说是否都有机制与检验行、计划的规格是否已登记、主张证据是否在结果登记簿、假说是否落到主张；只提示，`--strict` 有缺口退出 1）
- **关卡由研究者决定**：`gate --decision pass|revise|return|stop --note "…"` 由研究者表态后记录；未满足的退出条件会列出并写入回执与账本，不拦截；S4、S7、S8、S12 通过时建议加 `--unchecked "本次检查没有覆盖的一件事"`，原则见 `Meta/collaboration-protocol.md`；Agent 失败用 `fail` 记录（`revise` 清零）；残留运行记录用 `recover` 清理；`enforce on|off` 为旧脚本保留，已无作用。

## 9. 论文写作工具链（`paper_tools.py`）
1. **大纲（S8）**：`/paper-outline` 生成含主张清单与八段引言蓝图的 `paper/outline.md`。
2. **结果入簿（S5/S8）**：`paper_tools.py results import <csv> --prefix <proj.t2>` 或 `results register`；若为保密行政微观数据/官方年鉴手工摘录而无法提供库内源文件，用 `--no-source-reason "…"` 做“诚实空值”披露（与 `--source` 互斥）。每跑一次估计（含不报告的）先 `spec log --id <proj.sN> --purpose baseline|robustness|… [--planned]`，登记结果时加 `--spec <proj.sN>`；`spec summary` 报告试了多少、报告多少、非预设被报告的规格与选择性报告信号（S5 关卡机检 `specs_logged`）。**结果可重复**：`results import` 时加 `--data <输入数据> --software "Stata 18 MP" --seed N` 记下运行配方；`results verify --prefix <proj.t2>` 重读输出文件并核对数据 SHA256，`--rerun` 先列出要运行的脚本，研究者同意后加 `--yes` 才真正重跑（`.do` 用 Stata，可设环境变量 `ERC_STATA`；`.R` 用 Rscript；`.py` 用 Python），结果分 `reproduced`（重跑后一致）/ `matches_output`（只与现有输出文件一致，未重跑）/ `within_tolerance` / `different` / `unverifiable`；手填数值须研究者 `results confirm --id … --note …`，保密数据无法重跑时由研究者 `results waive --id … --reason …`（S5 只提示，S12 机检 `results_reproduced` 阻断）。**跑完一轮后刷新**：整批重跑脚本前 `results refresh --mark`，跑完后 `results refresh`：变动的数值写回登记簿（旧值留在 history，复现与确认状态清空），新单元格自动登记，来源已消失的条目无人引用则删除、仍被稿件引用则标 `stale` 并列出位置（退出码 1）；本次未重新生成的表图移入 `_erc-trash/<时间>/`，登记的输出文件与稿件引用的图只报警不移动；`--dry-run` 只报告。**已有稿件补链接**：`results link <稿件> --prefix <proj.t2>` 生成对照表，只有系数与标准误同时对上才自动填 `choice`，其余由研究者核对后填写，再加 `--apply <对照表>` 写入占位符（渲染结果与原稿不同则拒绝写入）；标准误写 `{{res:id:se3}}`。多个会话可同时登记，写入会排队。对数因变量系数写 `{{res:id:pct}}`，渲染为 $(e^b-1)\times100$；`results check` 会提示把系数直接写成百分比的误写。
3. **引文管理（S9）**：
   - 从知识库文献卡直接桥接：`paper_tools.py cite from-note 02-Literature/<卡片>.md`；
   - 手动新增：`paper_tools.py cite add --key k --title "…" --year Y --locator "p.12, Table 2" --claim-scope "…" [--doi D | --type chinese | --type legal --doc-no … --effective …]`；
   - 核验规则：标题规范化后须完全一致，并核对第一作者姓氏与年份；Crossref 不可用时注明“暂不可用”而不判为不存在；`cite retraction` 按 DOI 重查撤稿（撤稿与恢复先后无法确定时记为 disputed），已撤稿文献在 `cite check` 中报错。
   - 人工确认：`paper_tools.py cite confirm --key k --note "…"`（只能由研究者自己执行；也用于说明为何仍引用已撤稿文献）；导出 BibTeX：`cite bib -o paper/citations.bib`。
   - 随机抽查（S9、S12）：`cite sample --n 3`、`results sample --n 2`，打印 seed 可复现，研究者对照原文核对。
   - **zotero-cli（可选，省上下文）**：`uv tool install zotero-mcp-server` 后在 Zotero 打开 *编辑 → 设置 → 高级 → 允许此计算机上的其他应用程序与 Zotero 通信*，运行 `zotero-mcp install-skill --target claude-user`，Claude Code 用 Skill + CLI 读库，不需要配置常驻 MCP。用 `zotero-cli --json get recent --limit 1` 验证；报 `No such command` 是命中了同名的其他包，改用完整路径。系统代理下手动测本地端口要加 `curl --noproxy '*'`。研究库内改库命令与 `authorize-local` 会弹窗确认；库外没有这层拦截。
   - **EndNote / Zotero 互通**（引文表仍是唯一依据，导入条目一律 `unverified`，中文条目为 `manual`）：
     - 导入：EndNote 选 *Reference Manager (RIS)* 或 BibTeX 导出，Zotero 选 RIS / BibTeX / CSL JSON 导出，然后 `paper_tools.py cite import 文件 [--dry-run] [--attach] [--pdf-dir DIR]`；同一 DOI 或同标题同年份自动跳过重复，`--replace` 才覆盖；GBK 编码的导出文件自动识别。
     - 每条新条目自动生成 `02-Literature/<key>.md` 文献笔记（含 `cite_key`、摘要、`verification: unverified`），并登记到 `Meta/index.md` 与 `Meta/log.md`；`--attach` 把 PDF **复制**到 `02-Literature/_sources/` 并写入 `sha256`（EndNote 的 PDF 在 `库名.Data/PDF`，用 `--pdf-dir` 指向它；Zotero 导出时勾选 *Export Files* 即可按相对路径找到）。
     - 本机 Zotero 实时拉取：Zotero 7 勾选 *设置 → 高级 → 允许此计算机上的其他应用程序与 Zotero 通信*，运行 `paper_tools.py cite zotero [--collection KEY] [--limit N]`（只含元数据，仅发 GET 请求）；网络库用 `--user ID` 或 `--group ID`，API 密钥只放环境变量 `ZOTERO_API_KEY`，不写进笔记；`--offline` / `ERC_OFFLINE=1` 下只允许本机。
     - 搜索与单条：`cite zotero --query "关键词" --list` 只列出匹配项；`--query` 去掉 `--list` 即导入匹配项；`--item KEY` 拉取单条；加 `--notes` 把该条目在 Zotero 里的笔记以引用块追加到文献笔记（只读来源）。导入的条目会记录 `zotero_key`。
     - 打开 PDF：`cite open KEY` 用系统阅读器打开 `_sources/KEY.pdf`（`--print` 只打印路径）。
     - 回写笔记：`cite zotero-note KEY --user ID` 先预览，确认后加 `--yes`，把文献笔记里**已填写**的各节作为一条**新的子笔记**写进 Zotero（标签 `erc-exported`；需有写权限的 `ZOTERO_API_KEY`；只新增，不改、不删已有条目；同一文献已回写过则跳过；`--yes` 只能由研究者自己执行）。
     - 上述 Zotero 命令行思路参考 jbaiter/zotero-cli（MIT；query / read / add-note），本项目以标准库重写，未复制其代码，也不依赖 pyzotero 与 pandoc。
     - 导出：`cite ris -o refs.ris`（EndNote / Zotero 导入，带 BOM 以保证中文）、`cite csl -o refs.json`（Zotero / Word / Pandoc）、`cite bib -o refs.bib`。
     - 法规类条目需要文号与生效日期，导入时会跳过并提示改用 `cite add --type legal`。
4. **成稿与主张审计（S10）**：`cite check`、`results check`、`claim check`（核对 `locator` 锚点、大纲主张覆盖度与因果动词越界）、`questions`、`report`。
5. **精修、审稿复核与润色（S11/S11b）**：`refine start` → `academic-reviewer` 基线评审 → `paper_tools.py review verify --review <报告> --manuscript <稿件>`（NFC 核对审稿原文引述 + Crossref 核验审稿推荐文献存在性）→ `refine record`（复评强制 `--carried-*`/`--new-*`）→ 内容定稿后可选 `/paper-polish`（`polish scan` 扫描 `Meta/ai-tells.json`，`polish check --before 原稿 --after 润色稿` 证明数字/引文/标记/否定词全不变，语气变强时告警）。
6. **复现包（S12）**：`/replication-package` 组装 `01-Research-Projects/<项目>/replication/`，`paper_tools.py package check <目录> [--fix]` 审计 README 四节、主脚本、绝对路径、隐藏字符与 Office 作者元数据（`--fix` 用于双盲清理）；S12 关卡机检 `package_ready`。

## 10. 多平台与跨系统支持（Windows 11 / macOS；Claude Code / Antigravity `agy` / Codex CLI）
- **跨系统安装**：Windows 11 使用 `Install-EconomicsResearchCrew.ps1`（或 `python tools/erc_cli.py`）；macOS / Linux 使用 `./install.sh --vault ~/MyVault [--platform all] [--with-hooks]`（自动将 hooks 里的命令适配为 `python3`；Windows 11 优先用 `py -3`，无 py 启动器时回退 `python`，以避开 Microsoft Store 的 `python` 占位程序）。
- **多 CLI 自适应**：`-Platform auto` / `--platform auto` 自动检测本机 CLI，也可用 `claude` / `agy` / `codex` / `all` 指定；`payload/.claude/` 是唯一源。
- **一次升级多个库**：`python tools/erc_cli.py update-all --root <上级目录> [--dry-run]` 对该目录下每个含 `.erc-installed.json` 的直接子目录执行 `install --update --with-hooks --platform auto`；你改过的 `.claude/`、`.agents/` 文件不覆盖、只列出（单库用 `install --update --keep-edited`），一个库失败不影响其余。
- **上游自适应追踪**：运行 `python tools/check_upstreams.py check`（或 macOS `./install.sh check-upstreams`）按各上游的能力映射表检测 `academic-research-skills`、`paper-orchestra`、`obsidian-second-brain`、`research-superpowers` 的新版本，输出原生适配简报（零 LLM 额度，只借设计模式，不拷贝代码）。GitHub Actions 每周一自动运行，有更新时开 issue。采纳始终由研究者审阅后原生重写；完成后用 `mark-audited --repo <名称> --sha <sha> [--tag <tag>]` 推进基线。
- agy 与 Codex 共用根目录 `AGENTS.md`（自包含 `ERC:BEGIN…ERC:END` 区块，压控在 ≤24,000 字节上限内）、`.agents/skills/`、`.agents/agents/`、`.agents/scripts/`。安装器在纯 agy/Codex 环境下也会自动调用 `.agents/scripts/wiki_lint.py map` 生成双地图。
- 修改库内 `CLAUDE.local.md` 或 `.claude/ECONOMICS-RESEARCH.md` 后，运行 `.\Sync-AgentsMd.ps1 -VaultPath <库>` 同步 `AGENTS.md` 区块（`-Check` 只查不写）。
- agy 在 `-WithHooks` 下安装 `protect_raw.py`（放行时返回 `ask`，不自动批准）、`require_outline.py`、`routing_hint.py` 与 `session_context.py`（SessionStart：注入活跃项目状态与 `Meta/memory/`）；Codex 无 hook，原始材料只读靠规则约束。

## 11. 自定义、扩展与常见问题
- **自定义**：修改 `.claude/agents/*.md`、`.claude/skills/<name>/SKILL.md`、`Meta/style-guide.md`、`Meta/ai-tells.json` 后运行 `Test-EconomicsResearchCrew.ps1` 检查结构。升级用 `-Update`：未改过的 ERC 文件就地更新、不留备份；你改过的规范与模板不覆盖，只在控制台列出；账本（`Meta/index.md`、`log`、`decisions`、`memory/` 等）从不改动。
- **`-WithExtras`**：可选安装 `payload-extras/` 中的本地自用第三方 Skill（只新增、不装 MCP、未经审计；其中含 4 个上游未附许可证、仅供本机自用的绘图/制表 Skill：`publication-chart-skill`、`econ-visualization`、`copyplot`、`tikz`），使用规则见 `payload-extras/README.md`；与必装 Skill 重叠时必装 Skill 优先。
- **搭配 Agentero 读文献（可选）**：[Agentero](https://github.com/poco-ai/agentero)（MIT）是本地 PDF 阅读与批注工作台。**不要用它打开研究库**：它会在库里建 `papers/`、`.agentero/`，与四层目录冲突。做法是另建一个阅读库（如 `D:\agentero-vault`），在那里读 PDF、批注、导入 Zotero；读完后 ① PDF 交 `/ingest-source` 两步摄入（进 `02-Literature/_sources/` 并登记 SHA256），② 题录用 `agentero paper export --format bibtex`（或 `--format text --style gbt7714`，均离线）导出，再 `paper_tools.py cite import <文件> --dry-run` 预览后导入，条目照常 `unverified`、核实或 `cite confirm` 后才能引用。若想让 Claude Code 只读查询阅读库里的批注与笔记，可自行添加其 stdio MCP（安装器不配置）：`claude mcp add agentero -- agentero mcp serve --vault D:\agentero-vault`；在 Agentero 的 设置 → 通用 → MCP 中把“读取全文”“修改知识库”“联网”三个开关保持关闭；它的 S3/WebDAV/Git 同步只能用于阅读库，永不指向研究库。上游追踪清单见 `tools/upstreams/agentero.json`。
- **搭配 OpenDocKit 转换文档（可选）**：[OpenDocKit](https://github.com/hyeonsang010716/OpenDocKit)（MIT）把 PDF、Word、PPT、HWP、ODF、RTF、EPUB、旧版 `.doc/.ppt/.xls` 等转成带页码的文本。ERC 核心仍零依赖，只以独立子进程调用它的命令行，不 import、不分发其代码；没装时行为不变。安装（Windows PowerShell）：`uv venv $HOME\.erc\opendockit-venv --python 3.14`，再 `uv pip install --python $HOME\.erc\opendockit-venv opendockit==0.4.4`（macOS/Linux 把路径换成 `~/.erc/opendockit-venv`）。装好即自动生效：`wiki_lint.py inspect` 先查环境变量 `ERC_OPENDOCKIT`（路径，或 `off` 禁用），再查 `~/.erc/opendockit-venv`，最后查 PATH；`--out` 把全文写到文件，只在终端留元信息；提示词里出现文档文件名时 hook 会提示这条用法。离线与隐私：默认离线、本地运行，ERC 从不传 `--describe`、`--transcribe`、`--refine-*`（这些会上传文件并付费）。引擎失败或超时会在输出的 `fallback`/`error` 里写明原因，`.pdf/.docx/.pptx` 回退内置解析。引擎的 `warnings`（如部分页只按纯文本读）原样列出。例外：`.xlsx` 不走引擎，仍用标准库读取以保留原始数值；`.xls/.ods` 经引擎只得“显示值”（如 `$120k`、`46.4%`）且默认略去隐藏表，用于计算须读原文件。PDF 里的表格数字与公式写入卡片前须回原页核对。上游追踪清单见 `tools/upstreams/opendockit.json`。
- **`-WithUpstream`**：需同时指定 `-RepoUrl`，在隔离目录构建，不自动导入会冲突的上游 dispatcher。
- **验证回归**：运行 `pwsh -NoProfile -File tests\run.ps1` 与 `powershell -NoProfile -File tests\run.ps1`（全在临时目录运行，不触碰真实知识库）。
- **Windows 实战注意（来自真实项目）**：① Windows PowerShell 5.1 里不要用 `&&` 串联命令，改用 `;`；含复杂引号的 Python 逻辑写成独立 `.py` 脚本再执行，不在命令行里内联拼接。② `Set-Content -Encoding UTF8` 在 5.1 下会写入 BOM，Stata 批处理会在首行报错；生成 `.do` 用 Python `open(..., encoding="utf-8")` 无 BOM 写入。③ Stata 导出的含中文 CSV 常为 GB18030，入簿前先转为无 BOM UTF-8，否则 `results import` 解码失败。④ `protect_raw` hook 按命令字符串同时匹配“删除动词”和受保护目录名；整理旧稿时对核心目录用 `Move-Item` 归档到 `11-Archive/`，与对 `09-Code/`、`03-Data/processed/` 的删除分成两次独立命令。
- **库内自改与重装**：库里改过的 SKILL.md 等程序文件，`-Update` 会直接换成新版（不留备份）；CLAUDE.local.md 换成新模板（库根 CLAUDE.md 归你，ERC 不改写；旧库里 ERC 生成的 CLAUDE.md 在首次 -Update 时迁移），你加的行自动保留在“本地补充”一节；AGENTS.md 只更新 ERC 区块。本地定制请在 `Meta/decisions.md` 记一笔，原文件旁不会留 `.new`/`.bak`。中间文件放 `_erc-tmp/`、用完即删，见 `Meta/collaboration-protocol.md` §5。
- **旧版目录改名**：旧库的 `03-Literature`、`06-Data`、`MOC`、`02-Areas`、`04-Theories`、`05-Methods`、`07-Code`、`09-Writing`、`10-Archive` 现依次为 `02-Literature`、`03-Data`、`04-MOC`、`05-Areas`、`06-Theories`、`07-Methods`、`09-Code`、`10-Writing`、`11-Archive`。安装器遇到旧目录不会在旁边另建新目录，只提示迁移；保护钩子与 deny 规则对新旧名都生效。迁移：`python tools/migrate_layout.py <库路径> --rename-dirs`（先试运行，列出改名与将改写的文件），确认后加 `--apply`（原件备份到 `_erc-backups/`，写入 `Meta/log.md`），再 `--check`。原始数据与 `_sources/` 内容不改写。
- **卸载**：不提供自动卸载，按 README 文件清单手动删除。安装器不生成备份目录。
