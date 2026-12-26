# R 现代计量配方与决策树（按需参考）

> 当 Stata 缺少对应前沿命令（如 `grf` 因果森林、`HonestDiD`、`did`/`didimputation` 某些扩展、复杂 `modelsummary`）或研究者偏好 R 时使用。编码前用 `?fn`、`args(fn)`、`packageVersion("pkg")` 核实本机参数与版本。

## 1. 估计量决策树

### 1.1 双重差分（DID / Event Study）
- **单一统一时点冲击**：
  ```r
  library(fixest)
  m_twfe <- feols(y ~ treat_post | unit_id + year, data = df, cluster = ~unit_id)
  ```
- **分批交错处理（Staggered Adoption）**（默认 `Callaway & Sant'Anna`，建议至少交叉报告 2 种）：
  - Callaway & Sant'Anna (2021)：`did::att_gt(yname="y", tname="year", idname="unit_id", gname="first_treat", data=df)` + `did::aggte(..., type="dynamic")` / `type="simple"`
  - Sun & Abraham (2021)：`fixest::feols(y ~ sunab(first_treat, year) | unit_id + year, data = df, cluster = ~unit_id)`
  - Borusyak, Jaravel & Spiess (2024)：`didimputation::did_imputation(data=df, yname="y", gname="first_treat", tname="year", idname="unit_id", horizon=TRUE, pretrends=-4:-2)`
  - de Chaisemartin & D'Haultfoeuille：`DIDmultiplegtDYN::did_multiplegt_dyn(...)`
  - 平行趋势敏感性：`HonestDiD::createSensitivityResults_relativeMagnitudes(...)`

### 1.2 工具变量（IV / 2SLS）
始终显式报告第一阶段，结合 Olea-Pflueger 有效 F、Anderson-Rubin 置信集与 Lee et al. (2022) tF 调整：
```r
m_iv <- feols(y ~ x1 + x2 | unit_id + year | endog ~ z, data = df, cluster = ~unit_id)
summary(m_iv, stage = 1)
fitstat(m_iv, ~ ivf1 + ivwald1)

# 有效 F < 100 时使用 ivDiag 或 ivmodel 报告弱工具稳健区间（AR / tF）
# ivDiag::ivDiag(data = df, Y = "y", D = "endog", Z = "z", controls = c("x1"), cl = "unit_id")
```
- `F >= 100`：常规 2SLS 推断可靠；`10 <= F < 100`：报告 AR 置信集或 tF 调整；`F < 10`：同时给 AR 稳健区间供参考，注明弱工具与稳健区间。

### 1.3 断点回归（RDD）
```r
library(rdrobust)
library(rddensity)

dens <- rddensity(X = df$running_var, c = 0)
rdplot(y = df$y, x = df$running_var, c = 0)
rd_main <- rdrobust(y = df$y, x = df$running_var, c = 0) # 模糊断点加 fuzzy = df$D

# 带宽敏感性 [h/2, h, 2h]
h_opt <- rd_main$bws["h", "left"]
rd_sens <- lapply(c(0.5, 1, 2), function(m) rdrobust(df$y, df$running_var, c = 0, h = h_opt * m))
```

### 1.4 聚类推断分级（按聚类数 G）
- `G >= 50`：`feols(..., cluster = ~unit_id)`（CR1）；
- `30 <= G < 50`：`clubSandwich::vcovCR(mod, cluster = df$cl, type = "CR2")`；
- `G < 30`：**Wild Cluster Bootstrap**：
  ```r
  library(fwildclusterboot)
  dqrng::dqset.seed(20240101)
  boot_res <- boottest(m_twfe, param = "treat_post", clustid = "state_id", B = 9999, type = "rademacher")
  ```

## 2. 标准化脚本骨架
```r
# ============================================================
# DECISIONS LOG (review and edit before publication)
# Estimand : ATT of <policy> on <outcome>
# Unit     : firm-year (asserted via !anyDuplicated)
# Cluster  : firm_id (G = ...)
# ASSUMPTIONS [HUMAN: please confirm]:
#   - <key assumption>
# ============================================================

set.seed(20240101)
library(dplyr)
library(fixest)
library(modelsummary)

# 1. 读入并断言主键唯一
df <- arrow::read_parquet("data/analysis.parquet")
stopifnot(!anyDuplicated(df[, c("firm_id", "year")]), !anyNA(df$firm_id), !anyNA(df$year))

# 2. 样本瀑布日志
log_filter <- function(d, label) {
  message(sprintf("[%s] N=%d, units=%d", label, nrow(d), n_distinct(d$firm_id)))
  d
}
df <- df |> log_filter("raw") |> filter(!is.na(y)) |> log_filter("non-missing y")

# 3. 估计与导出（同时输出 LaTeX 表与供 results import 的规整 CSV）
m1 <- feols(y ~ treat_post | firm_id + year, data = df, cluster = ~firm_id)
m2 <- feols(y ~ treat_post + x1 + x2 | firm_id + year, data = df, cluster = ~firm_id)
etable(m1, m2, tex = TRUE, file = "output/tables/tab_main.tex", style.tex = style.tex("aer"))
```

## 3. 常见坑
- 事件研究图默认 95% 置信区间，效果不理想可换 90%：`iplot(m, ci_level = 0.90)`；`did` 包在 `att_gt()`、`aggte()` 里写 `alp = 0.10`。同一张图水平一致并在图注写明。
- 面板回归误用 `lm()` 而非 `fixest::feols()`（速度慢且聚类/高维 FE 易错）。
- 忽略 `fixest` 默认自动剔除 singleton 的样本量变化，未在表注与 `analysis-log.md` 中核对 N。
- 交错处理事件研究中未注明基期（默认 `-1`）或未检查样本构成变化（unbalanced horizons）。
