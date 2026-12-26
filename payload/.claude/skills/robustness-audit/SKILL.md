---
name: robustness-audit
description: "Design and audit systematic robustness matrices, sensitivity bounds (HonestDiD, Oster delta, bandwidth/polynomial grids), and specification curves logged to spec-ledger. Use for 稳健性矩阵、敏感性边界、HonestDiD、Oster、规格曲线、稳健性体检."
argument-hint: "[project folder or identification design]"
data_access_level: verified_only
task_type: open-ended
---

# Robustness Audit（稳健性与敏感性边界专项）

## 1. 目标与边界
超越“零散增删控制变量”的凑数式稳健性检验，围绕核心识别威胁构建**有理论与计量依据的系统化稳健性矩阵与敏感性边界**。所有跑过的规格必须如实登记进 `Meta/spec-ledger.json`，结果如实告诉研究者，报告哪些由研究者决定。

**先论证必要性，再选做**：每项检验先答 `.claude/skills/econometric-analysis/references/evidence-necessity.md` 第 3 节的五问，不为凑完整或假想的质疑而做；向研究者列出“值得做”和“可不做及理由”。第 2 节是备选清单，不是必做清单；研究者点哪项就做哪项。

## 2. 按识别家族构建稳健性矩阵（备选）
1. **DID 与交错 DID**：
   - 异质处理效应与负权重诊断（Bacon 分解、CS-DID / Sun–Abraham / `did_imputation` 交叉对照）；
   - 预趋势敏感性边界（HonestDiD 相对偏离 $M$ 与平滑度约束），区分“统计不显著”与“可排除的最大事前趋势”；
   - 预期效应、组别/地区线性趋势、排除同时期竞争性政策冲击与安慰剂检验（时间/空间/虚拟处理组）。
2. **工具变量（IV）**：
   - 弱工具稳健推断（Anderson–Rubin / Lee–McCrary–Moreira–Porter tF 检验）而非仅报传统 F 值；
   - 排他性约束敏感性（Conley 等近似外生性边界）、零第一阶段子样本安慰剂、单调性检查。
3. **断点回归（RDD）与聚束（Bunching）**：
   - 带宽敏感性网格（0.5x–2x 最优带宽）、局部多项式阶数（1 阶 vs 2 阶）、核函数选择与甜甜圈洞（donut-hole）检验；
   - 操纵密度检验、协变量平滑性检验；聚束设计额外检验反事实多项式阶数、排除区间宽度与优化摩擦界。
4. **未观测混淆与规格曲线（通用）**：
   - 系数稳定性与未观测选择偏误测算（Oster $\delta$ 边界与 $R_{\max}$ 设定依据）；
   - 替代聚类层级（含 Wild Cluster Bootstrap / 空间聚类）、替代样本口径（未缩尾、平衡面板、排除极端地区）、函数形式（水平值、IHS、PPML 处理零值）。

## 3. 交付与账本联动
- 输出 `01-Research-Projects/<项目>/output/robustness-matrix.md`（威胁 → 对应检验 → 规格编号 → 结论与边界），并调用 `paper_tools.py spec log` 与 `paper_tools.py results register --spec` 全量登记。
- 需补充执行估计时自适应调度 `econometrics-agent`；涉及识别假设边界争议时调度 `causal-inference-agent`；完成后可由 `academic-reviewer` 核查“跑了多少 vs 报了多少”。
