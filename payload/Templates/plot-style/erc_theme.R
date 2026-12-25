
# ============================================================
# ERC Academic Figure Style for R
# Nature-inspired | MATLAB Box Style
# ============================================================

library(ggplot2)

# Chinese top-journal & K-Dense colorblind-safe palette (Blue, Brick Red, Teal, Purple, Amber, Gray)
# Paired 2-panel convention: Panel A (Blue circle / Brick Red square), Panel B (Teal circle / Purple triangle)
ERC_COLORS <- c(
  "#1F4E79",  # Deep blue
  "#C8452D",  # Brick red
  "#2A9D8F",  # Teal
  "#6A4C93",  # Purple
  "#E69F00",  # Amber
  "#6B6B6B"   # Gray
)

# Line styles
ERC_LINETYPES <- c("solid", "solid", "dashed", "dotdash", "dotted", "dashed")  # same order as erc.mplstyle

# Point markers: o s ^ D v p of erc.mplstyle (R has no pentagon; an open circle stands in)
ERC_SHAPES <- c(16, 15, 17, 18, 6, 1)

# erc.mplstyle is the reference. One ggplot2 linewidth unit prints as about 2.13 pt:
#   data line 0.66 (1.4 pt) > frame/ticks 0.35 (0.75 pt) > reference lines 0.33 (0.7 pt); error bars match data lines,
#   as matplotlib errorbar() draws them; point size 1.8 (~4.5 pt)
update_geom_defaults("line", list(linewidth = 0.66))
update_geom_defaults("point", list(size = 1.8, stroke = 0.5))
update_geom_defaults("errorbar", list(linewidth = 0.66))
update_geom_defaults("hline", list(linewidth = 0.33, linetype = "dashed"))
update_geom_defaults("vline", list(linewidth = 0.33, linetype = "dashed"))

# Global theme (4-sided black box, inward ticks, no grid, 10.5pt 五号-aligned typography)
theme_erc <- function(base_size = 10.5,
                      base_family = "Times New Roman") {

  theme_classic(
    base_size = base_size,
    base_family = base_family
  ) +

    theme(
      # Four-sided border (0.28 mm ~= 0.8 pt, lighter than data lines)
      panel.border = element_rect(
        colour = "black",
        fill = NA,
        linewidth = 0.55   # half of the border is clipped, leaving the 0.75 pt frame
      ),

      # Axis with inward ticks (MATLAB / Chinese economics journal box style)
      axis.line = element_blank(),
      axis.ticks = element_line(
        colour = "black",
        linewidth = 0.35
      ),
      axis.ticks.length = grid::unit(-3.5, "pt"),

      # Labels (extra margin compensates for inward ticks)
      axis.title = element_text(
        size = 10.5,
        colour = "black"
      ),
      axis.text = element_text(
        size = 9.5,
        colour = "black"
      ),
      axis.text.x = element_text(margin = margin(t = 5)),
      axis.text.y = element_text(margin = margin(r = 5)),

      # No grid, no in-figure title
      panel.grid = element_blank(),
      plot.title = element_blank(),

      # Legend: frameless, inside the panel; save_erc() picks the emptiest corner (mplstyle legend.loc: best)
      legend.position = "inside",
      legend.title = element_blank(),
      legend.text = element_text(size = 9.5),
      legend.background = element_blank(),
      legend.key = element_blank(),

      # Figure background
      plot.background = element_rect(
        fill = "white",
        colour = NA
      ),

      panel.background = element_rect(
        fill = "white",
        colour = NA
      ),

      # Margins
      plot.margin = margin(2, 4, 2, 2),

      # Compact legend and facets
      legend.margin = margin(0, 0, 0, 0),
      legend.box.spacing = grid::unit(2, "pt"),
      legend.key.height = grid::unit(10, "pt"),
      panel.spacing = grid::unit(4, "pt"),
      strip.background = element_blank()
    )
}

# Like plt.style.use(): sourcing this file makes the theme and palette the default
theme_set(theme_erc())
options(ggplot2.discrete.colour = ERC_COLORS, ggplot2.discrete.fill = ERC_COLORS,
        ggplot2.continuous.colour = "viridis", ggplot2.continuous.fill = "viridis")

