# 强度 DID（单一时点，各单位暴露强度不同，含零强度组）。模拟数据，每单位剂量效应 = 3。
# 系数含义要靠额外假设：β×dose 按因果解释需要“强平行趋势”且效应对剂量线性（见设计手册）。
suppressMessages(library(fixest))
set.seed(2)
dose_i <- c(rep(0, 100), runif(300, 0.1, 1))
df <- expand.grid(id = 1:400, year = 2010:2019)
df$dose <- dose_i[df$id]
df$post <- as.integer(df$year >= 2015)
df$y <- rnorm(400)[df$id] + 0.2 * (df$year - 2010) + 3 * df$dose * df$post + rnorm(nrow(df))

m  <- feols(y ~ dose:post | id + year, df, cluster = ~id)
es <- feols(y ~ i(year, dose, ref = 2014) | id + year, df, cluster = ~id)
# 分组版：零强度为对照，检查剂量-反应是否单调（放松线性）
df$bin <- cut(df$dose, c(-Inf, 0, quantile(dose_i[dose_i > 0], c(1/3, 2/3)), Inf),
              labels = c("zero", "low", "mid", "high"))
mb <- feols(y ~ i(bin, post, ref = "zero") | id + year, df, cluster = ~id)
print(etable(m, mb)); print(coeftable(es))

stopifnot(abs(coef(m)[[1]] - 3) < 0.4, !is.unsorted(coef(mb)))
cat("OK did_intensity\n")
