---
name: causal-inference-audit
description: "Audit an economics causal identification strategy (DID, IV, RDD, Bunching, Synthetic Control): estimand, assumptions, threats, modern diagnostics, threat-to-test matrix and permissible causal wording. Use for 识别策略、因果识别、DID、双重差分、事件研究、IV、工具变量、RDD、断点回归、聚束、平行趋势、内生性、稳健性设计."
argument-hint: "[design, model or proposal]"
data_access_level: redacted
task_type: open-ended
---

# Causal Inference Audit（S4：识别审查、威胁—检验矩阵与因果措辞强度）

## 1. 目标
在跑回归之前审查研究设计的因果可信度，产出**分析计划核心**（威胁—检验—证伪矩阵 + 设计能支撑的因果措辞强度）。本 Skill 侧重审查设计；回归通常随后交给 S5 `/econometric-analysis`，需要时在此做快速探查也可以。

## 2. 前置读取
- 读取 `Meta/research-standards.md`、`07-Methods/` 既有方法笔记。
- 若处于项目 S4：读取 `PROJECT.md`、S3 理论假说与制度/政策冲击要素表（发文日/生效日/门槛/试点表/同期改革）。

> 第 2 步可逐条回答；第 3 步的分方法诊断按设计挑选，不必全做。

## 3. 流程与委派
- **委派**：复杂识别诊断与替代设计比对可派出 `causal-inference-agent`（按 `Templates/handoff.md` 交接）。
- **选型与范例**：DID（标准/强度/连续/异质性）、RD、合成控制的选型表、GitHub 工具清单、研究设计段落模板见 `references/design-playbook.md`；可运行代码在 `Templates/causal/`。
- **写作衔接**：实证部分的展开顺序见 `.claude/skills/paper-draft/references/empirics.md`。
1. **锁定目标 Estimand**：明确处理变量 $D$、结果变量 $Y$、观测单位、时间点、目标人群与估计量（ATT / ATE / LATE / 局部弹性）。
2. **识别核查**（逐条给出制度/数据依据）：
   - **冲击外生性**：政策为何在此时/此地/此类主体发生？谁选择了处理？
   - **分组可比性**：处理组与对照组如何界定？两组的入样条件逐条列出，是否一致？是否存在结构性不可比或污染对照（contaminated controls）？
   - **机械因果**：先看对照组的结果均值。若按定义不可能出现该结果（如“住院费由户外人员代付”对未住院家庭恒为 0），处理组与对照组之差只是处理组内部的比例，只能作描述性事实，不宜写成因果或条件因果；只在处理组内做的剂量或分组比较同理。可降低措辞强度，或换一个对照组也可能发生的结果。
   - **同期政策/冲击**：同一窗口内是否存在其他财政、监管或宏观冲击？
   - **预期效应（Anticipation）**：政策发文日早于生效日时，主体是否提前调整？
   - **样本选择与流失**：处理本身是否导致企业进入/退出、登记类型切换或申报口径变化？
   - **统计与会计口径的政策变化**：样本期内的统计口径、会计准则、预算科目或数据来源调整（如科目改列、税制转换、人口统计换源）是否与处理时点重合、是否在处理组与对照组间不均匀；口径断点会伪装成处理效应。查清每次调整的文件与生效年份，写进威胁—检验矩阵（统一口径重算、剔除断点年份、分段估计或以不受影响的口径作安慰剂）。
   - **推断、聚类层级与统计功效**：处理在哪一层级分配，标准误是否在该层级聚类？按聚类数 G 分级：`G >= 50` 常规 CR1 可行；`30 <= G < 50` 用 CR2 或小样本校正；`G < 30`（或处理集中在少数聚类）默认用野靴法（Wild Cluster Bootstrap）。双向聚类仅在两维均存在真实组内相关时使用。事前设计须核查样本量与最小可检测效应量（MDE，考虑聚类设计效应、流失与多重检验）；对不显著结果**不用事后观测功效（post-hoc power）辩护**，改报 MDE 敏感性或置信区间。
