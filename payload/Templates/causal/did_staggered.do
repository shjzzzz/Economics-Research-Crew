* 分批实施 + 异质性处理效应。first_treat = 0 表示从未处理；真实效应随时长递增 1,2,3,...
* 依赖（SSC）：bacondecomp csdid drdid eventstudyinteract avar did_imputation did2s did_multiplegt_dyn reghdfe
clear all
set more off
set seed 4
set obs 300
gen id = _n
gen a = rnormal()
gen u = runiform()
gen first_treat = cond(u < .25, 0, cond(u < .5, 2014, cond(u < .75, 2016, 2018)))
expand 11
bysort id: gen year = 2009 + _n
gen d = first_treat > 0 & year >= first_treat
gen rel = year - first_treat if first_treat > 0
gen y = a + 0.2*(year-2010) + cond(d, rel+1, 0) + rnormal()
summarize rel if d
scalar truth = r(mean) + 1
xtset id year

* 1. TWFE 分解
bacondecomp y d, ddetail nograph
* 2. Callaway & Sant'Anna
csdid y, ivar(id) time(year) gvar(first_treat) method(dripw) notyet rseed(4)
estat simple
matrix b = r(table)
display "CS " b[1,1] "  truth " truth
assert abs(b[1,1] - truth) < 0.5
estat event
* 3. 插补法
gen gvar_miss = first_treat if first_treat > 0
did_imputation y id year gvar_miss, autosample
assert abs(_b[tau] - truth) < 0.5
* 4. Sun & Abraham（对照组为从未处理）
gen never = first_treat == 0
forvalues k = 2/6 {
    gen pre`k' = rel == -`k'
}
forvalues k = 0/4 {
    gen post`k' = rel == `k'
}
eventstudyinteract y pre2-pre4 post0-post4, cohort(gvar_miss) control_cohort(never) absorb(id year) vce(cluster id)
* 5. Gardner 两阶段
did2s y, first_stage(i.id i.year) second_stage(i.d) treatment(d) cluster(id)
* 6. de Chaisemartin & D'Haultfoeuille（处理可进可出、非二元时用）
did_multiplegt_dyn y id year d, effects(3) placebo(2) cluster(id) graph_off
* 7. 扩展 TWFE（jwdid）与局部投影 DID（lpdid）
jwdid y, ivar(id) tvar(year) gvar(first_treat)
estat simple
lpdid y, unit(id) time(year) treat(d) pre_window(3) post_window(3) nograph
display "OK did_staggered"
