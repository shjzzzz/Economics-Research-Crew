# 研究设计手册：DID / RD / 合成控制（按需参考）

用法：按第 1 节选设计，读对应小节，套用第 8 节段落写分析计划；模板在 `Templates/causal/`（R、Stata、Python，全部用模拟数据，换数据时改变量名并删掉末尾断言）。编码前仍用本机帮助核实参数。

## 0. 回归底线（所有实证回归默认执行）
以下是默认做法，研究者指定了控制变量、固定效应或样本时按研究者的来。
1. **控制变量有文献出处**：动手前从同主题文献整理控制变量清单，每个写明定义、来源文献（走 `paper_tools.py cite` 核验）和纳入理由；按研究问题增删，增删理由记入 `analysis-plan.md`。不凭空编文献。
2. **固定效应至少二维**：面板默认单位 + 时间；按识别需要加行业×年份、省份×年份等。
3. **坏控制不放**：受处理影响的变量（中介、结果的组成部分）不因“文献放了”就纳入；时变控制优先用处理前取值 × 年份。
4. **固定效应不得吸掉处理变异**：例如处理在省×年层面分配时不能加省×年固定效应。
5. **逐步呈现**：无控制 → 加控制；二维 → 更高维固定效应；同表报告样本量变化。
6. **做不到就写明**：RD 是局部多项式，控制变量只提高精度、须处理前确定；合成控制与 SDID 用协变量调整或匹配；`contdid` 不支持协变量；纯截面没有二维面板，可用组别固定效应（如地区 + 行业）。不适用时说明原因，不硬塞。

写法示例：
- R：`feols(y ~ treat:post + x1 + x2 | id + year + ind^year, df, cluster = ~id)`
- Stata：`reghdfe y did x1 x2, absorb(id year ind#year) cluster(id)`
- Python：`pf.feols("y ~ did + x1 + x2 | id + year + ind^year", df, vcov={"CRV1": "id"})`
- 分批 DID（Callaway-Sant'Anna）：处理前协变量放 `xformla = ~ x1 + x2`。

模拟数据模板只演示估计量，不含控制变量；换真实数据时按本节补齐。

## 1. 选型
| 数据与政策形态 | 设计 | 模板 |
|---|---|---|
| 单一时点、0/1 处理 | 标准 DID | `did_standard.R/.do` |
| 单一时点、暴露强度不同且有零强度组 | 强度 DID | `did_intensity.R/.do` |
| 要识别剂量-反应曲线或边际剂量效应 | 连续 DID | `did_continuous.R` |
| 分批实施、效应可能随队列或时长变化 | 异质性稳健 DID | `did_staggered.R/.do` |
| 规则门槛决定处理 | RD（清晰/模糊） | `rd.R/.do` |
| 处理变量内生、没有可用的政策时点或门槛 | 工具变量（第一阶段 F、有效 F、识别不足、过度识别、AR 一次出齐） | `iv.R/.do`，另见 `iv-design.md` |
| 结果只对部分样本可见，或二元处理由自己选择且 IV 走不通 | Heckman 样本选择、处理效应模型、内生转换模型（须有排除变量） | `selection.R/.do`，说明见 `iv-remedies.md` 第 3 节 |
| 处理单位极少、处理前期长 | 合成控制 / SDID / 广义合成控制 | `synth.R/.do` |

## 2. 标准 DID
- 估计量：ATT。假设：平行趋势、无预期、SUTVA、处理前后样本构成稳定。
- 必做：事件研究（**优先用 95% 置信区间；效果不理想可改用 90%**，与 p<0.10 的显著标准一致）与事前系数联合检验；HonestDiD 敏感性；安慰剂时点与不应受影响的结果；同期政策排查。
- 单一时点没有“已处理组当对照”的负权重问题，不必堆交错估计量。
- 事前不显著不等于平行趋势成立；事前检验力低时报告 `pretrends` 的可探测偏离。

## 3. 强度 DID
- 设定：`Y = β·(Dose_i × Post_t) + 单位 FE + 时间 FE`。
- 关键区别：比较高、低强度组得到的斜率，要按“剂量的因果效应”解释，需要**强平行趋势**（各剂量组在任一剂量下的潜在趋势相同，排除按收益选择剂量），比普通平行趋势强。只有普通平行趋势时，可识别的是各剂量组相对零剂量的 ATT(d|d)，不能把组间差直接当剂量效应。
- 必做：按剂量分组的事件研究（看单调性）；剂量与处理前特征的相关性表；说明剂量在政策前确定且不受预期影响。
- 没有零强度组：考虑 `did_had`（de Chaisemartin 等；要求处理前剂量全为 0、有接近零剂量的单位），否则降低措辞强度。

