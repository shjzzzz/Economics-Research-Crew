# 合成控制类：经典 SCM（Synth，单一处理单位）与广义合成控制（gsynth / fect，多处理单位）。
# 模拟数据为交互固定效应，真实效应 = 4。SDID 见 synth.do（Stata sdid）。
suppressMessages({library(Synth); library(gsynth)})
set.seed(6)
N <- 30; TT <- 30; T0 <- 20
f <- cumsum(rnorm(TT, 0.3, 0.5))
lam <- c(0.8, runif(N - 1, 0.2, 1.4))
df <- expand.grid(id = 1:N, t = 1:TT)
df$d <- as.integer(df$id == 1 & df$t > T0)
df$y <- 10 + lam[df$id] * f[df$t] + 4 * df$d + rnorm(nrow(df), sd = 0.3)
df$name <- paste0("u", df$id)

# 1. 经典合成控制：用处理前逐期结果作预测变量
dp <- dataprep(foo = df, predictors = NULL, dependent = "y", unit.variable = "id",
  time.variable = "t", unit.names.variable = "name", treatment.identifier = 1,
  controls.identifier = 2:N, time.predictors.prior = 1:T0, time.optimize.ssr = 1:T0,
  time.plot = 1:TT, special.predictors = lapply(seq(2, T0, 3), function(s) list("y", s, "mean")))
so <- synth(dp)
gap <- dp$Y1plot - dp$Y0plot %*% so$solution.w
cat("pre RMSPE:", sqrt(mean(gap[1:T0]^2)), " ATT:", mean(gap[(T0 + 1):TT]), "\n")
# 空间安慰剂：逐个假设某个对照单位受处理，比较 事后/事前 RMSPE 比，见 synth.do 或循环上面代码。

# 2. 广义合成控制（交互固定效应，因子数交叉验证）
gs <- gsynth(y ~ d, data = df, index = c("id", "t"), force = "two-way", r = c(0, 3),
             CV = TRUE, se = TRUE, nboots = 200, inference = "parametric", parallel = FALSE)
print(gs$est.avg)

# 3. 合成 DID（synthdid）与增广合成控制（augsynth）
Y <- matrix(df$y[order(df$id, df$t)], N, TT, byrow = TRUE)
Y <- Y[c(2:N, 1), ]                                  # 处理单位放最后一行
tau <- synthdid::synthdid_estimate(Y, N0 = N - 1, T0 = T0)
cat("SDID:", tau, " se:", sqrt(vcov(tau, method = "placebo")), "\n")
asc <- augsynth::augsynth(y ~ d, unit = id, time = t, data = df, progfunc = "Ridge", scm = TRUE)
asc_att <- summary(asc, inf_type = "jackknife+")$average_att$Estimate
cat("ASCM:", asc_att, "\n")
stopifnot(abs(as.numeric(tau) - 4) < 1.5, abs(asc_att - 4) < 1.5)

stopifnot(abs(mean(gap[(T0 + 1):TT]) - 4) < 1, abs(gs$est.avg[1] - 4) < 1)
cat("OK synth\n")
