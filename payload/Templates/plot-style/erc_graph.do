* ERC academic figure settings for Stata: do "Templates/plot-style/erc_graph.do"
* User scheme "st" (color, series also differ by pattern and marker), Times New Roman for Latin text, no in-figure
* title (the caption lives in the paper; do not use title()), axis titles with units, CIs via rcap/rarea.
cap set scheme st,perm //更改默认绘图主题 ipa stc
graph set window fontface "Times New Roman"
graph set window fontfacesans "SimSun"
graph set ps fontface "Times New Roman"
graph set eps fontface "Times New Roman"

* Publication visual-hierarchy presets (aligned with erc.mplstyle & erc_theme.R / K-Dense guidelines):
*   data line medthick (~1.4 pt) > CI/ref thin (~0.7 pt); marker medsmall (~4.5 pt)
*   4 solid geometric shapes + 2 hollow shapes (colorblind & B&W safe): O S T D Oh Sh
global erc_colors     `""31 78 121" "200 69 45" "42 157 143" "230 159 0" "106 76 147" "107 107 107""'
global erc_shapes     "O S T D Oh Sh"
global erc_lpatterns  "solid dash dash_dot shortdash longdash solid"
global erc_msize      "msize(medsmall)"
global erc_lwidth     "lwidth(medthick)"
global erc_ci_lwidth  "lwidth(thin)"
global erc_ref_opts   "lpattern(dash) lwidth(thin) lcolor(gs8)"

* erc_export name : writes name.pdf (vector) and name.png (1800 px wide = 6 in at 300 dpi)
capture program drop erc_export
program define erc_export
    version 16
    args base
    graph export "`base'.pdf", replace
    graph export "`base'.png", width(1800) replace
end

* erc_combine g1 g2 [, cols(2)] : merges named graphs into one figure with tight margins.
* With a shared legend, keep it in one panel (legend(off) in the others).
capture program drop erc_combine
program define erc_combine
    version 16
    syntax anything(name=graphs) [, cols(integer 2) *]
    graph combine `graphs', cols(`cols') imargin(tiny) graphregion(margin(tiny)) `options'
end
