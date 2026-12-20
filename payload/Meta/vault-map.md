---
inbox: 00-Inbox
projects: 01-Research-Projects
areas: 05-Areas
resources: .
literature: 02-Literature
literature_raw: 02-Literature/_sources
theories: 06-Theories
methods: 07-Methods
data_raw: 03-Data/raw
data_processed: 03-Data/processed
data_metadata: 03-Data/metadata
code: 09-Code
notes: 08-Research-Notes
writing: 10-Writing
archive: 11-Archive
templates: Templates
meta: Meta
moc: 04-MOC
---

# Vault Map（四层知识架构与 Meta 控制面）

安装器只建核心目录（`00-Inbox`、`01-Research-Projects`、`02-Literature/_sources`、`03-Data/raw`、`03-Data/processed`、`04-MOC`）；其余目录首次写入时才创建，下列名称不变。

## 四层知识流
1. **Tier 0 原始只读层（Immutable Sources）**
   - `00-Inbox/`：`/ingest-source` 默认待摄入原始来源入口（如 `00-Inbox/文献/`；摄入时不原地修改、移动或删除原始文件）。
   - `02-Literature/_sources/`：已归档原始文献 PDF / 剪藏（只读，可新增，不覆盖、不修改）。
   - `03-Data/raw/`：原始数据（只读，不原地清洗或覆盖）。
   - 库根目录既有笔记（文献库/知识库，`resources: .`）：保持原位、不移动/重命名/批量改写，仅作本地参考资料，不自动视为已核实结论。
2. **Tier 1 跨项目复利知识层（Compounding Wiki Graph）**
   - `05-Areas/`：领域学习页（`<领域>.md`，`Templates/area-page.md`）：这个领域从库里学到了什么——常用数据、识别与方法、主要结论、争议与未决，每行链接文献卡与定位；由 `/ingest-source` 学习模式追加，不复制卡片正文。
   - `02-Literature/`：结构化文献卡（含 `cite_key` 与三层证据定位，可桥接 `Meta/citation-map.json`）。
   - `06-Theories/`：理论模型、机制与竞争假说页。
   - `07-Methods/`：识别策略、现代估计量与诊断方法页。
   - `08-Research-Notes/`：跨文献综合页（`type: synthesis`）、问答回存（`type: query`）与结项回流摘要。
   - `04-MOC/`：主题枢纽索引页（Map of Content）。
   - **页面被取代时**（新综合页、新口径替代旧页）：旧页保留不删，在旧页 frontmatter 写 `superseded_by: [[新页]]`（或在新页写 `supersedes: [[旧页]]`）；`kb_search` 会把旧页排到现行页之后并标 `stale`。单条事实失效仍用 `[source: … | valid_to: …]` / `retracted:`。
3. **Tier 2 项目执行与手稿层（Project Workspace，按项目隔离）**
   - `01-Research-Projects/<project>/`：
     - `PROJECT.md`：项目入口页（进 `Meta/index.md` 与双链图）。
     - `STATE.json`：阶段机读状态（仅由 `orchestrator.py` 维护）。
     - `results-ledger.json`、`spec-ledger.json`：该项目独占的结果登记簿与规格账本（仅由 `paper_tools.py` 维护，与同主题其他项目物理隔离；老项目未迁移时自动只读回退 `Meta/`）。
     - `analysis-plan.md`、`analysis-log.md`：预设分析计划与执行日志。
     - `code/{stata,python,R}/`：该项目脚本（`01_clean` 起编号）；`data/`：程序导出的项目分析样本与中间数据；`output/{tables,figures,logs}/`：结果表、图与运行日志。新建脚本由 `route_code` 自动归入这里。
     - `paper/`：该项目全部论文产物（`outline.md`、`draft.md`、`versions/`、`worklog-vN.md`、`reviews.json`、`polished.md`、`final.md`、`rebuttal-matrix.md`、`ai-disclosure.md`）。项目内部手稿与版本快照不进入全库双链图，避免多项目并行时的重名与孤立页噪音。
   - `03-Data/processed/_shared/<数据集>/` + `03-Data/metadata/`：只放多项目共用的清洗底库（附数据卡，由结果账本记录 SHA256 防漂移）；项目专属数据放项目的 `data/`。
   - `09-Code/{python,R,stata}/_shared/`：只放构建共用底库的通用脚本；项目脚本放项目的 `code/`。旧布局（`09-Code/<lang>/<project>/`、`03-Data/processed/<project>/`）仍能读，`layout check` 提示迁移，不自动移动。
4. **Tier 3 独立交付与归档层（Outputs & Archive）**
   - `10-Writing/`：**仅放非完整研究项目的独立文稿**（政策简报、书评、教学讲义、审稿报告、投稿导出包），不与 `01-Research-Projects/<project>/paper/` 重叠。
   - `11-Archive/`：已结项项目归档。

## Meta 控制面（三类文件）
- **静态规范（研究者可编辑）**：`purpose.md`、`research-standards.md`、`collaboration-protocol.md`、`style-guide.md`、`mechanism-library.md`、`thinking-paradigms.md`、`ai-tells.json`、`vault-map.md`。
- **记忆层（`memory/`）**：研究者画像、稳定规则、本机环境、跨项目经验与投稿记录；分工、写权限与读取层级只在 `memory/MEMORY.md` 定义，会话开始先读它。
- **协作账本（人机共同维护）**：`index.md`、`source-registry.md`、`log.md`、`review-queue.md`、`decisions.md`、`constraints.md`（研究者纠正）、`aliases.csv`（术语别名）、`impossible.md`（AI 试过但做不到的任务，换模型后重跑）。
- **脚本维护的机读文件（引文表与结果账本手改会先询问）**：`Meta/citation-map.json`（跨项目共享引文表）、`01-Research-Projects/<project>/{results-ledger.json,spec-ledger.json}`（项目隔离账本，兼容旧 `Meta/`）；`Meta/run-ledger.jsonl`（`orchestrator.py`）；`Meta/folder-map.md`、`Meta/link-map.md`（`wiki_lint.py map`，精简版嵌入 `CLAUDE.local.md`/`AGENTS.md` 的 `ERC:MAP` 区块）。

## 检索边界
- 检索库根目录既有笔记时排除 `.claude`、`.agents`、`_vendor`、`_erc-staging`、`_erc-backups`、`_erc-tmp`、`03-Data`、`09-Code`。
- 若本文件安装前已存在，安装器不会覆盖，请手动比对更新。
