---
name: research-question
description: "Define and refine an economics research question, estimand, contribution and feasible design with Socratic non-generation guardrails. Use for 选题、确定研究问题、收敛题目、定题、可检验的研究问题、estimand、研究可行性."
argument-hint: "[research topic or initial question]"
data_access_level: verified_only
task_type: open-ended
---

# Research Question（S1：选题收敛与 Estimand 定义）

## 1. 目标与边界
把宽泛的研究主题收敛为**可检验、可识别、有明确经济重要性**的研究问题与 estimand。本 Skill 只界定问题、理想实验与可行准实验；**不替代文献检索、不设计完整计量代码、不编造新颖性宣称**。

## 2. 前置读取（规划前 Pre-RAG）
- 读取 `Meta/purpose.md`（未填写则提醒研究者，不代设研究方向）、`Meta/decisions.md` 与 `Meta/constraints.md`（研究者纠正，必须遵守）。
- 规划前先查 `Meta/index.md` 与 `Meta/link-map.md`（枢纽页），复用库内已有文献、机制与识别笔记，避免脱离既有积累重复定题。
- 按 `.claude/rules/economic-thinking.md` 自动选 1 个主范式和 1 个竞争范式（有 `[thinking]` 提示先用提示），再过一遍通用追问。

## 3. 核心流程与苏格拉底防越位护栏
### 3.0 意图识别（必须先做）
- **探索型**（研究者仍在发散/犹豫/追问“值不值得做”）：仅做概念澄清、边界区分、归纳研究者已表达的方向并提出尖锐反问，**不代拟、代排或代选研究问题与假说**，也不得过早收口。
- **目标型**（研究者已选定方向并要求收敛评估，或明确要求 AI 提出候选）：先显式输出 `[SOCRATIC-NON-GENERATION-EXIT: explicit_user_request]`，再给出至多 3 个候选并标注为 AI 建议。
- **对话健康自检**：警惕连续顺从、回避识别/数据硬伤或用“有意思/有意义”替代真实缺口。

### 3.1 六步经济学收敛法
1. **剥离层级**：区分研究主题（Topic）→ 现实/理论张力（Problem）→ 具体问题（Question）→ 目标估计量（Estimand：ATT / ATE / LATE / 弹性）。
2. **六要素锁定**：观测单位（Unit）、目标总体（Population）、结果变量 $Y$、处理/冲击 $D$、时间窗口、制度情境。
3. **理想实验 vs 可行准实验**：先写“如果有无限预算，理想随机实验是什么”，再对照现实中可能的外生冲击/门槛/政策变化，标出二者差距（内部与外部有效性权衡）。
4. **经济重要性与文献定位检验**：回答“So what?”——哪怕系数显著，该效应在财政/福利/行为上是否重要？它试图介入哪支具体文献争论？
5. **立项前缺口与增量可行性审计（Kumar 2020 框架）**：
   - **近 5 年与近 1 年理论文献缺口审计**：重点核查近 5 年顶刊及近 1 年最新发表/工作论文，识别已知（Known）与应知（Unknown）交集处的**不一致、争议、冲突与矛盾**，并明确缺口落点（理论/概念/视角/方法论/方法/分析/样本总体/政策含义；未检索前仅标“待核实”）。
   - **理论增量与方法增量审计**：明确相对既有概念框架的**理论增量**（新机制、新边界或新理论框架）与**方法增量**（新识别来源、数据结构或估计推断推进）。
   - **可行性四维检查**：数据可得性、外生变异/识别强度、时间与算力边界、潜在硬伤。
6. **最小推进证据与收敛建议**：给出推进到 S2/S4 所需的最小证据；目标型模式下推荐 1 个主问题并单列未解决的硬风险。

## 4. 产出与知识回流
- 仅在研究者批准定题后，用 `Templates/research-project.md` 写入 `01-Research-Projects/<项目名>/PROJECT.md`（S1 产物；研究者已给出的假说按 `H1：…` 每条一行编号，后续阶段按编号衔接），更新 `Meta/index.md` 与 `Meta/log.md`。
- 下游交接：把锁定后的 6 要素与待查文献缺口交给 S2 `/literature-review`。
