* 合成 DID / 合成控制 / DID 三者并列（SSC: sdid）。单一处理单位用 placebo 推断。真实效应 = 4。
clear all
set more off
set seed 6
set obs 30
gen t = _n
gen f = sum(rnormal(0.3, 0.5))
tempfile F
save `F'
clear
set obs 30
gen id = _n
gen lam = cond(id == 1, 0.8, runiform(0.2, 1.4))
cross using `F'
gen d = id == 1 & t > 20
gen y = 10 + lam*f + 4*d + rnormal(0, 0.3)

foreach m in sdid sc did {
    sdid y id t d, vce(placebo) reps(100) seed(6) method(`m')
    display "`m' ATT = " e(ATT)
    if "`m'" != "did" assert abs(e(ATT) - 4) < 1
}
display "OK synth"
