* 工具变量（2SLS）：第一阶段 F 与合格检验一次出齐。模拟数据，真实效应 = 1，OLS 偏大。
* 依赖：ivreghdfe ivreg2 ranktest reghdfe ftools weakivtest avar（均可从 SSC 安装）。换数据时改变量名并删掉末尾 assert。
clear all
set more off
set seed 3
set obs 400
gen id = _n
gen a = rnormal()
gen b = rnormal()
expand 6
bysort id: gen year = 2010 + _n
gen u = rnormal()
foreach v in z1 z2 x1 {
    gen `v' = rnormal()
}
gen d = 0.5*z1 + 0.3*z2 + 0.2*x1 + 0.8*u + a + rnormal()
gen y = d + 0.5*x1 + u + b + rnormal()

* 1. OLS、简化式
reghdfe y d x1, absorb(id year) cluster(id)
reghdfe y z1 z2 x1, absorb(id year) cluster(id)
* 2. 2SLS：first 给出第一阶段与 AR 检验，endog() 给出内生性检验
ivreghdfe y x1 (d = z1 z2), absorb(id year) cluster(id) first endog(d)
* 3. 读出检验值：KP rk Wald F、KP rk LM（识别不足）、Hansen J（过度识别）、内生性
scalar kpF  = e(widstat)
scalar lm   = e(idstat)
scalar lm_p = e(idp)
scalar J    = e(j)
scalar J_p  = e(jp)
scalar en_p = e(estatp)
* 4. Olea-Pflueger 有效 F：先剔除控制变量与固定效应，再用 ivreg2
foreach v in y d z1 z2 {
    qui reghdfe `v' x1, absorb(id year) resid
    predict double r_`v', resid
}
qui ivreg2 r_y (r_d = r_z1 r_z2), cluster(id) nocons
weakivtest
scalar effF = r(F_eff)
scalar cv10 = r(c_TSLS_10)
display "第一阶段 F（KP rk Wald F） = " %9.2f kpF  "   经验值 > 10"
display "有效 F（Olea-Pflueger）   = " %9.2f effF "   10% 偏误临界值 = " %6.2f cv10
display "识别不足 KP rk LM         = " %9.2f lm   "   p = " %5.3f lm_p "（< 0.10 通过）"
display "过度识别 Hansen J         = " %9.3f J    "   p = " %5.3f J_p  "（>= 0.10 通过；恰好识别时无法检验）"
display "内生性检验 p              = " %5.3f en_p "（< 0.10 说明需要 IV）"
* 弱工具（有效 F 低于临界值）时以 AR 置信集为准：weakiv 或 R 的 ivDiag::AR_test
if effF <= cv10 | lm_p >= 0.10 | (J_p < 0.10 & J_p != .) {
    display as error "有检验没通过：按 iv-remedies.md 逐项解决，不停在这里。"
}

assert effF > cv10 & lm_p < 0.10
display "OK iv"
