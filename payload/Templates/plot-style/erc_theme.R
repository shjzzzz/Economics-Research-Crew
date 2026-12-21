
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
ERC_LINETYPES <- c(
  "solid",
  "dashed",
  "dotdash",
  "dotted",
  "longdash",
  "twodash"
)

# Point markers: 4 solid high-contrast geometric shapes + 2 hollow shapes (colorblind & B&W safe)
ERC_SHAPES <- c(16, 15, 17, 18, 1, 0)

# Visual hierarchy matching erc.mplstyle (ggplot2 linewidth is in mm; 1 mm = 2.835 pt):
#   data line 0.50 mm (~1.4 pt) > frame/ticks 0.28 mm (~0.8 pt) & CI/ref 0.35 mm (~1.0 pt)
#   point size 2.0 (~4.5 pt marker), stroke 0.5
update_geom_defaults("line", list(linewidth = 0.50))
update_geom_defaults("point", list(size = 2.0, stroke = 0.5))
update_geom_defaults("errorbar", list(linewidth = 0.35))
update_geom_defaults("hline", list(linewidth = 0.35, linetype = "dashed"))
update_geom_defaults("vline", list(linewidth = 0.35, linetype = "dashed"))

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
        linewidth = 0.28
      ),

      # Axis with inward ticks (MATLAB / Chinese economics journal box style)
      axis.line = element_blank(),
      axis.ticks = element_line(
        colour = "black",
        linewidth = 0.26
      ),
      axis.ticks.length = grid::unit(-3.2, "pt"),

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

      # Legend (frameless; place inside plot via theme(legend.position = c(0.75, 0.85)) when whitespace allows)
      legend.position = "top",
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
save_erc <- function(plot, name, width = 6.4, height = 4) {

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
  patchwork::wrap_plots(..., ncol = ncol) +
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