# Corner of the panel with the fewest data points, for a legend that is still "inside" by default
legend_best_erc <- function(plot) {
  th <- theme_get() + plot$theme
  if (!identical(th$legend.position, "inside") || !is.null(th$legend.position.inside)) return(plot)
  xy <- do.call(rbind, lapply(ggplot_build(plot)$data, function(d)
    if (all(c("x", "y") %in% names(d))) data.frame(x = as.numeric(d$x), y = as.numeric(d$y))))
  if (is.null(xy)) return(plot)
  xy <- xy[is.finite(xy$x) & is.finite(xy$y), ]
  unit01 <- function(v) (v - min(v)) / max(diff(range(v)), 1e-9)
  x <- unit01(xy$x); y <- unit01(xy$y)
  corners <- list(c(1, 1), c(0, 1), c(0, 0), c(1, 0))
  n <- sapply(corners, function(k) sum(abs(x - k[1]) < 0.4 & abs(y - k[2]) < 0.3))
  k <- corners[[which.min(n)]]
  plot + theme(legend.position.inside = 0.02 + 0.96 * k, legend.justification.inside = k)
}

# Inward ticks on all four sides, like xtick.top / ytick.right in erc.mplstyle
box_erc <- function(plot) {
  plot + guides(x.sec = guide_axis(), y.sec = guide_axis()) +
    theme(axis.text.x.top = element_blank(), axis.text.y.right = element_blank())
}

# cairo_pdf has no font fallback: Chinese set in Times New Roman comes out blank in the PDF, so switch it to SimSun
cjk_erc <- function(plot) {
  has <- function(v) any(grepl("\\p{Han}", enc2utf8(as.character(unlist(v))), perl = TRUE))
  b <- ggplot_build(plot)
  in_data <- has(lapply(c(list(plot$data), lapply(plot$layers, function(l) l$data)), function(d)
    if (is.data.frame(d)) lapply(d, function(col) if (is.factor(col) || is.character(col)) unique(as.character(col))))) ||
    has(lapply(b$data, function(d) d$label))
  if (!in_data && !has(b$plot$labels) && !has(plot$labels)) return(plot)
  plot <- plot + theme(text = element_text(family = "SimSun"))
  if (!in_data) plot <- plot + theme(axis.text = element_text(family = "Times New Roman"))
  plot
}

# Unified scales
scale_color_erc <- function(...) {
  scale_color_manual(
    values = ERC_COLORS,
    ...
  )
}

scale_fill_erc <- function(...) {
  scale_fill_manual(
    values = ERC_COLORS,
    ...
  )
}

scale_linetype_erc <- function(...) {
  scale_linetype_manual(
    values = ERC_LINETYPES,
    ...
  )
}

scale_shape_erc <- function(...) {
  scale_shape_manual(
    values = ERC_SHAPES,
    ...
  )
}

# Export PDF + PNG
save_erc <- function(plot, name, width = 6, height = 4) {
  if (!inherits(plot, "patchwork")) plot <- cjk_erc(box_erc(legend_best_erc(plot)))

  ggsave(
    paste0(name, ".pdf"),
    plot = plot,
    width = width,
    height = height,
    device = cairo_pdf
  )

  ggsave(
    paste0(name, ".png"),
    plot = plot,
    width = width,
    height = height,
    dpi = 300,
    bg = "white"
  )
}

# Merge related plots side-by-side (use xlab("Panel A：...") / xlab("Panel B：...") for bottom panel captions)
combine_erc <- function(..., ncol = 2) {
  patchwork::wrap_plots(lapply(list(...), function(p) cjk_erc(box_erc(legend_best_erc(p)))), ncol = ncol) +
    patchwork::plot_layout(guides = "keep") &
    theme(plot.margin = margin(3, 6, 3, 3))
}

# Helper for frameless inside-plot legend (e.g. + legend_inside_erc(0.72, 0.88))
legend_inside_erc <- function(x = 0.72, y = 0.88) {
  theme(
    legend.position = "inside",
    legend.position.inside = c(x, y),
    legend.background = element_rect(fill = "transparent", colour = NA)
  )
}
