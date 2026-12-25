* 标准 DID + 事件研究 + HonestDiD。依赖：reghdfe ftools coefplot honestdid boottest（均可从 SSC 安装）。
* 模拟数据，真实 ATT = 2。换真实数据时改变量名并删掉末尾 assert。
clear all
set more off
set seed 1
set obs 200
gen id = _n
gen a = rnormal()
expand 10
bysort id: gen year = 2009 + _n
gen treat = id <= 100
gen post  = year >= 2015
gen y = a + 0.3*(year-2010) + 2*treat*post + rnormal()

reghdfe y c.treat#c.post, absorb(id year) cluster(id)
assert abs(_b[c.treat#c.post] - 2) < 0.4
* 事件研究：以 2014 为基期
forvalues t = 2010/2019 {
    gen D`t' = treat * (year == `t')
}
replace D2014 = 0
reghdfe y D2010-D2019, absorb(id year) cluster(id)
test D2010 D2011 D2012 D2013
honestdid, pre(1/5) post(6/10) mvec(0.5 1)
display "OK did_standard"
