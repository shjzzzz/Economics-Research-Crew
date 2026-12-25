# 连续处理 DID（Callaway, Goodman-Bacon & Sant'Anna；R 包 contdid，仍在早期版本）。
# 限制（本机 0.1.3 帮助）：不支持协变量；treatment_type="discrete" 未实现。
# dname：单位的剂量，各期取同一个值；gname：首次处理期，从未处理为 0。
suppressMessages({library(contdid); library(ptetools)})
set.seed(3)
df <- simulate_contdid_data(n = 1000, num_time_periods = 4, num_groups = 4,
                            dose_linear_effect = 0.5, dose_quadratic_effect = 0)
run <- function(target, agg) cont_did(
  yname = "Y", dname = "D", gname = "G", tname = "time_period", idname = "id", data = df,
  target_parameter = target, aggregation = agg, control_group = "notyettreated", biters = 200)

lvl <- run("level", "dose")        # ATT(d)：剂量 d 相对零剂量
slp <- run("slope", "dose")        # ACRT(d)：剂量边际效应，需要强平行趋势
es  <- run("level", "eventstudy")  # 事件研究，看处理前趋势
summary(lvl); summary(slp); summary(es)
stopifnot(!is.null(lvl), !is.null(slp), !is.null(es))
cat("OK did_continuous\n")
