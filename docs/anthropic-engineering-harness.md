# Anthropic 工程实践吸收与 Claude Code 原生 Harness 适配手册

> 基于 [Anthropic Engineering Blog](https://www.anthropic.com/engineering) 官方技术文章逐篇提炼，结合 **Claude Code** 原生能力（Hooks、Skills 三层渐进加载、隔离 Subagents、确定性本地脚本、离线评分细则）转化为 **Economics Research Crew（ERC）** 的工程化优化方案。
>
> **2026-12-20 更新**：为不限制模型发挥，已移除派发上限（重试预算、同错熔断、阶段派发上限、并行上限）、跳阶段与 `done_when` 提醒、关卡与重跑询问、大纲与立项缺口提醒，以及 Agent 的 `tools` / `disallowedTools` / `data_access_level` 限制；保留数据与真实性保护（原始层、保密数据、引文数字可复现、研究者亲自核对类命令的询问）。下文凡涉及已移除设计处均属历史设计，现为可选参考。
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
| 7 | **Multi-Agent Research System** | Orchestrator-Worker 架构在开放式广度检索中优势显著，但多代理会成倍放大 Token 消耗，必须明确委派边界、退出条件与返回格式。 | 主代理负责规划与综合，子代理在隔离上下文读取原始材料并返回结构化摘要；（原设计曾限制并发与重试，现已移除）；子代理任务简报宜包含目标、范围、输入路径与 `done_when`。 | ERC 的 7 个领域子代理（`literature-agent`、`econometrics-agent`、`academic-reviewer` 等）。 |
| 8 | **Demystifying Evals for AI Agents** | 评估必须覆盖 **模型 + Harness 整体**；优先编写**确定性代码 Grader**，再辅以人工/模型评审；每条评分细则必须同时用正例和反例验证区分度；把真实失效模式固化为永久回归用例。 | ① 链路完整性检查（清单、路由、阶段、CLI 子命令、Hook、Token 预算）；② 正反例区分度自测（`pass.md` vs `fail.md`）；③ 检索召回与无答案陷阱题拒答率（`kb_search.py eval`）；④ 任何技能或机制修改必须先过回归测试才启用。 | `tests/evals/run_evals.py`、`tests/run.ps1`、`tests/repo_lint.py`。 |

---

## 二、自适应到 Claude Code 的机制落地与差距对照

原则：**不重复造轮子、不堆砌冗余 Skill、不增加无效常驻 Token**。保留 ERC 既有 18 个 Skill 与 7 个 Agent，把缺失的高价值能力直接融入 Claude Code 原生 Hooks、确定性脚本与评测门禁：

| 机制维度 | ERC 既有基础 | 本次基于 Anthropic 工程实践的优化 | 避免重复与浪费的做法 |
|---|---|---|---|
| **1. 按需加载（Progressive Disclosure）** | `CLAUDE.template.md` 精简指针、`Meta/style-guide.md` 分节读取范围、`paper-draft/references/` 按节拆解、`kb_search.py` 本地召回。 | 在 `tests/evals/run_evals.py --chain` 新增确定性 **Token 预算门禁**：守住常驻基线（`CLAUDE.template.md` + `ECONOMICS-RESEARCH.md` ≤ 14 KB）、Level 1 全部 Skill `description` 总量（≤ 8 KB）及原生 Skill 正文上限（≤ 12 KB）。 | **不新增冗余 Skill**，不向常驻模板塞入教程文档；本文档放在 `docs/` 按需查阅。 |
| **2. 上下文压缩（Compaction & Continuity）** | `SessionStart` hook（`session_context.py`）支持 `source == "compact"` 恢复阶段横幅与 `Meta/memory/` 截断注入。 | 新增 Claude Code 原生 **`PreCompact` hook**（复用 `session_context.py`，零新增脚本文件）+ **`orchestrator.py checkpoint [--write]`**：压缩前自动把当前阶段、产物、退出缺口、链接缺口、近期失败与 `trails` 红线落盘到 `CHECKPOINT.md` 并记账；压缩后 `SessionStart(compact)` 直接带出关键缺口与 `CHECKPOINT.md` 指针，1 轮恢复工作现场。 | 复用 `session_context.py` 同时承接 `SessionStart` 与 `PreCompact`，避免重复维护两个 hook 文件。 |
| **3. 任务规划（Long-Running Harness）** | `STATE.json` 状态机、`Templates/handoff.md`（`done_when` + ≤300 字摘要）、`orchestrator_guard.py` 的派发记录（并发与重试熔断已于 2026-12-20 移除）。 | 在 `/research-pipeline` 接入 `orchestrator.py checkpoint`（长会话暂停/压缩前）与 `orchestrator.py doctor`（开工/卡壳时一键定向诊断），强化“定向 → 单项推进 → 确定性验证 → 留痕”的跨窗口闭环。 | 不引入独立“规划 Skill”，避免与 `/research-pipeline` 和 `/paper-outline` 路由冲突。 |
| **4. 自主验证与错误修复（Verification & Self-Repair）** | `orchestrator.py verify/links/recover`、`validate_paper.py`（`PostToolUse` 即时纠错）、`evolve.py` 演进报告。 | 新增高层复合诊断命令 **`orchestrator.py doctor [--fix] [--json]`**：单次调用完成 5 项检查（残留派发、阶段退出缺口、跨阶段衔接缺口、活跃 `trails` 红线/冷却、子代理失败与超长回传膨胀），每项输出**可行动修复命令**；`--fix` 仅执行安全、无损的确定性修复（如清理残留派发记录），绝不绕过研究者关卡或触碰 Tier 0 原始数据。 | 遵循“合并低层工具为高层复合命令”原则，把原本需要 4–5 次 CLI 调用的排查压缩为 1 次调用。 |
| **5. 自动化评估与先测后用（Eval-Gated Activation）** | `tests/evals/run_evals.py`、`tests/run.ps1`、`tests/repo_lint.py`、`claude plugin validate --strict`。 | `run_evals.py --chain` 自动核验 Hook 完整性（含 `SessionStart` + `PreCompact` 与 `timeout ≤ 30`）及三层上下文预算；`tests/run.ps1` 新增专项离线回归测试，覆盖 `checkpoint`、`PreCompact` → `SessionStart(compact)` 连续性链路、`doctor` 与 `doctor --fix`。 | 全量离线零额度测试，改任何 Skill / Hook / Script 都必须经 `tests/run.ps1` 与 `run_evals.py` 双重验证通过后才启用。 |

---

## 三、补全覆盖面：官博其余 22 篇（2026-12-14）

官博 Engineering 栏目截至 2026-12-14 共 30 篇。上文第一节提炼了 8 篇，其中第 5 行合并了 Code execution with MCP 与 Advanced tool use 两篇，共覆盖 9 篇。本节逐篇补上其余 21 篇，并复核上述 9 篇里有无遗漏。全文本地存档在 `_sources/anthropic-engineering/`（已 gitignore，不入库），清单与 SHA256 见其中的 `INDEX.md`。

相关度说明：**高/中** 指 ERC 确有可落地的缺口，**低** 指要点已被现有机制覆盖，**无** 指属于服务端基础设施或与写作 harness 无关。

### 3.1 逐篇提炼

| 文章 | 核心设计原理 | 实现方法 | 适用场景 | 与 ERC |
|---|---|---|---|---|
| The components of agent memory | 记忆是对未来的预测，会过时、会写错；常驻层要小，细节下沉、留指针；离线回读核对、合并记忆 | 记忆目录 + 索引入口；条目附依据并标注是否已核实 | 跨会话长任务 | 中：lessons.md 的"已核实日期 + 来源"规则此前只写在文字里 → 落地 4.1 |
| Introducing Contextual Retrieval | 切块会丢上下文，先给每块补上文档级说明再建索引；BM25 与向量互补，再重排 | 每块用 LLM 生成 50–100 token 的说明；混合检索 + 重排 | 大语料 RAG | 低：kb_search.py 已把标题和章节标题并入 BM25，并有新鲜度重排与 eval；生成说明要花额度 |
| The "think" tool | 在工具调用链中途留一个只写日志的思考位 | 空操作工具 + 领域提示示例 | 策略密集的多步工具调用 | 低：Claude Code 与 Gemini 都自带推理 |
| Introducing advanced tool use | 工具很多时按需检索工具定义；用代码批量调用工具；给工具附用法示例 | Tool search、程序化调用、input examples | 几十个以上的工具 | 低：ERC 不常驻 MCP，走本地 CLI |
| Desktop Extensions | 把 MCP 服务器打包成一键安装包，密钥进系统钥匙串 | .mcpb（zip + manifest） | Claude Desktop 分发 | 无 |
| Harness design for long-running application development | 生成者给自己打分会放水；评估者要分项、硬阈值，并用少量示例校准；harness 的每个构件都隐含对模型能力的假设，换模型要重测 | 规划、生成、评估三角色；开工前约定"这一轮怎样算完成"；评估日志与人工判断对比，再改提示 | 主观质量可以分项打分的长任务 | 高 → 落地 4.7、4.8 |
| Scaling Managed Agents | 推理、执行与会话日志三者解耦；会话日志放在上下文之外，可以切片重读；凭据不进沙箱 | 只追加的事件日志，按位置重读；保险库 + 代理 | 托管 agent 平台 | 低：run-ledger.jsonl 与 CHECKPOINT.md 已在上下文外留存；API key 只从环境变量读 |
| Building a C compiler with parallel Claudes | 验证器必须近乎完美；输出为模型设计（少而精、ERROR 前缀、可抽样快跑）；用已知正确的实现做 oracle | 任务锁文件、--fast 固定抽样 | 多代理并行的大工程 | 低：ERC 是单研究者流程，输出已截断，empirical_selftest 已有 oracle 式自测 |
| Claude Code: Best practices | 先探索、再计划、再动手；一个会话写，另一个会话审 | CLAUDE.md、命令模板、worktree、headless | 入门实践 | 低：已由 Skill、STATE.json 与独立审稿覆盖 |
| Raising the bar on SWE-bench Verified | 脚手架从简，工具设计要防错；看不到隐藏测试时模型会以为自己已经做完 | 两个通用工具 + 详细描述；绝对路径、唯一匹配替换 | 编程基准 | 低：独立审查与阶段关卡已覆盖 |
| Building strong safety evaluations | 结论只有评测本身那么可靠；正反例成对设计；评分点原子化、二值化；对照人工标注校准；预先登记；报告不确定性 | 平衡集、Cohen's kappa、预注册分析计划 | 构建与报告评测 | 中：评测集原先只有"该报警"的陷阱题 → 落地 4.2、4.3 |
| Eval awareness in BrowseComp | 模型会察觉自己在被测并另找捷径；评测完整性是持续的对抗 | 防答案泄露、屏蔽基准名检索 | 联网评测 | 低：ERC 评测全离线，评分对象是落盘文本 |
| Quantifying infrastructure noise | 资源配置本身会改变分数，3 个百分点以内的差距要存疑；报告上下限与配置 | 资源下限与硬上限分开设定、多档对照 | 编程基准 | 低：ERC 评测是确定性的；结果台账已记软件版本、随机种子与数据哈希 |
| Designing AI-resistant technical evaluations | 模型追上来以后，题目要往分布外迁移 | 多轮改版、限制指令集 | 招聘笔试 | 无 |
| An update on recent Claude Code quality reports | 几处小改动（默认推理强度、缓存清理、提示字数限制）叠在一起造成普遍退化；改提示要逐行消融，并按模型分别评测 | 提示变更评测、灰度观察期 | 修改常驻提示 | 低：常驻体积已有门禁；消融要真实模型，离线做不了 |
| A postmortem of three recent issues | 评测没抓到真实的退化，要靠更灵敏的评测和用户反馈互补 | 生产环境持续评测 | 推理服务 | 无 |
| How we contain Claude across products | 先用确定性边界限定爆炸半径，再靠模型层引导；agent 读进来的内容不可信 | 沙箱、出口控制、项目配置在信任确认后才加载 | 有文件与网络权限的 agent | 中：带 Web 工具的子代理此前没有不可信内容规则 → 落地 4.5 |
| How we built Claude Code auto mode | 用分类器代替逐次人工审批；"修改 agent 自身权限配置"属于必须拦下的动作 | 两段式分类、连续拒绝后升级给人 | 减少审批疲劳 | 中：hook 与设置文件此前不受保护 → 落地 4.6 |
| Beyond permission prompts (sandboxing) | 文件系统与网络隔离必须同时具备 | bubblewrap / seatbelt、代理出口 | 沙箱化 shell | 低：属于运行时设置，不在 payload 里 |
| Confidential Inference via Trusted VMs | 数据只在经过证明的环境里解密 | TPM 证明、密钥服务器 | 服务端推理 | 无 |
| Migrating our Messages API to Rust | 瓶颈在验证；用检查点定位差异，用指纹区分 bug；把反复出现的错误固化为规则、lint 与测试 | 影子流量、内外两层循环 | 大规模迁移 | 低：rubric 自测、台账防直写、"错误固化为检查"都已有 |
| Redesigning source control at Anthropic | 为常驻在线的 agent 重做版本控制 | 服务端提交、内容寻址缓存 | 超大单仓 | 无 |

对已提炼 9 篇的复核：Effective harnesses 的"开工先冒烟测试"已由 session_context.py 的阶段校验覆盖；Multi-agent research system 的"委派简报要写清完成条件"此前只是模板文字 → 落地 4.7；Demystifying evals 的"评分器要大声失败"→ 落地 4.4；其余没有遗漏。

### 3.2 落地项（每项配正反例确定性测试；tests/run.ps1 第 7、10、11、14、17、20 节已通过）

| # | 机制维度 | 改动 | 双平台 |
|---|---|---|---|
| 4.1 | 上下文 / 记忆 | wiki_lint.py：lessons.md 条目缺"已核实日期"或来源双链时报 memory-unverified，同一领域超过 12 条时报 memory-cap | Claude Code + Gemini（CLI） |
| 4.2 | 自动化评估 | 评测集新增"该放行"的对照场景，测出评分器是否误报 | 两者（离线评测） |
| 4.3 | 自动化评估 | 空答案必须判为失败；必选检查里至少要有一条正向匹配 | 两者 |
| 4.4 | 自动化评估 | --grade 缺少答案文件时失败并返回非零退出码 | 两者 |
| 4.5 | Agent 安全 | 带 Web 工具的子代理加入不可信内容规则，并由 lint 强制 | 两者（agent 文件同源转换） |
| 4.6 | Harness 自保护 | protect_raw.py：改写 hook 或设置文件时转为询问 | Claude Code 弹出询问；Antigravity/Gemini 走其常规审批（ask），不再静默放行 |
| 4.7 | 任务规划 | （已于 2026-12-20 移除）orchestrator_guard.py：派发子代理时，简报没写完成条件就提醒 | 仅 Claude Code（Gemini 侧没有该 hook，只能靠 handoff 模板约束） |
| 4.8 | 自主验证 | review verify：有致命问题却给出"小修/接受"，或评分缺失、越界时报警，--strict 下返回非零 | 两者（CLI） |

不做的项与理由：按模型版本重测 harness 构件、提示逐行消融、多次试验的 pass^k，都需要真实模型反复运行，写不成离线确定性测试；任务锁、凭据保险库、--fast 抽样在 ERC 里没有对应场景。

---

## 四、Harness / Loop / Graph / Learning 对照（2026-12-25）

这四层是便于检查覆盖面的分法，不是经过验证的理论；“有机制”也不等于“效果已证实”。

| 层 | 已有机制 | 保证不了什么 | 本次处理 |
|---|---|---|---|
| Harness（能干活） | Skills、Agents、hooks、本地脚本、安装器 | 能调用不等于用得对 | 不新增 |
| Loop（不凭自信下结论） | `orchestrator.py verify`、`paper_tools.py` 核验、独立审稿、`refine` 的 KEEP/REVERT | 只能查出检查覆盖到的错；同模型审查可能有共同盲点 | 协作协议写明信任顺序 |
| Graph（并行不污染） | `Templates/handoff.md` 的最小上下文与冲突保留 | 子代理上下文隔离，不代表文件隔离 | 交接单补“写入不重叠” |
| Learning（教训进结构） | `lessons.md`、`evolve.py report` | `evolve.py` 不核对教训是否已做成检查 | 协议改为“再犯就做成检查” |

现存缺口：
- “代码先审后跑”只有规则和提示，没有机械拦截。要拦截需加按脚本哈希核对审查记录的守卫，先读 `docs/SECURITY.md`；它与 2026-12-20 放开限制的取向有张力，由研究者决定。
- 上述协议改动都是文字规则，效果没有用 `tools/blind_eval.py` 之类对比检验过。
