# Stata 现代计量配方与决策树（按需参考）

> 回归默认优先 Stata。编码前先用本机 `help <cmd>` / `which <cmd>` 核实版本、默认值、singleton 剔除行为与聚类选项。路径遵循 ERC 规范：脚本放 `01-Research-Projects/<项目>/code/stata/`，日志与表放 `output/{logs,tables,figures}/`，UTF-8 无 BOM，不用 `cd`。

## 1. 估计量决策树

### 1.1 双重差分（DID / Event Study）
- **单一统一时点冲击**（两组/多组同时处理，无交错进入）：
  ```stata
  reghdfe y treat_post, absorb(unit_id year) vce(cluster unit_id)
  ```
- **分批交错处理（Staggered Adoption）**（默认不只报普通 TWFE，只报时写明理由并经研究者同意；尽可能至少报告两种异质性稳健估计量，并与 TWFE 对照解释差异）：
  - Callaway & Sant'Anna (2021)：`csdid y x, ivar(unit_id) time(year) gvar(first_treat) method(dripw)`（或 Stata 19 官方 `xthdidregress aipw`）
  - Sun & Abraham (2021)：`eventstudyinteract y lead* lag*, cohort(first_treat) control_cohort(never_treat) absorb(unit_id year) vce(cluster unit_id)`
  - Borusyak, Jaravel & Spiess (2024)：`did_imputation y unit_id year first_treat, horizons(0/5) pretrend(4) autosample`
  - de Chaisemartin & D'Haultfoeuille（支持非吸收/连续处理）：`did_multiplegt_dyn y unit_id year D, effects(5) placebo(4) cluster(unit_id)`
  - Wooldridge (2021) 扩展 TWFE：`jwdid y, ivar(unit_id) tvar(year) gvar(first_treat)`

### 1.2 工具变量（IV / 2SLS）
始终显式估计并报告第一阶段，**不以 `F > 10` 作为充分检验**：
```stata
* 截面 / 普通面板 IV
ivreg2 y x_exog (endog = z), cluster(cluster_var) first
weakivtest   // Olea-Pflueger 有效 F 统计量
* e(widstat)=KP rk Wald F，e(idp)=识别不足 p，e(jp)=Hansen J 的 p；整套检验见 Templates/causal/iv.do

* 高维固定效应面板 IV
ivreghdfe y x_exog (endog = z), absorb(unit_id year) cluster(cluster_var) first
```
- 有效 F 分级判断：
  - `F >= 100`：常规 2SLS 推断通常可靠；
  - `10 <= F < 100`：常规 t 统计量偏误，补充 Anderson-Rubin / CLR 置信集（`condivreg` / `rivtest`）或 Lee et al. (2022) tF 调整；
  - `F < 10`：弱工具变量，同时给 AR 稳健区间供参考。

### 1.3 断点回归（RDD）
默认不目测带宽，采用 Calonico-Cattaneo-Titiunik MSE 最优带宽并报告 `[h/2, h, 2h]` 敏感性：
```stata
rddensity x, c(0)                         // 操纵密度检验
rdplot    y x, c(0) binselect(esmv)       // 可视化
rdrobust  y x, c(0)                       // 精确断点（模糊断点加 fuzzy(D)）
local h = e(h_l)
foreach mult in 0.5 1 2 {
    local bw = `h' * `mult'
    rdrobust y x, c(0) h(`bw')
}
```

### 1.4 聚类推断分级（按聚类数 G）
- `G >= 50`：`vce(cluster cl)`（常规 CR1）可行；
- `30 <= G < 50`：做小样本自由度校正或用 `boottest` 交叉验证；
- `G < 30`（或处理集中在少数聚类）：**默认使用野靴法（Wild Cluster Bootstrap）**；研究者可指定其他推断：
  ```stata
  reghdfe y treat_post, absorb(unit_id year) vce(cluster state_id)
  boottest treat_post, cluster(state_id) boottype(wild) weight(rademacher) reps(9999) seed(20240101)
  ```
- **双向聚类**：仅当两维度均存在真实组内相关时使用 `vce(cluster cl1 cl2)`，不把它当作“更保守”的默认项。

## 2. 标准化 Do-file 骨架（适配 ERC）
```stata
*=============================================================*
* DECISIONS LOG (review and edit before publication)
* Project   : <project_name>
* Purpose   : Main specification & robustness
* Inputs    : ${proj_data}/analysis.dta
* Outputs   : ${proj_tab}/tab_main.csv, ${proj_tab}/tab_main.tex
* Estimand  : ATT of <policy> on <outcome>
* Unit      : firm-year (asserted via isid)
* Cluster   : firm_id (G = ...)
* ASSUMPTIONS [HUMAN: please confirm]:
*   - <key assumption>
*=============================================================*

version 17.0
clear all
set more off
set seed 20240101

* 路径宏由总控或脚本顶部统一定义，不使用 cd
global proj_root "<abs_or_project_root>"
global proj_data "${proj_root}/data"
global proj_tab  "${proj_root}/output/tables"
global proj_log  "${proj_root}/output/logs"

cap log close
log using "${proj_log}/02_main_reg.log", text replace

use "${proj_data}/analysis.dta", clear
isid firm_id year
assert !missing(firm_id, year)

* 回归前变量审计（缺失率、分组逐期 N）
misstable summarize y treat_post x1 x2
tab year treated, missing

eststo clear
reghdfe y treat_post, absorb(firm_id year) vce(cluster firm_id)
eststo m1
reghdfe y treat_post x1 x2, absorb(firm_id year) vce(cluster firm_id)
eststo m2

* 导出供 paper_tools.py results import 使用的纯文本 CSV（第 0 列 ASCII row_id）
esttab m1 m2 using "${proj_tab}/tab_main.csv", ///
    replace plain csv se nostar ///
    star(* 0.10 ** 0.05 *** 0.01) ///
    stats(N r2_within, fmt(%9.0f %9.4f) labels("N" "r2_within"))

* 导出 LaTeX 三线表（booktabs）
esttab m1 m2 using "${proj_tab}/tab_main.tex", ///
    replace booktabs label se ///
    star(* 0.10 ** 0.05 *** 0.01) ///
    stats(N r2_within, fmt(%9.0fc %9.3f) labels("Observations" "Within R2"))

log close
```

## 3. 常见坑
- 交错处理直接 `reghdfe y treat_post` 而不做异质性稳健对照。
- `esttab` 未显式写 `star(* 0.10 ** 0.05 *** 0.01)` 导致与论文星号口径不一致。
- 中文环境下 Stata 导出 CSV 含 GB18030 编码，交给 `paper_tools.py results import` 前须确保 UTF-8 无 BOM 且第 0 列为唯一 ASCII `row_id`。
- 高维固定效应仍用慢速 `xtreg, fe` 或不检查 `reghdfe` 剔除的 singleton 数量。
