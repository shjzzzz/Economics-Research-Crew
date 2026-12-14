# Anthropic 工程实践吸收与 Claude Code 原生 Harness 适配手册

> 基于 [Anthropic Engineering Blog](https://www.anthropic.com/engineering) 官方技术文章逐篇提炼，结合 **Claude Code** 原生能力（Hooks、Skills 三层渐进加载、隔离 Subagents、确定性本地脚本、离线评分细则）转化为 **Economics Research Crew（ERC）** 的工程化优化方案。
>
> 本文档留在 `docs/` 仅供按需查阅，**不注入**常驻上下文，避免无效 Token 消耗。

---

## 一、Anthropic 官方工程文章逐篇拆解

| # | 官方文章主题 | 核心设计原理 | 工程实现方法 | 适用场景 |
|---|---|---|---|---|
| 1 | **Building Effective Agents** | 区分 **Workflows**（确定性代码编排）与 **Agents**（模型自主决策循环）；**简单优先**，仅在可验证收益大于延迟/Token 成本时增加复杂度；重视 ACI（Agent-Computer Interface）而非仅调 Prompt。 | 5 种可组合模式：Prompt Chaining、Routing、Parallelization、Orchestrator-Workers、Evaluator-Optimizer；把确定性校验放进代码，把开放判断留给模型。 | 既有固定论证主线（S1–S12）又含开放研究判断的科研工作流。 |
| 2 | **Effective Context Engineering for AI Agents** | 上下文是有限的**注意力预算（attention budget）**，随 Token 增长出现 context rot；系统指令保持“恰当海拔”（既非脆弱硬编码，也非空泛口号）；遵循**最小高信号 Token 集**原则。 | ① **按需即时检索（JIT Retrieval）**：只传文件路径/ID 指针，按需读原文；② **上下文压缩（Compaction）**：压缩前落盘关键状态、架构/研究决策与未决缺口，压缩后只注入高信号摘要；③ **结构化外部笔记**：把跨轮进度写入独立持久文件；④ **子代理隔离**：探索在子上下文完成，仅回传精炼摘要。 | 长周期研究、多文件论文写作、大台账（引文/结果/规格）协作。 |
| 3 | **Equipping Agents for the Real World with Agent Skills** | 用标准化、可组合的 `SKILL.md` 目录替代臃肿的单体定制 Agent；核心是**三层渐进式披露（Progressive Disclosure）**。 | Level 1：YAML frontmatter（`name`、`description`）常驻系统提示，保持极简高区分度；Level 2：`SKILL.md` 正文按触发加载；Level 3：`references/` 参考资料与可执行 `scripts/` 仅在需要时读取或执行（脚本直接运行而不把源码灌入上下文）。 | 多阶段专业工作流（18 个研究/写作/知识库 Skill），控制每次对话的常驻 Token 占用。 |
| 4 | **Writing Effective Tools for Agents — with Agents** | 工具是确定性代码与非确定性模型行为之间的契约；少而精的高层复合工具优于碎片化低层 API。 | ① **工作流合并**：把多步检查合并为单个高层诊断命令；② **Token 效率**：支持分页、过滤、截断与 `--json`/精简输出；③ **可行动报错（Actionable Errors）**：报错信息直接给出根因、位置与修复命令，支持模型自主修复；④ 清晰命名空间。 | `paper_tools.py`、`kb_search.py`、`orchestrator.py` 等 CLI 工具与 Hook 反馈消息。 |
| 5 | **Code Execution with MCP / Advanced Tool Use** | 当外部工具膨胀到数十/数百个时，直接把全部 MCP tool definitions 塞进上下文会严重挤占注意力；优先通过代码执行/CLI 在沙箱内过滤大中间数据，只把高信号结果返回模型。 | 避免默认常驻大量 MCP；确定性数据处理、全文检索、台账校验改用零上下文定义开销的本地 CLI 脚本；确需外部阅读库/浏览器时通过可选 `extras/mcp/` 按需挂载。 | 保持 ERC 零外部依赖、零默认 MCP 定义开销的轻量基线。 |
| 6 | **Effective Harnesses for Long-Running Agents / Harness Design** | 跨多个上下文窗口持续推进长程任务时，核心风险是“过早宣布完成”或“上下文重置后丢失进度”。需要 **Initializer + Worker** 与 **Generator / Evaluator 分离**。 | ① 初始化机读状态文件（`STATE.json`）+ 人类可读进展快照（`CHECKPOINT.md`）；② 每次会话启动先定向检查状态（orient → verify → 推进单个未完成项 → verify → 留痕）；③ 压缩/收尾前自动落盘 checkpoint；④ 执行方与独立审查方隔离。 | 跨越数天至数周的实证经济学论文项目（S1–S12）。 |
| 7 | **Multi-Agent Research System** | Orchestrator-Worker 架构在开放式广度检索中优势显著，但多代理会成倍放大 Token 消耗，必须明确委派边界、退出条件与返回格式。 | 主代理负责规划与综合，子代理在隔离上下文读取原始材料并返回结构化摘要；严格限制并发上限与重试熔断；子代理任务简报必须包含目标、范围、输入路径与 `done_when`。 | ERC 的 7 个领域子代理（`literature-agent`、`econometrics-agent`、`academic-reviewer` 等）。 |
| 8 | **Demystifying Evals for AI Agents** | 评估必须覆盖 **模型 + Harness 整体**；优先编写**确定性代码 Grader**，再辅以人工/模型评审；每条评分细则必须同时用正例和反例验证区分度；把真实失效模式固化为永久回归用例。 | ① 链路完整性检查（清单、路由、阶段、CLI 子命令、Hook、Token 预算）；② 正反例区分度自测（`pass.md` vs `fail.md`）；③ 检索召回与无答案陷阱题拒答率（`kb_search.py eval`）；④ 任何技能或机制修改必须先过回归测试才启用。 | `tests/evals/run_evals.py`、`tests/run.ps1`、`tests/repo_lint.py`。 |

---

## 二、自适应到 Claude Code 的机制落地与差距对照

原则：**不重复造轮子、不堆砌冗余 Skill、不增加无效常驻 Token**。保留 ERC 既有 18 个 Skill 与 7 个 Agent，把缺失的高价值能力直接融入 Claude Code 原生 Hooks、确定性脚本与评测门禁：

| 机制维度 | ERC 既有基础 | 本次基于 Anthropic 工程实践的优化 | 避免重复与浪费的做法 |
|---|---|---|---|
| **1. 按需加载（Progressive Disclosure）** | `CLAUDE.template.md` 精简指针、`Meta/style-guide.md` 分节读取范围、`paper-draft/references/` 按节拆解、`kb_search.py` 本地召回。 | 在 `tests/evals/run_evals.py --chain` 新增确定性 **Token 预算门禁**：守住常驻基线（`CLAUDE.template.md` + `ECONOMICS-RESEARCH.md` ≤ 14 KB）、Level 1 全部 Skill `description` 总量（≤ 8 KB）及原生 Skill 正文上限（≤ 12 KB）。 | **不新增冗余 Skill**，不向常驻模板塞入教程文档；本文档放在 `docs/` 按需查阅。 |
| **2. 上下文压缩（Compaction & Continuity）** | `SessionStart` hook（`session_context.py`）支持 `source == "compact"` 恢复阶段横幅与 `Meta/memory/` 截断注入。 | 新增 Claude Code 原生 **`PreCompact` hook**（复用 `session_context.py`，零新增脚本文件）+ **`orchestrator.py checkpoint [--write]`**：压缩前自动把当前阶段、产物、退出缺口、链接缺口、近期失败与 `trails` 红线落盘到 `CHECKPOINT.md` 并记账；压缩后 `SessionStart(compact)` 直接带出关键缺口与 `CHECKPOINT.md` 指针，1 轮恢复工作现场。 | 复用 `session_context.py` 同时承接 `SessionStart` 与 `PreCompact`，避免重复维护两个 hook 文件。 |
| **3. 任务规划（Long-Running Harness）** | `STATE.json` 状态机、`Templates/handoff.md`（`done_when` + ≤300 字摘要）、`orchestrator_guard.py` 并发与重试熔断。 | 在 `/research-pipeline` 接入 `orchestrator.py checkpoint`（长会话暂停/压缩前）与 `orchestrator.py doctor`（开工/卡壳时一键定向诊断），强化“定向 → 单项推进 → 确定性验证 → 留痕”的跨窗口闭环。 | 不引入独立“规划 Skill”，避免与 `/research-pipeline` 和 `/paper-outline` 路由冲突。 |
| **4. 自主验证与错误修复（Verification & Self-Repair）** | `orchestrator.py verify/links/recover`、`validate_paper.py`（`PostToolUse` 即时纠错）、`evolve.py` 演进报告。 | 新增高层复合诊断命令 **`orchestrator.py doctor [--fix] [--json]`**：单次调用完成 5 项检查（残留派发、阶段退出缺口、跨阶段衔接缺口、活跃 `trails` 红线/冷却、子代理失败与超长回传膨胀），每项输出**可行动修复命令**；`--fix` 仅执行安全、无损的确定性修复（如清理残留派发记录），绝不绕过研究者关卡或触碰 Tier 0 原始数据。 | 遵循“合并低层工具为高层复合命令”原则，把原本需要 4–5 次 CLI 调用的排查压缩为 1 次调用。 |
| **5. 自动化评估与先测后用（Eval-Gated Activation）** | `tests/evals/run_evals.py`、`tests/run.ps1`、`tests/repo_lint.py`、`claude plugin validate --strict`。 | `run_evals.py --chain` 自动核验 Hook 完整性（含 `SessionStart` + `PreCompact` 与 `timeout ≤ 30`）及三层上下文预算；`tests/run.ps1` 新增专项离线回归测试，覆盖 `checkpoint`、`PreCompact` → `SessionStart(compact)` 连续性链路、`doctor` 与 `doctor --fix`。 | 全量离线零额度测试，改任何 Skill / Hook / Script 都必须经 `tests/run.ps1` 与 `run_evals.py` 双重验证通过后才启用。 |
