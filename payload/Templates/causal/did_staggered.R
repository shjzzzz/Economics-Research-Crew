# 分批实施 + 异质性处理效应。模拟数据：效应随处理时长递增（真实值 1,2,3,...）。
# first_treat = 0 表示从未处理。
suppressMessages({library(fixest); library(did); library(didimputation); library(did2s)
                  library(bacondecomp)
                  library(polars); library(DIDmultiplegtDYN)})   # 本机版本须先载入 polars
set.seed(4)
g_i <- sample(c(0, 2014, 2016, 2018), 300, TRUE)
df <- expand.grid(id = 1:300, year = 2010:2020)
df$first_treat <- g_i[df$id]
df$d <- as.integer(df$first_treat > 0 & df$year >= df$first_treat)
df$rel <- ifelse(df$first_treat > 0, df$year - df$first_treat, -1000)
df$y <- rnorm(300)[df$id] + 0.2 * (df$year - 2010) + df$d * (df$rel + 1) + rnorm(nrow(df))

# 1. 诊断：TWFE 的 Goodman-Bacon 分解（“已处理组当对照”的权重有多大）
bd <- bacon(y ~ d, data = df, id_var = "id", time_var = "year")
print(aggregate(weight ~ type, bd, sum))
# 2. Callaway & Sant'Anna
cs <- att_gt(yname = "y", tname = "year", idname = "id", gname = "first_treat", data = df,
             control_group = "notyettreated", est_method = "dr")
cs_dyn <- aggte(cs, type = "dynamic"); cs_all <- aggte(cs, type = "simple")
summary(cs_dyn); summary(cs_all)
# 3. Sun & Abraham（对照组为从未处理）
sa <- feols(y ~ sunab(first_treat, year) | id + year, df, cluster = ~id)
print(summary(sa, agg = "att"))
# 4. 插补法（Borusyak, Jaravel & Spiess）与两阶段法（Gardner）
bjs <- did_imputation(data = df, yname = "y", gname = "first_treat", tname = "year", idname = "id")
g2s <- did2s(df, yname = "y", first_stage = ~ 0 | id + year, second_stage = ~ i(d, ref = 0),
             treatment = "d", cluster_var = "id", verbose = FALSE)
print(bjs); print(etable(g2s))
# 5. de Chaisemartin & D'Haultfoeuille（处理可进可出、非二元时用）
dcdh <- did_multiplegt_dyn(df, outcome = "y", group = "id", time = "year", treatment = "d",
                           effects = 3, placebo = 2, cluster = "id", graph_off = TRUE)
print(dcdh)

# 6. 扩展 TWFE（Wooldridge；etwfe）与局部投影 DID（Dube 等；lpdid）
et <- etwfe::etwfe(y ~ 1, tvar = year, gvar = first_treat, data = df, vcov = ~id)
et_all <- etwfe::emfx(et, type = "simple"); print(et_all)
lp <- lpdid::lpdid(df, window = c(-3, 3), y = "y", unit_index = "id", time_index = "year", treat_status = "d")
print(summary(lp))

truth <- mean(df$rel[df$d == 1] + 1)
cat("truth ATT:", truth, " CS:", cs_all$overall.att, " BJS:", bjs$estimate, "\n")
stopifnot(abs(cs_all$overall.att - truth) < 0.5, abs(bjs$estimate - truth) < 0.5)
cat("OK did_staggered\n")
