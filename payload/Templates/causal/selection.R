# 样本自选择与内生分组：Heckman 选择模型、内生转换模型。模拟数据，已知真值，末尾断言核对。
# 换成真实数据时：改列名，删掉模拟段与 stopifnot。z 是只影响选择、不直接影响结果的变量（排除变量）。
suppressMessages(library(sampleSelection))
set.seed(7)
n <- 8000
df <- data.frame(x = rnorm(n), z = rnorm(n)); u <- rnorm(n)
e1 <- 0.6 * u + 0.8 * rnorm(n); e0 <- -0.3 * u + 0.9 * rnorm(n)

# A. 结果只对一部分样本可见：Heckman，真实系数 1
df$s <- as.integer(0.3 + 0.5 * df$x + 0.8 * df$z + u > 0)
df$w <- ifelse(df$s == 1, 1 + df$x + e1, NA)
heck <- selection(s ~ x + z, w ~ x, data = df, method = "ml")
print(summary(heck))                 # rho 的 t 检验：显著说明存在自选择

# B. 二元处理内生，两组方程不同：内生转换模型（tobit-5），给出 ATT 与 ATU
df$d <- as.integer(0.2 + 0.5 * df$x + 0.8 * df$z + u > 0)
y1 <- 2 + 0.8 * df$x + e1; y0 <- 1 + 0.5 * df$x + e0
df$y <- ifelse(df$d == 1, y1, y0)
esr <- function(df, sel = d ~ x + z, out = y ~ x) {
  m <- selection(sel, list(out, out), data = df, method = "ml")   # 第一个方程对应 d = 0，第二个对应 d = 1
  b <- coef(m); g <- model.matrix(sel, df); X <- model.matrix(out, df); kg <- ncol(g); kx <- ncol(X)
  idx <- drop(g %*% b[seq_len(kg)])
  b0 <- b[kg + seq_len(kx)]; b1 <- b[kg + kx + 2 + seq_len(kx)]
  lam <- ifelse(df$d == 1, dnorm(idx) / pnorm(idx), -dnorm(idx) / pnorm(-idx))
  eff <- drop(X %*% (b1 - b0)) + (b[["rho2"]] * b[["sigma2"]] - b[["rho1"]] * b[["sigma1"]]) * lam
  list(model = m, est = c(ATT = mean(eff[df$d == 1]), ATU = mean(eff[df$d == 0])))
}
r <- esr(df)
print(summary(r$model)); print(r$est)
# 标准误：按聚类层级重抽样后重复 esr()，取 est 的标准差
# C. 不用排除变量再估一遍：结论差别大，说明结果靠分布假设撑着
print(esr(df, sel = d ~ x)$est)

truth <- c(mean((y1 - y0)[df$d == 1]), mean((y1 - y0)[df$d == 0]))
print(truth)
stopifnot(abs(coef(heck, part = "outcome")[["x"]] - 1) < 0.1, all(abs(r$est - truth) < 0.2))
cat("OK selection\n")