## 4. 连续 DID
- 估计对象：ATT(d)（剂量 d 对零剂量）与 ACRT(d)（边际剂量效应）；后者依赖强平行趋势。
- 工具：R `contdid::cont_did`（0.1.3 版：不支持协变量与离散剂量；早期版本，主结果须与第 3 节设定互相对照）。非吸收或反复变动的剂量用 `did_multiplegt_dyn`（`continuous` 选项）。
- 必做：剂量分布图；曲线只在有数据支撑的剂量区间解读；事件研究看事前。

## 5. 异质性处理效应与分批实施
- 先做 Goodman-Bacon 分解看 TWFE 里“已处理作对照”的权重。
- 主估计量事先选定一个，其余作稳健性，不按结果挑：Callaway-Sant'Anna（可带协变量、DR）；插补法 BJS 或 Gardner 两阶段（效率高，依赖无预期与事前趋势设定）；Sun-Abraham（事件研究，需干净对照队列）；de Chaisemartin-D'Haultfoeuille（处理可撤销、非二元）。
- 必报：对照组定义（从未处理/尚未处理）、预期期、各队列样本量、聚合权重。
- 分组异质性（机制用）在分析计划中预设，不事后挖掘。

## 6. RD
- 假设：潜在结果在断点处连续；个体不能精确操纵配置变量；断点处没有其他政策同时跳变。
- 主设定：局部线性、三角核、MSE 最优带宽；推断用稳健偏差校正区间；不用全局高阶多项式。
- 必做：密度检验、协变量连续性、带宽 h/2 与 2h、甜甜圈、假断点；小样本或离散配置变量用局部随机化（`rdlocrand`）或 `RDHonest`。多断点用 `rdmulti`，功效用 `rdpower`。
- 结论只对断点附近总体（模糊 RD 为依从者）。

## 7. 合成控制 / SDID / 广义合成控制
- 经典 SCM：单一或极少处理单位、处理前期长、处理单位落在对照池凸包内。
- SDID：同时加单位与时间权重；处理单位少时用 placebo 推断（要求同方差性假设）。
- 广义合成控制与 fect：多处理单位、分批、交互固定效应；处理前期太短不可用。
- 必做：处理前拟合（RMSPE）、空间与时间安慰剂、留一对照单位、剔除受溢出污染的对照。拟合差就不报效应。

## 8. 研究设计段落模板（方括号须由研究者填，数字只来自结果账本）
> **识别策略**。本文利用［政策名称、文号、发文日与生效日］带来的［单位间处理状态/强度/时点/门槛］差异，识别［处理］对［结果］的［ATT / ATT(d) / 断点处局部效应］。处理组为［定义］，对照组为［定义及理由］。
> **估计方程**。［方程］；固定效应为［…］，标准误聚类到［政策分配层级］（聚类数 G＝［…］）。
> **识别假设与检验**。核心假设是［平行趋势/强平行趋势/连续性］。其可能因［具体威胁］而不成立；本文以［检验］评估。若出现［证伪结果］，则结论相应降为［措辞］。
> **稳健性**。［预设清单］。
> **局限**。估计对象限于［人群/剂量区间/断点邻域］，不能外推到［…］。

## 9. GitHub 工具与资料（2026-12-25 查得；许可以仓库 LICENSE 为准）
| 用途 | 仓库 | 语言 / 命令 |
|---|---|---|
| CS 分批 DID | github.com/bcallaway11/did ； DR：pedrohcgs/DRDID | R；Stata `csdid drdid`；Python `csdid`、StatsPAI |
| 连续 DID | bcallaway11/contdid | R |
| 固定效应与 Sun-Abraham | lrberge/fixest ； sergiocorreia/reghdfe ； lsun20/EventStudyInteract | R、Stata |
| 插补与两阶段 | borusyak/did_imputation ； kylebutts/didimputation ； kylebutts/did2s | R、Stata |
| dCDH 系列 | Credible-Answers/did_multiplegt_dyn ； …/did_had ； …/did_multiplegt_stat | `_dyn` R、Stata；`did_had` Stata 已装 |
| 趋势敏感性与功效 | asheshrambachan/HonestDiD ； mcaceresb/stata-honestdid ； jonathandroth/pretrends | R；Stata `honestdid` |
| RD | github.com/rdpackages（rdrobust rddensity rdlocrand rdmulti rdpower）； kolesarm/RDHonest | rdrobust 等 R、Stata |
| 合成控制 | synth-inference/synthdid ； Daniel-Pailanir/sdid ； ebenmichael/augsynth ； xuyiqing/gsynth 、fect ； nppackages/scpi | R、Stata `sdid`；Python `scpi_pkg` 安装需 C++ 编译器 |
| 少聚类推断 | droodman/boottest ； s3alfisc/fwildclusterboot | Stata、R |
| Python | py-econometrics/pyfixest | 含 `did2s`、`lpdid`；RD 用 rdpackages 的 Python 包 |
| 学习与范例 | asjadnaqvi/DiD（方法追踪）； Mixtape-Sessions/Advanced-DID ； paulgp/applied-methods-phd | 只读参考，不照抄代码 |