3. **分方法现代应用微观计量诊断**：
   - **DID / 交错 DID**：先区分**单一统一时点 DID** 与**分批交错 DID**。单一时点冲击不存在“已处理组充当晚处理组对照”的负权重问题，用标准高维固定效应 DID + 有效识别权重分解（Aronow-Samii 2016）+ 改革前安慰剂 + HonestDiD 敏感性，无需机械引入 Callaway-Sant'Anna、Sun-Abraham、stacked DID；分批交错处理时再做 Goodman-Bacon 分解与异质性稳健估计。统一核查：平行趋势（强调“事前系数不显著 ≠ 平行趋势成立”）与事前检验力（Rambachan-Roth / HonestDiD）、以存量属性分组时“设立队列×年份”的共线性、衍生指标跨期前值回填（forward-fill）造成的伪连续、溢出与 SUTVA、坏控制排查。
   - **IV**：找 IV、筛选与自行构造见 `references/iv-design.md`。相关性与弱工具检验（显式报告第一阶段与 Olea-Pflueger 有效 F：`F >= 100` 常规 2SLS 推断可行；`10 <= F < 100` 须补充 Anderson-Rubin 置信集或 Lee et al. 2022 tF 调整，不以 `F > 10` 为充分标准；`F < 10` 不做常规 2SLS 因果推断）、排他性约束（含零一阶段/简化式安慰剂检验）、单调性与 LATE 依从者画像；份额移动（Shift-Share / Bartik）区分外生份额（GPSS）与外生冲击（BHJ）。
   - **RDD / 聚束（Bunching）**：配置变量连续性与操纵密度检验（McCrary / CJM）、甜甜圈断点（Donut-hole）、局部多项式带宽与核函数敏感性、税率拐点/缺口（Kink/Notch）的优化摩擦与反事实分布假设。
   - **合成控制（SCM / SDID）**：备选池排除受污染单位、事前拟合质量、空间/时间安慰剂推断、权重稀疏性。
   - **机器学习因果估计（DML / 因果森林 / 双重稳健 DID）**：机器学习只估计干扰函数（结果模型、倾向得分）或处理效应异质性，**不提供识别**，因果措辞强度仍由上面的设计决定。
     - **双重机器学习（DML，Chernozhukov et al. 2018）**：用于条件独立或已有识别设计下的高维控制。核查：只放处理前变量（坏控制不因“交给机器学习”而消失）；交叉拟合并多次重复分折，报告中位数；面板与聚类数据按聚类单位分折；倾向得分重叠（报告分布与截尾规则）；报告学习器、折数与重复次数，并与线性设定对照。工具：Stata 19 `xporegress`/`xpoivregress`，R/Python `DoubleML`。
     - **因果森林（Wager-Athey 2018；Athey-Tibshirani-Wager 2019）**：只回答“效应对谁更大”。核查：诚实分裂（honesty）；平均效应用 AIPW 汇总；用 `test_calibration` 检验异质性是否存在；异质性维度在分析计划中预设，用最佳线性投影（BLP）或按样本外 CATE 分位数分组的 GATES/RATE 报告；面板数据设聚类；单个观测的 CATE 不作结论。工具：R `grf`（`causal_forest`、`average_treatment_effect`、`test_calibration`、`best_linear_projection`、`rank_average_treatment_effect`），Stata 19 `cate`（`po`/`aipw`，GATE/GATES）。
     - **双重稳健 DID（Sant'Anna-Zhao 2020）**：条件平行趋势需要控制处理前协变量时使用；交错处理配合 Callaway-Sant'Anna（R `did`，Stata 19 `xthdidregress aipw`）。
     - 使用 Python `DoubleML`/`econml` 或社区命令前先查本机版本与帮助文档；本机没有所需的新方法时，可建议安装并写明包名、版本与来源（Stata 官方更新或 SSC、CRAN、PyPI；GitHub 说明来源），Python 包默认用 `uv pip install` 装进 3.14 环境（不用 `pip`）。
   - **诊断不过时，主结论跟着改**（默认做法；研究者有理由可例外，并记入 `analysis-log.md`）：

     | 设计 | 触发 | 主文怎么写 |
     |---|---|---|
     | DID | 处理前趋势有偏离，或 HonestDiD 相对偏离的临界 $M$ 小于 1 | 写明结论对趋势偏离敏感，不写“平行趋势成立”；不靠换基期、删前导期让检验通过；单独报告或剔除有问题的批次并写明 |
     | IV | 有效 F 小于 10 | 以 Anderson-Rubin 置信集为主，不以 2SLS 点估计作主结论；置信集无界就如实写识别信息不足 |
     | RDD | 密度检验拒绝，或处理前协变量在断点处跳跃 | 不把断点估计写成因果效应；先查清操纵来源，甜甜圈断点只作敏感性，不能补救识别 |
     | 合成控制 | 处理前拟合差 | 不报告效应，换备选池或换设计 |
     | 倾向得分、加权 | 重叠不足、大量截尾 | 不写总体平均效应，只对重叠人群下结论 |
     | 任何聚类推断 | 处理组或对照组聚类不超过 6 个 | 野靴法也可能失真，加做按分配方式置换的随机化推断并同时报告 |

     没做的诊断写“未检验”和原因，不算通过。
4. **严格区分“诊断”与“证明”**：将每条核心假设标为“可检验 / 部分可检验 / 不可检验”，分离内部有效性与外部有效性。
5. **构建威胁—检验—证伪矩阵**：把每一条具体识别威胁映射到对应诊断/稳健性/安慰剂检验，并写明**什么结果会证伪主结论**（直接写入 `Templates/analysis-plan.md` 与后续 S8 论文第 7 节）。矩阵每行写明检验对象（`PROJECT.md` 的 `H#` 或 S3 的 `M#`）与预设规格 id（`<项目>.sN`）；冻结前运行 `python .claude/scripts/orchestrator.py links`，可确保每条假说和机制都有检验行。
6. **系数经济含义与因果措辞强度**：明确核心系数 $\beta$ 的单位、适用人群、经济量级合理区间，并给出本设计**可辩护的因果措辞强度**（因果 / 条件因果 / 仅相关）。

## 4. 产出与知识回流
- 输出：识别审查报告 + 基于 `Templates/analysis-plan.md` 的预设分析计划（研究者确认后可冻结，作为 S4 产物与 S8 措辞依据）。
- 通用方法论经验可沉淀至 `07-Methods/`（`type: method`），更新 `Meta/index.md` 与 `Meta/log.md`。
