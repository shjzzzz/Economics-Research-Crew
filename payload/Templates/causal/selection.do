* 样本自选择与内生分组：Heckman 选择模型、处理效应模型、内生转换模型。模拟数据，已知真值，末尾断言核对。
* 依赖：heckman、etregress 为官方命令；movestay 从 SSC 或 Stata Journal 安装。换数据时改变量名，删掉模拟段与 assert。
* z 是只影响选择、不直接影响结果的变量（排除变量）；没有它，识别只靠正态分布假设。
clear all
set more off
set seed 7
set obs 8000
gen x = rnormal()
gen z = rnormal()
gen u = rnormal()
gen e1 = 0.6*u + 0.8*rnormal()
gen e0 = -0.3*u + 0.9*rnormal()

* ---- A. 结果只对一部分样本可见（如只有就业者有工资）：Heckman，真实系数 1 ----
gen s = 0.3 + 0.5*x + 0.8*z + u > 0
gen w = 1 + x + e1 if s
reg w x, vce(robust)
heckman w x, select(s = x z) vce(robust)
scalar b_heck = _b[w:x]
scalar p_rho = e(p_c)
display "选择偏差检验（rho = 0）p = " %6.4f p_rho "  < 0.10 说明存在自选择"
heckman w x, select(s = x z) twostep mills(imr)
reg w x imr
estat vif
test imr

* ---- B. 二元处理内生，结果对所有人可见 ----
gen d = 0.2 + 0.5*x + 0.8*z + u > 0
gen y1 = 2 + 0.8*x + e1
gen y0 = 1 + 0.5*x + e0
gen y = cond(d, y1, y0)
gen te = y1 - y0
* B1. 处理效应模型：两组系数相同，只差一个常数
etregress y x, treat(d = x z) vce(robust)
* B2. 内生转换模型：两组方程各自估计，得到 ATT 与 ATU
movestay y x, select(d = x z)
display "两方程独立性检验 p = " %6.4f e(p_c)
predict double p1, psel
predict double xb0, xb0
predict double xb1, xb1
scalar c1 = tanh(_b[/r1])*exp(_b[/lns1])
scalar c0 = tanh(_b[/r0])*exp(_b[/lns0])
gen double lam = cond(d, normalden(invnormal(p1))/p1, -normalden(invnormal(p1))/(1 - p1))
gen double eff = xb1 - xb0 + (c1 - c0)*lam
qui sum eff if d
scalar ATT = r(mean)
qui sum eff if !d
scalar ATU = r(mean)
qui sum te if d
scalar T1 = r(mean)
qui sum te if !d
scalar T0 = r(mean)
display "ATT = " %6.3f ATT "（真值 " %6.3f T1 "）  ATU = " %6.3f ATU "（真值 " %6.3f T0 "）"
* ATT、ATU 的标准误：把 B2 整段写成 program，用 bootstrap（按聚类层级重抽样）得到
* C. 不用排除变量再估一遍：结论差别大，说明结果靠分布假设撑着
movestay y x, select(d = x)

assert abs(b_heck - 1) < 0.1 & p_rho < 0.10
assert abs(ATT - T1) < 0.2 & abs(ATU - T0) < 0.2
display "OK selection"
