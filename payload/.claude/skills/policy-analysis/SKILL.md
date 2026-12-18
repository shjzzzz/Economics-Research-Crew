---
name: policy-analysis
description: "Analyze laws, regulations, policy documents and institutions from authoritative sources: legal force and timing, rule conflicts, affected parties, implementation, and policy-shock elements for identification. Use for 政策分析、制度背景、法规适用、政策文件、文号核实、政策冲击、政策评估、法律依据、监管规则、改革时间表."
argument-hint: "[policy, rule or institutional question]"
data_access_level: redacted
task_type: open-ended
---

# Policy Analysis（S3：制度事实、规则冲突与政策冲击抽取）

## 1. 目标与边界
基于权威来源梳理论文涉及的制度与政策，并把它转成**可供 S4 因果识别使用的政策冲击要素**，同时为“制度背景”一节提供核实过的事实。不编造文号，不把库内旧笔记自动当成现行有效的规定。

## 2. 前置读取
- `Meta/purpose.md`、`Meta/source-registry.md`（优先官方来源：国家法律法规数据库、主管部门官网、官方统计）。
- 相关领域文件：`Meta/domains/*.md` 与所在目录的 `DOMAIN.md`。领域特有的规则和术语以领域文件为准。
- 可按文件夹检索库内既有制度笔记作为线索（排除 `.claude`、`.agents`、`_vendor`、`_erc-*`、`06-Data`、`07-Code`），但必须核验现行时效。

## 3. 流程
复杂的来源查证与规则冲突可派出 `policy-analysis-agent`（按 `Templates/handoff.md` 交接，一次一个）。
1. **锁定事项**：政策工具、约束对象、执行主体、分析时段、管辖层级与核心问题。
2. **来源与效力**：区分法律、行政法规、部门规章、规范性文件、司法解释与学理评论；逐条记录**发文机关、文号、发布日期、生效日期、修订或废止状态、过渡条款与适用范围**；多份文件冲突时按 `policy-analysis-agent` 的冲突规则排序，无法确认的标 `待定/unverified`。
   - **政策检索失败回退（Playwright CLI 有头浏览器）**：当国家法律法规数据库或部委/地方政府官网因 JS 动态渲染或访问限制导致 `WebSearch`/`WebFetch` 失败时，在主会话改用 `playwright-cli` **默认以有头模式启动 Edge 或 Chrome** 检索核实（未安装时先运行 `npm install -g @playwright/cli@latest` 或 `npx playwright cli`）：`playwright-cli open --headed --browser=msedge <URL>`（或 `--browser=chrome`），用 `snapshot`/`find` 核查原文条款与时效；遇登录或人机验证时交研究者在可见窗口处理，绝不绕过验证；下载的政策原文同一轮用 `orchestrator.py intake` 归位。
3. **形式与实质分开**：区分文本规定与实际执行、直接约束对象与最终承担者；不凭合同或登记标签反推法律性质。
4. **行为渠道**：受影响主体可能怎样调整（遵从、规避、替代、进入退出、组织形式切换、成本转嫁），对照 `Meta/mechanism-library.md`。
5. **效率、公平与执行**：成本与收益落在谁身上，执行能力与信息条件如何约束效果。
6. **政策冲击识别要素（交给 S4 `/causal-inference-audit`）**：
   - 区分**宣布或发文日**与**生效日**（预期效应）；
   - 列出**法定门槛、级距与资格条件**（RDD、聚束）；
   - 列出**分批试点的地区或行业时间表**（交错 DID 与处理组边界）；
   - 排查**同一窗口的其他改革与口径调整**（混淆冲击）；
   - 当规定按实际业务、收入结构或其他实质标准界定适用对象而非按行业代码时，在要素表里写明，并指定可核验的字段；不要直接用行业代码去猜处理组与对照组。

## 4. 产出与回流
- 输出：来源与效力表（证据等级：直接 / 部分 / 解释性）、机制与归宿分析、政策冲击识别要素表、需官方确认清单。
- 论文引用政策文件时，以 `python .claude/scripts/paper_tools.py cite add --type legal --doc-no "…" --effective YYYY-MM-DD` 登记，交研究者 `cite confirm`；制度笔记沉淀到 `08-Research-Notes/` 或项目目录。
