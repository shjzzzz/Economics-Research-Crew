* 清晰断点 RD（模糊断点在 rdrobust 加 fuzzy(处理变量)）。模拟数据，断点效应 = 1.5。
* 依赖：rdrobust rddensity lpdensity rdlocrand（https://github.com/rdpackages ）
clear all
set more off
set seed 5
set obs 4000
gen x = runiform(-1, 1)
gen z = rnormal()
gen y = 0.8*x + 0.5*x^2 + 1.5*(x >= 0) + rnormal(0, 0.5)

rdrobust y x, c(0) p(1) kernel(triangular) bwselect(mserd) all
assert abs(e(tau_cl) - 1.5) < 0.3
scalar h = e(h_l)
rddensity x, c(0)
rdrobust z x, c(0)
foreach k in 0.5 2 {
    rdrobust y x, c(0) h(`=`k'*h')
}
rdrobust y x if abs(x) > 0.02, c(0)
rdrobust y x if x < 0, c(-0.5)
rdrandinf y x, wl(-0.05) wr(0.05) reps(200) seed(5)
display "OK rd"
