* 强度 DID：单一时点、含零强度组。模拟数据，每单位剂量效应 = 3。
* 若没有零强度组、仅有接近零的单位，看末尾 did_had（de Chaisemartin 等的异质性采纳设计）。
clear all
set more off
set seed 2
set obs 400
gen id = _n
gen a = rnormal()
gen dose = cond(id <= 100, 0, runiform(0.1, 1))
expand 10
bysort id: gen year = 2009 + _n
gen post = year >= 2015
gen y = a + 0.2*(year-2010) + 3*dose*post + rnormal()

reghdfe y c.dose#c.post, absorb(id year) cluster(id)
assert abs(_b[c.dose#c.post] - 3) < 0.4
forvalues t = 2010/2019 {
    gen D`t' = dose * (year == `t')
}
replace D2014 = 0
reghdfe y D2010-D2019, absorb(id year) cluster(id)
test D2010 D2011 D2012 D2013
* did_had 要求处理前剂量全为 0
gen d_t = dose * post
did_had y id year d_t, effects(1) placebo(1) graph_off
display "OK did_intensity"
