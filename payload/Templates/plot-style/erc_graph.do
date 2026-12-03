* ERC academic figure settings for Stata: do "Templates/plot-style/erc_graph.do"
* Monochrome scheme (series differ by pattern and marker), Times New Roman for Latin text, no in-figure
* title (the caption lives in the paper; do not use title()), axis titles with units, CIs via rcap/rarea.
set scheme s1mono
graph set window fontface "Times New Roman"
graph set window fontfacesans "SimSun"
graph set ps fontface "Times New Roman"
graph set eps fontface "Times New Roman"

* erc_export name : writes name.pdf (vector) and name.png (1800 px wide = 6 in at 300 dpi)
capture program drop erc_export
program define erc_export
    version 16
    args base
    graph export "`base'.pdf", replace
    graph export "`base'.png", width(1800) replace
end
