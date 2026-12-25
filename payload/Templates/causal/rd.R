# 清晰断点 RD（模糊断点加 fuzzy = 实际处理变量）。模拟数据，断点处真实效应 = 1.5。
suppressMessages({library(rdrobust); library(rddensity)})
set.seed(5)
n <- 4000
x <- runif(n, -1, 1); z <- rnorm(n)                   # z 为处理前协变量
y <- 0.8 * x + 0.5 * x^2 + 1.5 * (x >= 0) + rnorm(n, sd = 0.5)

main <- rdrobust(y, x, c = 0, p = 1, kernel = "triangular", bwselect = "mserd")
summary(main)                                         # 推断看 Robust 行
summary(rddensity(x, c = 0))                          # 配置变量操纵检验
summary(rdrobust(z, x, c = 0))                        # 协变量在断点处应无跳跃
h <- main$bws["h", "left"]
for (k in c(0.5, 1, 2)) cat("h x", k, ":", rdrobust(y, x, c = 0, h = k * h)$coef[1], "\n")
for (r in c(0.02, 0.05)) { keep <- abs(x) > r; cat("donut", r, ":", rdrobust(y[keep], x[keep])$coef[1], "\n") }
for (c0 in c(-0.5, 0.5)) { s <- if (c0 < 0) x < 0 else x >= 0; cat("placebo", c0, ":", rdrobust(y[s], x[s], c = c0)$coef[1], "\n") }
pdf(NULL); rdplot(y, x, c = 0); invisible(dev.off())

stopifnot(abs(main$coef[1] - 1.5) < 0.3)
cat("OK rd\n")
