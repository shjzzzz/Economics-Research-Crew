---
name: research-question
description: "Define and refine an economics research question, estimand, contribution and feasible design with Socratic non-generation guardrails. Use for 选题、确定研究问题、收敛题目、定题、可检验的研究问题、estimand、研究可行性."
argument-hint: "[research topic or initial question]"
data_access_level: verified_only
task_type: open-ended
---

# Research Question（S1：选题收敛与 Estimand 定义）

## 1. 目标
把宽泛的研究主题收敛为**可检验、可识别、有明确经济重要性**的研究问题与 estimand：界定问题、理想实验与可行准实验。文献检索、计量设计与新颖性判断分别由 `/literature-review`、`/econometric-analysis` 和文献证据承担。

## 2. 前置读取
- 可读 `Meta/purpose.md`（未填写则按“方向未定”处理）、`Meta/decisions.md` 与 `Meta/constraints.md`（研究者的纠正）。
- 可先查 `Meta/index.md` 与 `Meta/link-map.md`（枢纽页），复用库内已有文献、机制与识别笔记。
- 按 `.claude/rules/economic-thinking.md` 选 1 个主范式和 1 个竞争范式（有 `[thinking]` 提示先用提示），再对照通用追问。

## 3. 思路
### 3.0 两种常见情形
- **探索型**（研究者仍在发散、犹豫、追问“值不值得做”）：概念澄清、边界区分、归纳已表达的方向并提出尖锐反问最有帮助；候选问题是否由 AI 先给，看研究者想要什么。
- **目标型**（研究者已选定方向并要求收敛评估，或要求 AI 提出候选）：给出若干候选并标注为 AI 建议。

### 3.1 六步经济学收敛法（参考）
1. **剥离层级**：研究主题（Topic）→ 现实/理论张力（Problem）→ 具体问题（Question）→ 目标估计量（Estimand：ATT / ATE / LATE / 弹性）。
2. **六要素**：观测单位、目标总体、结果变量 $Y$、处理/冲击 $D$、时间窗口、制度情境。
3. **理想实验 vs 可行准实验**：先写“无限预算时理想的随机实验”，再对照现实中的外生冲击、门槛或政策变化，标出差距（内部与外部有效性权衡）。
4. **经济重要性与文献定位**：“So what?”——系数显著时，该效应在财政、福利、行为上是否重要？介入哪支具体文献争论？
5. **立项前缺口与增量可行性（Kumar 2020 框架）**：
   - **近 5 年与近 1 年理论文献缺口**：看近 5 年顶刊及近 1 年新发表/工作论文，找已知（Known）与应知（Unknown）交集处的不一致、争议、冲突与矛盾，并标出缺口落点（理论/概念/视角/方法论/方法/分析/样本总体/政策含义；未检索前标“待核实”）。
   - **理论增量与方法增量**：相对既有概念框架的新机制、新边界或新理论框架；新识别来源、数据结构或估计推断推进。
   - **贡献句式（可选）**：“现有证据无法区分 A 与 B，本文用……把两者分开。”适合机制之争类问题；画法见 `literature-review` §3a 图 D。
   - **可行性**：数据可得性、外生变异/识别强度、时间与算力边界、潜在硬伤。
6. **最小推进证据与收敛建议**：推进到 S2/S4 所需的最小证据；目标型情形下可推荐 1 个主问题并单列未解决的硬风险。

## 4. 产出与知识回流
- 研究者认可定题后，用 `Templates/research-project.md` 写入 `01-Research-Projects/<项目名>/PROJECT.md`（S1 产物；研究者给出的假说按 `H1：…` 每条一行编号，后续阶段按编号衔接），更新 `Meta/index.md` 与 `Meta/log.md`。
- 下游交接：锁定后的 6 要素与待查文献缺口交给 S2 `/literature-review`。
