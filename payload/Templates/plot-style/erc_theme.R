# ERC academic figure theme for ggplot2: source("Templates/plot-style/erc_theme.R")
# No in-figure title (caption lives in the paper), axis labels with units, grayscale-safe series
# (map groups to linetype/shape, use scale_colour_grey()), confidence intervals as geom_ribbon/geom_errorbar.
library(ggplot2)

erc_theme <- function(base_size = 10, base_family = "serif") {
  theme_classic(base_size = base_size, base_family = base_family) +
    theme(
      plot.title = element_blank(),
      plot.subtitle = element_blank(),
      legend.position = "bottom",
      legend.title = element_blank(),
      axis.line = element_line(linewidth = 0.4),
      axis.ticks = element_line(linewidth = 0.4)
    )
}

# Same base name twice: vector PDF (cairo, embeds Chinese glyphs) and 300-dpi PNG.
# On Windows, Chinese labels need a CJK font, e.g. erc_theme(base_family = "SimSun") or the showtext package.
erc_save <- function(plot, base, width = 6, height = 4) {
  ggsave(paste0(base, ".pdf"), plot, width = width, height = height, units = "in", device = cairo_pdf)
  ggsave(paste0(base, ".png"), plot, width = width, height = height, units = "in", dpi = 300)
}
