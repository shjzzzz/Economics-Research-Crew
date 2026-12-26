# 工具变量（2SLS）：第一阶段 F 与合格检验一次出齐。模拟数据，真实效应 = 1，OLS 偏大。
# 换成真实数据时：改列名与 ctrl、fe、cl，删掉模拟段和末尾 stopifnot。适用于一个内生变量、一个或多个工具变量。
suppressMessages({library(fixest); library(ivDiag)})
set.seed(3)
df <- expand.grid(id = 1:400, year = 2011:2016)
n <- nrow(df); u <- rnorm(n)
df$z1 <- rnorm(n); df$z2 <- rnorm(n); df$x1 <- rnorm(n)
df$d <- 0.5 * df$z1 + 0.3 * df$z2 + 0.2 * df$x1 + 0.8 * u + rnorm(400)[df$id] + rnorm(n)
df$y <- 1 * df$d + 0.5 * df$x1 + u + rnorm(400)[df$id] + rnorm(n)

iv_tests <- function(df, y, d, z, ctrl, fe, cl) {
  rhs <- paste(ctrl, collapse = " + "); f <- paste(fe, collapse = " + "); G <- as.formula(paste0("~", cl))
  ols <- feols(as.formula(sprintf("%s ~ %s + %s | %s", y, d, rhs, f)), df, cluster = G)
  s1  <- feols(as.formula(sprintf("%s ~ %s + %s | %s", d, paste(z, collapse = " + "), rhs, f)), df, cluster = G)
  rf  <- feols(as.formula(sprintf("%s ~ %s + %s | %s", y, paste(z, collapse = " + "), rhs, f)), df, cluster = G)
  iv  <- feols(as.formula(sprintf("%s ~ %s | %s | %s ~ %s", y, rhs, f, d, paste(z, collapse = " + "))), df, cluster = G)
  # 剔除控制变量与固定效应后按聚类求得分，得到 KP rk LM 与 Hansen J
  res <- function(v) resid(feols(as.formula(sprintf("%s ~ %s | %s", v, rhs, f)), df))
  Z <- sapply(z, res); D <- res(d); Y <- res(y); g <- df[[cl]]
  score <- function(e) rowsum(Z * e, g)
  q <- function(S) drop(t(colSums(S)) %*% solve(crossprod(S)) %*% colSums(S))
  lm <- q(score(D)); K <- length(z)
  J <- NA
  if (K > 1) {
    b1 <- coef(iv)[[paste0("fit_", d)]]; W <- solve(crossprod(score(Y - b1 * D)))
    zd <- crossprod(Z, D); zy <- crossprod(Z, Y)
    b2 <- drop(solve(t(zd) %*% W %*% zd, t(zd) %*% W %*% zy)); m <- zy - b2 * zd
    J <- drop(t(m) %*% W %*% m)
  }
  kpF  <- fitstat(iv, "ivwald1")[[1]]$stat                     # 单一内生变量时即 Kleibergen-Paap rk Wald F
  effF <- unname(eff_F(data = df, Y = y, D = d, Z = z, controls = ctrl, FE = fe, cl = cl))
  ar   <- AR_test(data = df, Y = y, D = d, Z = z, controls = ctrl, FE = fe, cl = cl, CI = TRUE)
  df$vhat <- resid(s1)                                          # 控制函数法检验内生性，按聚类推断
  endo <- pvalue(feols(as.formula(sprintf("%s ~ %s + vhat + %s | %s", y, d, rhs, f)), df, cluster = G))[["vhat"]]
  p <- function(x) sprintf("%.3f", x); verdict <- function(ok, yes, no) if (ok) yes else no
  tab <- rbind(
    c("第一阶段 F（KP rk Wald F）", sprintf("%.2f", kpF), "经验值 > 10", verdict(kpF > 10, "通过", "弱工具")),
    c("有效 F（Olea-Pflueger）", sprintf("%.2f", effF), if (K > 1) "多个工具变量的临界值以 Stata weakivtest 为准；>= 100 可用常规 t 推断" else "10% 偏误临界值 23.1（5% 水平）；>= 100 可用常规 t 推断",
      verdict(effF >= 100, "强", verdict(effF >= 23.1, "合格，另报 AR 区间", if (K > 1) "查 weakivtest 临界值，另报 AR 区间" else "弱工具，以 AR 区间为准"))),
    c("识别不足（KP rk LM）p 值", p(pchisq(lm, K, lower.tail = FALSE)), "< 0.10 拒绝识别不足", verdict(pchisq(lm, K, lower.tail = FALSE) < .1, "通过", "未通过")),
    c("过度识别（Hansen J）p 值", if (K > 1) p(pchisq(J, K - 1, lower.tail = FALSE)) else "—", if (K > 1) ">= 0.10 不拒绝" else "恰好识别，无法检验",
      if (K > 1) verdict(pchisq(J, K - 1, lower.tail = FALSE) >= .1, "通过", "未通过") else "以排他性论证代替"),
    c("内生性检验 p 值", p(endo), "< 0.10 说明 OLS 有偏、需要 IV", verdict(endo < .1, "需要 IV", "OLS 与 IV 无显著差别")),
    c("AR 检验 p 值", p(ar$Fstat[["p"]]), "弱工具下仍有效", verdict(ar$Fstat[["p"]] < .1, "显著", "不显著")),
    c("AR 95% 置信集", ar$ci.print, "弱工具下仍有效", "—"))
  colnames(tab) <- c("检验", "数值", "标准", "判断")
  if (any(grepl("^(弱工具|未通过)", tab[, "判断"])))
    message("有检验没通过：按 .claude/skills/causal-inference-audit/references/iv-remedies.md 逐项解决，不停在这里。")
  list(models = list(OLS = ols, 简化式 = rf, 第一阶段 = s1, IV = iv), tests = as.data.frame(tab), raw = c(kpF = kpF, effF = effF, lm = lm, J = J))
}

one <- iv_tests(df, "y", "d", "z1", "x1", c("id", "year"), "id")           # 恰好识别
two <- iv_tests(df, "y", "d", c("z1", "z2"), "x1", c("id", "year"), "id")  # 过度识别
print(etable(one$models)); print(one$tests, right = FALSE); print(two$tests, right = FALSE)
# 导出：write.csv(cbind(row_id = paste0("t", seq_len(nrow(one$tests))), one$tests), "output/tables/iv_tests.csv", row.names = FALSE)
if (nzchar(Sys.getenv("IV_OUT"))) {write.csv(df, Sys.getenv("IV_OUT"), row.names = FALSE); print(one$raw); print(two$raw)}

stopifnot(abs(coef(two$models$IV)[["fit_d"]] - 1) < 0.15, two$raw[["effF"]] > 23.1)
cat("OK iv\n")
