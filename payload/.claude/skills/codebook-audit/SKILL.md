---
name: codebook-audit
description: "Audit microdata codebooks, variable distributions, missingness, cross-wave definition drift, winsorization sensitivity, and sample waterfalls before estimation. Use for 数据字典体检、变量体检、口径漂移、跨波次口径、样本瀑布、codebook."
argument-hint: "[dataset path or project folder]"
data_access_level: verified_only
task_type: open-ended
---

# Codebook Audit（微观数据字典与口径体检）

## 1. 目标与边界
在正式估计（S5）前，对微观调查（如 CFPS、CHFS、CGSS）、税务/行政记录或上市公司面板执行系统化变量与口径审计，把“主键重复、跨波次题项变更、缺失机制偏差、极端值/缩尾敏感性”暴露在回归之前。严禁改写 `03-Data/raw` 原始数据。

## 2. 核心审计流程
1. **主键与面板结构核验**：
   - 核查个体/家庭/企业 ID 与年份/波次主键是否唯一；
   - 统计非平衡面板的进入、退出（attrition）与跨期追踪率，检查流失是否与处理状态或核心结果相关。
2. **跨波次与跨库口径漂移（Cross-Wave Drift）**：
   - 逐波次核对核心变量（收入、消费、税负、家庭成员边界、代际转移等）的问卷题项、计量单位（元/万元、名义/实际）、编码规则（如 `-8/-9` 特殊缺失码）是否发生变化；
   - 存在口径变更的波次必须显式记录对齐方式与稳健性替代口径，不静默混拼。
3. **分布、缺失机制与极端值诊断**：
   - 输出核心变量的均值、中位数、P1/P5/P95/P99、零值占比、负值占比与缺失率；
   - 区分结构性零值与缺失值，对比未缩尾 vs 1%/99% 缩尾 vs 截尾对均值和离散度的影响。
4. **样本筛选瀑布账本（Sample Waterfall）**：
   - 按步骤记录每条筛选规则（缺失剔除、年龄/行业限定、合并未匹配、singleton 吸收）剔除了多少观测与多少个体，核对最终估计样本的精确分母。
5. **变量构造与代理对应检查**：
   - 核对每个实证变量与理论概念的对应关系，标出可能的测量误差方向（经典衰减偏误或非经典相关误差）。
   - 核对核心变量的测量有没有文献依据：读原文的变量定义部分，记作者年份、页码和与本项目的差别；没有先例的标“自创”并写理由。

## 3. 交付与协作
- 输出 `01-Research-Projects/<项目>/data/codebook-audit.md`（变量字典表含文献依据、口径漂移清单、样本筛选瀑布表；写论文数据节时直接取用，见 `paper-draft/references/data-description.md`）及可复现审计脚本（存入 `code/`，遵循 `DECISIONS LOG` 规范）。
- 发现口径或清洗缺口可自适应衔接 `/econometric-analysis`（`econometrics-agent`）；涉及制度口径核实时衔接 `/policy-analysis`（`policy-analysis-agent`）。