方法原文（Callaway-Sant'Anna、Callaway 等连续处理、Rambachan-Roth、Arkhangelsky 等、Cattaneo 等）写进论文前照常走 `paper_tools.py cite` 核验。

## 10. 较新的方法（用前先读原文与本机帮助）
| 方法 | 解决什么 | 工具 | 注意 |
|---|---|---|---|
| 局部投影 DID（Dube、Girardi、Jordà、Taylor） | 分批处理的动态效应，用“干净对照”避免负权重 | R `lpdid`；Stata `lpdid`；Python `pyfixest.lpdid` | 各期样本不同，须报告样本量 |
| 扩展 TWFE（Wooldridge） | 队列×时期全交互，可用于 Poisson 等非线性 | R `etwfe`；Stata `jwdid` | 依赖所设对照组与无预期 |
| 异质性采纳设计（没有未处理单位） | 全部单位同时受处理、强度不同 | `did_had`（R `DIDHAD`、Stata） | 需要有接近零剂量的单位 |
| 增广合成控制（Ben-Michael 等） | 处理前拟合不完美时做偏差校正 | R `augsynth`；Python `statspai.augsynth` | 允许负权重，须报告外推程度 |
| 预测区间合成控制（Cattaneo 等） | 多处理单位、分批的推断 | R `scpi` | 区间依赖样本外不确定性设定 |
| 边界/二维断点（Cattaneo 等） | 地理边界或双分数门槛 | R `rd2d` | 效应沿边界变化，须指明位置 |
| 事前趋势功效（Roth） | “不显著”到底能排除多大偏离 | R `pretrends` | 与 HonestDiD 一起报告 |

核对状态（2026-12-25，模拟数据）：R、Stata、Python 模板均实跑通过；连续 DID 模板只验证能运行，未核对数值。使用前按本机帮助确认各包版本与参数。

## 11. 常见研究情境的设计方案
每套给出主设定、备选和最先要排除的威胁；动手前写进 `analysis-plan.md`。

### A. 政策分批试点（地区或企业逐批纳入）
- 主：Callaway-Sant'Anna，对照用尚未处理；备：插补法、LP-DiD；TWFE 只作对照并做分解。
- 先排除：试点非随机选择（按处理前特征预测入选批次）、预期效应、邻近地区溢出（剔除相邻单位重估）。
- 证伪：前导期系统性偏离，或剔除首批/末批后结论反转。

### B. 全国统一改革，各单位暴露程度不同
- 主：强度 DID，剂量用改革前指标固定；备：剂量分组事件研究、连续 DID；无零剂量组用异质性采纳设计。
- 先排除：剂量与处理前趋势相关（高剂量地区本来增长更快）、同期政策按同一维度分配。
- 措辞：没有强平行趋势时只说“暴露程度高的单位相对变化更大”。

### C. 资格门槛或考核线
- 主：局部线性 RD；模糊 RD 报第一阶段。门槛逐年变化时用标准化配置变量并做 `rdmulti`。
- 先排除：操纵（密度检验、堆积形状）、门槛同时决定其他政策。有明显堆积时转聚束估计，不硬做 RD。

### D. 单个省份或极少数地区改革
- 主：SDID；备：经典或增广合成控制；省内有边界时加边界断点。
- 先排除：对照池受溢出污染、处理前期太短。拟合差就换设计，不报效应。

### E. 税率或规则在区间内跳变（拐点、缺口）
- 主：聚束估计；备：以改革前后分布变化做差分聚束。
- 先排除：整数偏好与报告堆积（用无政策区间或年份作反事实）。

### 方案写法
研究问题 → 制度冲击要素（发文日、生效日、对象、门槛或批次）→ 估计对象 → 主设定 → 核心假设与威胁—检验矩阵 → 样本与聚类 → 证伪条件 → 可辩护的措辞强度（套用第 8 节）。
