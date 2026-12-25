# 标准 DID（单一政策时点）+ 事件研究 + HonestDiD 敏感性。模拟数据，真实 ATT = 2。
# 换成真实数据时：改列名，删掉末尾 stopifnot。
suppressMessages({library(fixest); library(HonestDiD)})
set.seed(1)
df <- expand.grid(id = 1:200, year = 2010:2019)
df$treat <- as.integer(df$id <= 100)
df$post  <- as.integer(df$year >= 2015)
df$y <- rnorm(200)[df$id] + 0.3 * (df$year - 2010) + 2 * df$treat * df$post + rnorm(nrow(df))

# 1. 基准：双向固定效应，聚类到政策分配层级
m <- feols(y ~ treat:post | id + year, df, cluster = ~id)
print(etable(m))
# 2. 事件研究：以政策前一年为基期
es <- feols(y ~ i(year, treat, ref = 2014) | id + year, df, cluster = ~id)
print(coeftable(es))
print(wald(es, "year::201[0-3]"))   # 事前系数联合检验；不显著不等于平行趋势成立
# 3. 敏感性：允许事后偏离不超过事前最大偏离的 Mbar 倍
sens <- createSensitivityResults_relativeMagnitudes(
  betahat = coef(es), sigma = matrix(vcov(es), length(coef(es))), numPrePeriods = 4, numPostPeriods = 5,
  Mbarvec = c(0.5, 1), gridPoints = 200)
print(sens)

# 4. 事前检验功效（pretrends，GitHub: jonathandroth/pretrends）：50% 功效下能察觉多大的线性趋势偏离
if (requireNamespace("pretrends", quietly = TRUE))
  print(pretrends::slope_for_power(sigma = matrix(vcov(es), length(coef(es))), targetPower = 0.5,
                                   tVec = c(2010:2013, 2015:2019), referencePeriod = 2014))

stopifnot(abs(coef(m)[[1]] - 2) < 0.4)
cat("OK did_standard\n")
