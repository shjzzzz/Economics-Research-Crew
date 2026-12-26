# Economics Research Crew

面向**经济学、管理学、财政学、社会学等实证社会科学**的通用 AI 科研协作与论文写作系统，不绑定具体研究主题。它把研究者的一句话，经意图路由送进 S1–S12 的论证脊柱，一路走到终稿、复现包与投稿前审稿；每个阶段的产物都由确定性脚本做机械检查，再由研究者在关卡拍板。

支持 **Windows 11 与 macOS / Linux**，自适应 **Claude Code、Antigravity CLI（`agy`）与 Codex CLI**；零外部 Python 依赖，不覆盖既有配置，不自动运行任何回归。

---

## 全景图：从研究者提问到终稿审稿的一张网

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/architecture.svg">
  <img alt="Economics Research Crew — 从研究者提问到终稿审稿的一张网" src="docs/architecture.svg">
</picture>

> 上图为矢量动态图，随深/浅色主题切换。交互版 [docs/architecture.html](docs/architecture.html)（或[在线预览](https://htmlpreview.github.io/?https://github.com/shjzzzz/Economics-Research-Crew/blob/main/docs/architecture.html)）提供 4 个聚焦视图：**一张网**、**主线 A 证据面**、**主线 B 实证面**、**共享账本·关卡·验证**；点击节点可跳转到源码行，并可导出 PNG / SVG / WebM。

---

## 一、设计哲学与主线：一张网、两条主线、四个接口

> **设计哲学（详本见 [payload/Meta/philosophy.md](payload/Meta/philosophy.md)）**：以**康德三大批判**与**丹尼尔·卡尼曼《思考，快与慢》及前景理论**为总指导思想——用《纯粹理性批判》划定经验事实与推论的界限（账本溯源、证据不足时如实说明）；用《实践理性批判》将约束拉到最低（只保留数据与真实性三项保护：原始层与保密数据、引文数字真实可复现、研究者亲自核对的记录由研究者作出）；以**《判断力批判》的“反思判断力”**为核心枢纽，把机械规则交给确定性脚本（规定判断力），把理论创造与论证张力还给研究者；用**双系统分工**（低摩擦提示与章节证据包服务系统 1，冷上下文独立审稿、`--unchecked` 盲区与规格账本激活系统 2）与**前景理论非对称防损**（不可逆损失零容忍、以基线为参照点可衡量演进）统摄全部人机协作细节。

本项目不是 Skill 合集，而是一条从输入到终稿的连通链路。设计只沿两条主线展开，其余能力都挂在这两条线上：

| 部分 | 做什么 | 落在哪里 |
|---|---|---|
| **入口** | 研究者一句自然语言 → `routing_hint` 匹配 18 组触发词 → 单项任务激活 `/skill`，多阶段任务走 `/research-pipeline` | `CLAUDE.local.md`、`.claude/routing-triggers.json`、`hooks/routing_hint.py` |
| **主线 A · RAG-wiki 证据面** | 两步摄入写入 wiki → `kb_search` 本地全文召回 → `/query-wiki` 带锚点问答、`/literature-review` 引文核验 → 把 `cite_key` 与 `locator` 送进设计与写作 | `/ingest-source`、`/query-wiki`、`/wiki-lint`、`kb_search.py` |
| **主线 B · AERS 实证面** | 冻结分析计划 → 按计划估计，每个规格登记入账 → 独立审稿查“试了多少、报告多少” → 只用已登记的数与引文写作 → 复现包与投稿前审计 | S1–S12 的 Skill 与专业隔离 Agent |
| **共享账本** | 两条主线之间只通过账本交接：`results-ledger.json`（`{{res:id}}`）、`spec-ledger.json`（每个规格）、`citation-map.json`（`[@key]` + 定位锚点）；账本也进入 `kb_search` 索引 | `Meta/` |
| **阶段关卡** | 上一阶段的产物变成下一阶段的机械检查；未满足的退出条件会列出并记录，由研究者 `gate` 拍板 | `orchestrator.py`、`paper_tools.py stage_check`、`orchestrator_guard` hook |
| **验证层** | 逐环检查这张网是否连通，并用正反例证明评分细则能区分对错；全部离线、不耗额度 | `tests/evals/run_evals.py`、`kb_search.py eval`、`tests/run.ps1` |

### 关卡机检一览

| 阶段 | 机械检查 | 检查内容 |
|---|---|---|
| S5 实证执行 | `specs_logged`（`results_reproduced` 仅提示） | 规格账本非空（每次估计都登记，含不报告的），且登记结果的 `--spec` 不指向不存在的规格；结果可重复检查在 S5 只提示不阻断 |
| S8 论文大纲 | `no_open_questions` | 不留未答的 `⟦问：…⟧` |
| S10 / S11 成稿与精修 | `citations_resolved`、`results_linked`（`format_clean` 仅提示） | 引文都在引文表中，数字都来自结果登记簿、手写显著性与登记值一致，正文没有误排成标题、没有星号与括号显著性、表注显著性说明只写一次（加“（下同）”），脚注编号完整 |
| S12 终检 | 以上全部 + `citations_verified`、`claims_aligned`、`package_ready`、`results_reproduced` | 引文已核实、主张与大纲一致、复现包审计通过（README 四节、主脚本、无绝对路径与隐藏字符、无 Office 作者元数据）；正文每个 `{{res:id}}` 经 `results verify --rerun` 重跑后一致、输入数据 SHA256 未变，手填数值由研究者 `results confirm`，保密数据由研究者 `results waive` |

---

## 二、主线 B：经济学论文全周期论证脊柱（S1–S12）

| 阶段 | 负责 Skill | 内部 Agent | 核心产出 | 研究者关卡 |
|---|---|---|---|---|
| **S1 问题** | `/research-question` | — | `PROJECT.md`（问题、estimand、理想 vs 准实验、可行性） | 问题与 estimand 是否确定？ |
| **S2 文献** | `/literature-review` | `literature-agent` | 2–4 个争论簇文献矩阵、精确缺口、未核实清单 | 缺口是否真实、文献是否遗漏？ |
| **S3 机制与制度** | `/theory-modeling` + `/policy-analysis` | `theory-agent`、`policy-analysis-agent` | 竞争性假说与简化式映射；权威法源（含冲突适用）与政策冲击要素 | 假说能否推出？法源与冲击时点是否核实？ |
| **S4 识别设计** | `/causal-inference-audit` | `causal-inference-agent` | 威胁—检验—证伪矩阵、冻结 `analysis-plan.md`、因果措辞上限 | 识别假设是否可辩护？计划是否冻结？ |
| **S5 实证执行** | `/econometric-analysis` | `econometrics-agent`（唯一 Bash/PowerShell） | 8 步标准产出与 M1→M6 主表、样本瀑布、`analysis-log.md`、每个规格入 `spec-ledger.json`、结果入簿 `results-ledger.json`（机检 `specs_logged`） | 是否按计划执行、记录偏离并完成入簿？ |
| **S6 独立审查** | `/academic-review` | `academic-reviewer`（独立上下文） | 编辑初审三问 + 规格账本核查 + 已读清单 + `F1/M1/m1` + 5 维分 + 分配归宿 + 框架锁定 + 6 类 AI 失效 | 独立审查意见是否完整汇报？ |
| **S7 决策** | `/research-pipeline` | Research Director + 研究者 | 接受进入写作 / 退回某阶段 / 停止 | 致命问题是否解决？（`--fatal-resolved`） |
| **S8 论文大纲** | `/paper-outline` | — | `paper/outline.md`（主张清单、八段引言蓝图、文献布局、一表一问） | **C1**：论证脊柱与主张清单是否确定？ |
| **S9 引文核验** | `/literature-review` + `paper_tools cite` | — | `Meta/citation-map.json`（Crossref/人工确认 + `locator`）、`citations.bib` | **C2**：引文核验与定位锚点是否可接受？ |
| **S10 受限成稿** | `/paper-draft` | `paper-writer-agent` | `paper/draft.md`（仅 `[@key]`、`{{res:id}}`、`<!-- claim -->`）与对照表 | **C3**：主张覆盖度与经济量级是否准确？ |
| **S11 精修与润色** | `/paper-refine`（+ 可选 `/paper-polish`） | `paper-writer-agent` + `academic-reviewer` | `review verify` 预检、`versions/`、`reviews.json`、`rebuttal-matrix.md`、`polished.md` | **C4**：精修结果与可选润色（`polish check`）是否可接受？ |
| **S12 终检回流** | `/research-pipeline` + `/replication-package` | Research Director + 研究者 | `paper/final.md`、`paper/ai-disclosure.md`、`replication/` 复现包（机检 `package_ready`）、6 类失效清零、`synthesis` 回流 | **C5**：投稿前清单、复现包与知识回流是否完成？ |

---

## 三、主线 A：RAG-wiki 证据面

| Skill / 工具 | 用途 | 核心机制 |
|---|---|---|
| `/ingest-source` | 两步摄入 `02-Literature/_sources/` 来源 | SHA256 去重 → 按 focus（默认项目研究问题）先分析并停下等确认 → 写文献卡（中英双语 tags，提议 `aliases.csv` 同义词）；换 focus 重摄入只追加小节；说“学习这篇”走学习模式：只记数据 / 识别与方法 / 结论（`paper-study.md`），并追加到方法页与 `05-Areas/<领域>.md` 领域学习页 |
| `kb_search.py` | 全库本地全文召回 | SQLite FTS5 + BM25、中文 bigram、同义词展开、`--expand-links` 沿双链扩展；每条命中带锚点与 `coverage`，弱匹配会提示；结果与规格账本也可检索（`--scope meta`）；`eval` 计算 recall@k 与 MRR |
| `/query-wiki` | 基于知识库与决策记录作答 | 先召回、再读 `Meta/index.md` 与枢纽页、沿 `[[双链]]` 展开；命中只是线索，结论回到原文核对，零命中即答“库内证据不足” |
| `/wiki-lint` | 知识库确定性体检与语义审计 | `wiki_lint.py lint/map` + `paper_tools.py report` + 矛盾/过时/知识回流检查（批准后再修） |

S12 结项后，关键发现经研究者同意写回 `08-Research-Notes/`（`type: synthesis`），下一个项目从更厚的证据面起步。

---

## 四、确定性工具链与 Hooks

| 工具 / Hook | 核心命令或触发时机 | 解决的问题 |
|---|---|---|
| `orchestrator.py` | `init / status / next / artifact / verify / gate / fail / recover / enforce / log / trace / links` | 机读项目状态机（`STATE.json`）与追加式运行账本（`Meta/run-ledger.jsonl`）；关卡仅由研究者决定；`links` 按编号核对跨阶段衔接（假说 H# → 机制 M# → 分析计划检验行与规格 id → 大纲主张 C# → 结果登记簿 → 正文 `{{res}}`），默认只提示，`--strict` 有缺口退出 1 |
| `evolve.py` | `report [--since] [--json] [--write]` | 从本库运行账本（Agent 失败与耗时、关卡强制放行与退回、复核结果、规格与引文状态、精修回退）、研究者纠正（`Meta/memory/lessons.md`、`rules.md`、`Meta/constraints.md`，按路由触发词归到 Skill）与 `layout check` 生成 Skill / Agent 改进提案；不调用模型，默认只读，`--write` 存 `Meta/evolution/<日期>.md`；样本不足的信号只列“数据不足”；提案经研究者审阅后才改 |
| `paper_tools.py` | `cite (add/from-note/import/zotero/zotero-note/open/verify/confirm/check/bib/ris/csl)`、`results (register/import/refresh/verify/confirm/waive/render/check)`、`spec (log/summary)`、`claim check`、`review verify`、`refine (start/record/status)`、`polish (scan/check)`、`format check`、`data (status/record)`、`package check`、`layout check`、`questions`、`report` | 引文与数字机械溯源、EndNote / Zotero 互通（RIS / BibTeX / CSL-JSON 导入导出，Zotero API 只读拉取，导入一律 `unverified`）、`--no-source-reason` 诚实空值、大纲主张覆盖度审计、NFC 审稿引述与推荐文献存在性核验、润色零内容变更证明（含否定词与语气强弱）、规格账本（试了多少 vs 报告多少，选择性报告信号）、结果可重复核对（每个数记下输出文件、单元格、输入数据 SHA256、软件与种子；`results verify` 重读输出，`--rerun --yes` 经研究者同意后用 Stata / R / Python 重跑脚本再比对；`results refresh` 在跑完一轮后更新数值、清理过期条目，并把过时表图移入 `_erc-trash/`）、表图与脚本放置核查（`layout check`：脚本、数据、表图放错目录或文件名带版本后缀即报错，只报告不移动）、对数点→百分比换算与误写检查、复现包审计（README 四节、主脚本、绝对路径、隐藏字符、Office 作者元数据） |
| `wiki_lint.py` | `lint [--against REF]`、`map [--check]`、`hash`、`inspect [--extract] [--out FILE]` | 确定性体检（含可选 `[source: ... | as-of: ... | valid_from/valid_to/retracted]` 事实行生命周期标签、`--against` 非破坏性历史守恒、`current-picture` 块与页面体积卫生）、生成双地图并刷新 `ERC:MAP`、零依赖只读原始文档预检（UTF-8/UTF-16/GB18030、HTML/EML/DOCX/XLSX/PPTX 及可选 `pypdf` 扫描版 PDF 拦截；装了可选的 OpenDocKit 时，PDF/Word/PPT/HWP/ODF/RTF/EPUB 与旧版 Office 自动经它离线转换，`--out` 把全文写入文件）；自动过滤 `paper/versions/` 与多项目 `PROJECT.md` 误报 |
| `kb_search.py` | `index`、`search`、`orient`、`check-cites`、`stats`、`eval` | 全库**本地**全文召回（SQLite FTS5 + BM25，中文字 bigram，`Meta/aliases.csv` 中英同义展开，`--expand-links` 沿双链扩展）；纯标准库、不调用任何模型、不联网；`orient` 一步输出别名组、MOC 枢纽与按年份排序的来源时间线；`check-cites` 机检笔记中所有 `[source: ...]` 与 `[@key]` 真实存在；命中带 `cite_key`/标题路径/行号锚点与 `coverage`（命中查询词比例，弱匹配会提示），供 `/query-wiki` 跨文献问答召回；结果登记簿与规格账本也进入索引（`--scope meta`，每条一节），可查“这个数来自哪个规格”；`eval` 用“问题 → 应命中来源”清单算 recall@k、MRR 与无答案陷阱题拒答率（`trap_refusal_rate`）；索引放库内 `.erc-index/`（自忽略，可随时重建）；命中只是线索，结论须回到原文核对 |
| `tools/check_upstreams.py` | `list`、`check [--repo NAME] [--out FILE] [--json]`、`verify`、`mark-audited --repo NAME --sha S [--tag T]` | **零 LLM 额度**一次检测全部上游（`academic-research-skills`、`paper-orchestra`、`obsidian-second-brain`、`research-superpowers`、`Auto-Empirical-Research-Skills`、`agy-wiki`、`SuperARIS`、`agentero`、`opendockit`），按各自清单映射受影响模块并输出原生适配简报；**上游演进层**全在 `tools/upstreams/`：每个上游一份清单（`<名>.json`，加第 4、5 个上游只需加一份清单），每次审计一份评估记录（`reviews/<名>-<日期>.md`，ADOPT/ADAPT/INSPIRE/REJECT 表；没有记录 `mark-audited` 拒绝前移基线），每个已采纳设计挂上测试锚点（`verify` 离线核对，锚点失效即报错）；GitHub Actions 每周一自动运行，有更新时开 issue，**只检测，不自动改库** |
| `tools/check_ars_updates.py` | `check [--out FILE] [--json]`、`mark-audited --tag T --sha S` | ARS 单上游检测（`check_upstreams.py` 的底层，保持兼容） |
| `tools/erc_cli.py` + `install.sh` | `install / update-all / test / sync / check-ars / check-upstreams` | Windows 11 与 macOS / Linux 跨平台安装、校验与同步，自动适配 `python` / `python3` hook 命令 |
| 10 个可选 Hooks（`-WithHooks`） | `session_context`、`protect_raw`、`orchestrator_guard`、`validate_frontmatter`、`validate_paper`、`routing_hint`、`orchestrator_record`、`require_outline`、`route_code` | 会话启动/压缩后自动恢复项目阶段状态；改写原始数据、确认引文/结果、手改机读账本或写 Zotero 云端时弹窗由研究者决定（派发 Agent 不拦截，只记录）；草稿未知引文/结果即时告警；改稿前自动备份到 `paper/versions/`；新建 Stata/R/Python 脚本自动归入 `09-Code/<语言>/<项目>/`；确定性路由提示与派出记录（均设 `timeout: 10`） |

---

## 五、四层知识库与 Meta 控制面

| 层级 | 目录 | 职责与隔离边界 |
|---|---|---|
| **Tier 0 原始只读层** | `02-Literature/_sources/`、`03-Data/raw/`、库内既有笔记（文献库/知识库） | **不可变**（hook 拦写）；保持原位、按目录检索、不自动视为已核实结论 |
| **Tier 1 跨项目复利层** | `02-Literature/`、`04-MOC/`、`05-Areas/`、`06-Theories/`、`07-Methods/`、`08-Research-Notes/` | 跨项目复用的结构化文献卡（含 `cite_key` 与三层定位锚点）、机制页、方法页、综合页与枢纽页 |
| **Tier 2 项目执行层** | `01-Research-Projects/<项目>/`、`03-Data/{processed,metadata}/`、`09-Code/{stata,python,R}/` | 仅 `PROJECT.md` 进索引与双链图；`STATE.json`、`analysis-plan.md` 与 `paper/` 过程稿/版本快照不污染全库图谱 |
| **Tier 3 交付与归档层** | `10-Writing/`、`11-Archive/` | `10-Writing/` 仅放**非完整研究项目的独立文稿**（政策简报/评论/讲义）；`11-Archive/` 结项归档 |
| **Meta 控制面** | `Meta/` | **静态规范**（`purpose` / `research-standards` / `collaboration-protocol` / `style-guide` / `mechanism-library` / `thinking-paradigms` / `ai-tells.json`）、**协作账本**（`index` / `log` / `review-queue` / `decisions` / `constraints` / `source-registry` / `impossible`；另有 `aliases.csv` 术语别名表）、**脚本独占机读文件**（`citation-map.json` / `results-ledger.json` / `spec-ledger.json` / `run-ledger.jsonl` / `folder-map.md` / `link-map.md`） |

两张自动生成地图（`Meta/folder-map.md`、`Meta/link-map.md`）及其精简版写入 `CLAUDE.local.md` / `AGENTS.md` 的 `ERC:MAP` 标记之间，由 `wiki_lint.py map` 生成。

---

## 六、跨系统与多平台支持

| 维度 | 支持对象 | 规则与路径 | Hooks（`-WithHooks` / `--with-hooks`） | 状态 |
|---|---|---|---|---|
| **操作系统** | **Windows 11** | `Install-EconomicsResearchCrew.ps1`（PS 5.1 / 7）或 `python tools/erc_cli.py` | hook 命令优先 `py -3`（无 py 启动器时回退 `python`） | 已双宿主全量测试（项数见 `tools/manifest.json` 的 `expected_tests`，全量运行时自动比对） |
| **操作系统** | **macOS / Linux** | `./install.sh`（封装 `python3 tools/erc_cli.py`，纯 LF） | 自动适配为 `python3` | Python 模拟全量通过 + `bash -n` 通过；实体 macOS 未实机运行 |
| **AI CLI** | **Claude Code** | `CLAUDE.local.md` + `.claude/ECONOMICS-RESEARCH.md`、`.claude/{skills,agents,scripts,hooks}/`（原生 `effort`/`disallowedTools`/`PowerShell`） | `.claude/settings.json`（全部 hooks，含 `SessionStart` 状态恢复与 `timeout: 10`） | 已测试（含 `claude plugin validate --strict`） |
| **AI CLI** | **Antigravity (`agy`)** | 根 `AGENTS.md`（`ERC:BEGIN…END`，≤24 KB）、`.agents/{skills,agents,scripts,hooks}/` | `.agents/hooks.json`（`protect_raw`、`require_outline`、`routing_hint`、`session_context`） | 已冒烟测试 |
| **AI CLI** | **Codex CLI** | 同上 `AGENTS.md` + `.agents/{skills,agents,scripts}/` | 无（原始数据保护靠规则约束） | 仅结构生成，**未运行测试** |

---

## 七、安装与同步

先获取代码并进入仓库目录（以下命令都在仓库根目录运行）：
```bash
git clone https://github.com/shjzzzz/Economics-Research-Crew.git
cd Economics-Research-Crew
```

### Windows 11（PowerShell 5.1 / 7）
```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\Install-EconomicsResearchCrew.ps1 -VaultPath "D:\MyVault" -WhatIf                   # 预演（零写入）
.\Install-EconomicsResearchCrew.ps1 -VaultPath "D:\MyVault" -Platform all -WithHooks  # 全平台 + hooks（项目名默认取目录名，可加 -ProjectName "名称"）
.\Install-EconomicsResearchCrew.ps1 -VaultPath "D:\MyVault" -Update                   # 升级：未改过的就地更新（不留备份），改过的保留并列出清单
.\Sync-AgentsMd.ps1 -VaultPath "D:\MyVault"                                           # 同步 CLAUDE.local.md -> AGENTS.md
.\Test-EconomicsResearchCrew.ps1 -VaultPath "D:\MyVault"                              # 结构校验
```

### macOS / Linux（及跨平台 Python CLI）
```bash
chmod +x install.sh
./install.sh --vault ~/MyVault --dry-run                       # 预演（零写入）
./install.sh --vault ~/MyVault --platform all --with-hooks     # 全平台 + python3 hooks（--name "名称" 指定项目名，默认取目录名）
./install.sh --vault ~/MyVault --update                        # 升级：同上，原文件旁不留 .new/.bak
./install.sh test --vault ~/MyVault                            # 结构校验
./install.sh sync --vault ~/MyVault                            # 同步 CLAUDE.local.md -> AGENTS.md
./install.sh check-ars                                                      # 检测 ARS 上游更新
./install.sh check-upstreams                                                # 检测全部上游更新
```

> 所有安装器只新增不覆盖，不生成备份目录，只建核心目录（`00-Inbox`、`01-Research-Projects`、`02-Literature/_sources`、`03-Data/raw`、`03-Data/processed`、`MOC`），其余目录首次写入时才创建，`-Update` 就地覆盖未改过的文件，需要回退请用 git。详细操作手册见 [docs/USAGE.md](docs/USAGE.md)。

---

## 八、验证

### 首次只读自检提示词
```text
请读取 CLAUDE.local.md、.claude/ECONOMICS-RESEARCH.md、Meta/vault-map.md、Meta/research-standards.md。
只检查配置与目录，不修改知识库。报告已发现的 Agent、Skills、路径与潜在冲突。
```

### 回归与连通性验证
| 验证项 | 命令 | 说明 |
|---|---|---|
| 结构检查 | `.\Test-EconomicsResearchCrew.ps1 -VaultPath <库>` / `./install.sh test --vault <库>` | 校验全部已登记 Agents、Skills、frontmatter、`Meta/` 与 Hooks |
| 全量离线回归（Win11） | `pwsh -NoProfile -File tests\run.ps1` 与 `powershell -NoProfile -File tests\run.ps1` | `[1]`…`[20]` 全量运行时，总数须等于 `manifest.expected_tests` 加上条件项（本机有 `claude` CLI、本地有 `payload-extras/skills` 时自动计入），不符即失败；加 `-Parallel` 分组并行，项数核对相同；`-Section 11,17,18` 按节调试并自动带上前置节；全在临时目录运行，不触碰真实知识库 |
| 网络连通性与评分细则 | `python tests/evals/run_evals.py --chain --selftest` | 清单与 payload 一致、路由覆盖全部 Skill、S1–S12 的负责人/Agent/检查名都存在、Skill 里引用的 CLI 子命令确实存在；每个评分场景各有正反例 |
| 离线评分已保存回答 | `python tests/evals/run_evals.py --grade <目录>` | 只按评分细则判分，不调用模型 |
| 检索评测 | `python .claude/scripts/kb_search.py eval qrels.json --vault <库> --k 5,10` | “问题 → 应命中来源”清单算 recall@k、MRR 与漏检项 |
| 上游更新检查 | `python tools/check_upstreams.py check` | 零 LLM 额度；无更新返回 `0`，有更新返回 `2` 并输出适配简报，抓取失败返回 `1`；每周一由 GitHub Actions 自动运行 |
| 用量去向 | `python tools/usage_report.py --match <项目名> --since <日期>` | 读本机会话日志，按 API 标价列出重读上下文、缓存重建、输出各占多少；改动前后各跑一次作比较 |
| 盲评对比 | `python tools/blind_eval.py add <目录> --case <名> --arm full=<稿A> --arm plain=<稿B>` | 随机隐去来源，打分后 `report` 给出胜负、符号检验、错误数、修改时间与费用；案例少于 5 个不下结论 |
| 实机路由评测（可选） | `python tests/routing_eval.py --vault <临时库>` | **消耗 Claude 额度**；覆盖 `tests/routing_cases.json` 16 个路由用例 |

---

## 九、设计借鉴、可选扩展与合规边界

| 来源项目 | 许可证 | 本项目采用方式 | 明确边界 |
|---|---|---|---|
| `llm_wiki` | — | 借鉴“可积累 Wiki”思路（`purpose` / `index` / `log` / 两步摄入 / `lint`） | 原生实现，不引入桌面端或额外 MCP |
| `My-Brain-Is-Full-Crew` | — | 借鉴 hooks 强制执行与回归测试；可选 `-WithUpstream -RepoUrl <地址>` 隔离构建 | 默认不装上游；不自动导入会冲突的上游 dispatcher |
| `google-research/paper-orchestra` | Apache-2.0 | 借鉴受限输入写作、引文表、结果追溯与精修回退理念 | 原生重写，不含其代码（其流水线依赖外部 API 密钥与 LaTeX，与本项目零依赖原则冲突）；保留经济学研究者关卡；清单 `tools/upstreams/paper-orchestra.json` 持续追踪 |
| `Imbad0202/academic-research-skills`（截至 `v3.24.4`） | CC-BY-NC-4.0 | 借鉴让步门槛、框架锁定、L3 锚点、6 类 AI 失效闸门、R&R 矩阵、审稿引述/推荐文献核验、按稿件日期评判、分配归宿核查、`--no-source-reason` 诚实空值与 `Advisory` 分层 | **仅借设计模式并在本项目原生重写，绝不含其任何代码或提示词**；通过 `tools/check_ars_updates.py` 持续追踪 |
| `eugeniughelbur/obsidian-second-brain` | MIT | 已吸收（原生重写）：证据页新鲜度提示、带无答案用例的检索自测；摄入时更新已有页、共享日志等本项目已有对应 | 仅借设计模式；**排除**自主改写、定时自改和需密钥的研究集成，因其与只读层、先报告后修改、`constraints.md` 不得由 AI 自改的规则冲突；本机若已装其插件，项目 Skill 优先；清单 `tools/upstreams/obsidian-second-brain.json` 持续追踪 |
| `leiverkus/research-superpowers`（截至 `v0.49.0`） | MIT | 已吸收（原生重写）：闸门被绕过时记录未满足的条件，近 10 次放行中强制放行超过 30% 时 `wiki_lint` 告警；摄入文献按 focus（默认项目研究问题）阅读，换 focus 重摄入只追加小节 | 仅借设计模式、不拷代码；**排除**人文学科内容、OpenCode/MCP 集成与需密钥的服务；方法类型分关卡、Skill/Agent 契约、来源分级仍是候选；清单 `tools/upstreams/research-superpowers.json` 持续追踪 |
| `academic-humanizer` / `econ-writing-skill` / `humanizer-zh-academic` / `chengqing198-lang/paper-ai-detector`（仅词表、段落定位与前后对比的设计，不采用 AI 检测打分）；另有 Addy Osmani 论好文章三标准的文章（2026，仅借“可复制测试”等写作判断） | MIT（文章除外） | 借鉴语言精修分层、经济学章节公式与中文学术套话分类（`Meta/ai-tells.json`） | 原生重写；**不采用**“降低 AIGC 检测率”目标，AI 参与须如实披露 |
| `brycewang-stanford/Auto-Empirical-Research-Skills`（截至 `e0f61306`） | CC-BY-SA-4.0（仓库默认） | 已吸收（原生重写）：规格账本与选择性报告信号、对数点换算一致性、润色三模式与否定词/语气保真、复现包审计与 `replication-package` Skill、M1→M6 渐进主表、编辑初审、评分细则评测（正反例） | 仅借设计模式，不拷文字与代码，故不受 ShareAlike 约束；**排除** StatsPAI 绑定、降 AIGC 与去水印、p-hacking 搜索引擎、70 余个社区合集与数值基准；清单 `tools/upstreams/aers.json` 持续追踪 |
| `win4r/agy-wiki`（截至 `0a5a041b`） | MIT（quickstart 衍生部分） | 已吸收（原生重写，经 `build_platform.py` 自动适配 Claude Code / agy / Codex）：可选事实行生命周期标签（`valid_from`/`valid_to`/`retracted`）与 `wiki_lint.py lint --against <ref>` 非破坏性历史守恒、`current-picture` 块与页面体积卫生、`wiki_lint.py inspect` 纯标准库多格式预检与扫描 PDF 拦截、`kb_search.py orient` 前置定向时间线、`check-cites` 问答引文机检、`eval` 陷阱题拒答率、`wiki-lint` 五类失效复盘纪律 | 仅借设计模式、不拷代码；**排除**无头 `agy -p`/`claude -p` 后台自动构建/Dream/Cron 调度器（防消耗订阅额度）、替换四层知识库目录结构及强制第三方 pip 转换包；清单 `tools/upstreams/agy-wiki.json` 持续追踪 |
| `wanshuiyin/SuperARIS`（截至 `bbfecd31`） | MIT | 2026-12-05 首次审计：无吸收项。它的两条交接原则（完成不等于验收、确认须指向已存在的证据文件）ERC 已由研究者关卡与 `orchestrator.py artifact` 实现；同家族互审标暂定、带类型的记忆事件记为候选 | 仅借设计模式、不拷代码；**排除** Herdr/Orca/Rex 工作台与持久会话运行时、多模型预设、运行时联网拉取 ARIS 技能、浏览器面板；清单 `tools/upstreams/superaris.json` |
| `poco-ai/agentero`（截至 `23fbfbae`） | MIT | 已吸收（原生重写）：Crossref 限流退避重试、引文核验逐条保存且查询期间不占写锁；另作为可选的独立阅读库搭配使用（PDF 与题录经文件交接，可选只读 MCP，见 USAGE §11）；批注嵌入回原页、重命名事务改链记为候选 | 仅借设计模式、不拷代码；**不得打开研究库**；**排除**桌面/移动界面、同步与远程库、文献推送源、ACP 托管 Agent、联网翻译与引文转换；清单 `tools/upstreams/agentero.json` |
| `ShaishavMaisuria/research-paper-lifecycle-skills`（截至 `cf30d645`） | Apache-2.0 | 已吸收（原生重写并面向经管社与交叉学科适配）：`refine record --metrics` 回归守卫（KEEP/REVERT/TIE）、双视角反思、`evolve.py lesson append/prune` 分级清理、`venue init/check` 投稿须知抽取与新鲜度校验、`length budget` 社科篇幅与附录诊断、`camera-ready check` 经管社终稿核查、`overleaf status` LaTeX/Word 双生态检查、`poster check` 年会海报与一页纸简报核查、`orchestrator.py dashboard` 本地单文件 HTML 看板、`anonymize scan/restore-check` 双盲扫描与可逆清单、`cite relevance` 引文相关性预警、`review triage` 审稿分诊矩阵、`originality check` 原创性预检、`claim check` 过度宣称审计、`/rehearse-qa` 与 `qa grade` 答辩演练评分 | 仅借设计模式、原生零依赖重写，不拷代码；**排除** ACM TAPS / IEEE PDF eXpress 专有出版二进制与 CS 负间距压页技巧；清单 `tools/upstreams/rpls.json` 持续追踪 |
| `hyeonsang010716/OpenDocKit`（截至 `3fe79c62`，`opendockit==0.4.4`） | MIT | 可选外部转换引擎：只以独立子进程调用其命令行（`wiki_lint.py inspect` 自动发现），读取 PDF、Word、PPT、HWP、ODF、RTF、EPUB 与旧版 Office；采纳内容识别与多格式转换、`warnings` 透传、分页锚点 | 不 import、不拷代码、不分发；没装时行为不变；**排除**视觉模型描述与 `--refine-*`（付费且上传文件）、MCP server 与 Claude 插件、`heic` 可选依赖（copyleft）、LangChain 等集成；`.xlsx` 不走引擎以保留原始数值；清单 `tools/upstreams/opendockit.json` 持续追踪 |
| `gulucaptain/Best-Paper-Writing-Skill`（截至 `f10ba78e`） | CC-BY-4.0（部分改编自 MIT 项目，例句版权归原作者） | 已吸收（原生重写并改为经管社口径）：引言先定一种主张力、先回应直接做法为何不够、缺口与贡献对应、主张索引、旧摘要先拆表再改写、数字分三档、润色不矫枉过正 | 仅借设计模式，不拷文字、例句与代码；摘要和引言不设局限段，但不利的主结果照写；**排除**只写有利结果、按计算机视觉获奖论文统计的句长与词频门槛、破折号禁令、CVPR 模板与绘图；清单 `tools/upstreams/best-paper-writing.json` 持续追踪 |
| `zlab-princeton-internal/writing-guide`（截至 `a5977531`）与 `figure-guide`（截至 `fe165c7f`） | CC-BY-4.0 | 已吸收（原生重写）：少造新词、投稿前核对附录与摘要、图的可读性与版面安排 | 仅借设计模式，不拷文字、图片与代码；**排除**机器学习会议专用的页数、LaTeX、参考文献与图表体例；清单 `tools/upstreams/zlab-writing-guide.json`、`zlab-figure-guide.json` 持续追踪 |
| `Researchzy/Researchzy-academic-skills`（截至 `120eacd9`，2.5.0） | Apache-2.0 | 已吸收（原生重写）：文本变量验证流程 `/text-as-data`、中英译稿核对 `translate check`、引文逐字依据核对 `cite evidence`、识别诊断不过时改写主结论 | 仅借设计模式，不拷代码；**排除**需账号的检索服务与医学 Skill；清单 `tools/upstreams/researchzy.json` 持续追踪 |
| `RanchoGoose/research-paper-skills`（截至 `8d6a287a`） | MIT | 已吸收（原生重写）：`cite check` 写明未核验的原因（接口没查成 / 查过没有）、审稿逐张核对表图并列出只写在文字里的关键结果、投稿前按“文献审计 → 审稿 → 语言”分三步 | 仅借设计模式，不拷文字与代码；**排除**自动改写参考文献、ICLR 评分与页数、正文不写数字、为正文有利而删附录内容、需密钥的 AMiner；清单 `tools/upstreams/research-paper-skills.json` 持续追踪 |
| `Kiterlin/anti-defensive-writing`（截至 `f516147d`） | MIT | 已吸收（原生重写）：防御性语句先判类再删改、答复审稿不承认未证实的缺陷、`polish scan` 提示自贬、免责与层叠限定 | 仅借设计模式，不拷文字与代码；只作建议，具体局限与不利结果照写；**排除**会加重结论的示例与实验室 SOP；清单 `tools/upstreams/anti-defensive-writing.json` 持续追踪 |
| `gsd-build/get-shit-done`（截至 `bdcaab2c`，已归档）与 `OthmanAdi/planning-with-files`（截至 `82adfce1`） | MIT | 已吸收（原生重写）：一页现行清单 `CURRENT.md`（会话开始自动载入并核对是否过时）、后来的决定替换旧的、放弃的方案与程序转为归档候选 | 仅借设计模式，不拷文字与代码；**排除**每次工具调用重复注入、软件开发进度统计；清单 `tools/upstreams/get-shit-done.json`、`planning-with-files.json` |
| 2 个绘图 Skill（必装）：`thu-digitizer`、`scientific-visualization` | MIT（Rimagination；K-Dense Inc.，上游 `K-Dense-AI/scientific-agent-skills`） | 原样收录，各自目录内附上游 `LICENSE` | 未经本项目安全审计；按 MIT 条款保留版权声明 |
| `payload-extras/`（可选 `-WithExtras`） | 多为上游未附许可证 | 仅供用户本机自用的第三方 Skill（含 `publication-chart-skill` / `econ-visualization` / `copyplot` / `tikz`），**不随公开仓库分发**（已 gitignore） | 未经本项目审计、默认不安装、不配置任何 MCP |
