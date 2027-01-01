#!/usr/bin/env Rscript

input_path <- "backend/tests/golden/multiple_linear_regression_refit/input.csv"
out_path <- "backend/tests/golden/multiple_linear_regression_refit/expected.json"

rows <- read.csv(input_path)
x1 <- as.numeric(rows[[1]])
x2 <- as.numeric(rows[[2]])
y <- as.numeric(rows[[3]])
ok <- is.finite(x1) & is.finite(x2) & is.finite(y)
x1 <- x1[ok]; x2 <- x2[ok]; y <- y[ok]
n <- length(y)

fit <- lm(y ~ x1 + x2)
std <- rstandard(fit)
cook <- cooks.distance(fit)
hat <- hatvalues(fit)
p <- 3
thr_cook <- qf(0.5, p, n - p)
thr_lev <- 3 * p / n
flagged <- which(abs(std) > 2 | cook > thr_cook | hat > thr_lev)

omitted <- sort(flagged)
keep <- setdiff(seq_len(n), omitted)
refit_fit <- lm(y[keep] ~ x1[keep] + x2[keep])
rs <- summary(refit_fit)
refit_r2 <- unname(rs$r.squared)
refit_adj <- unname(rs$adj.r.squared)
refit_rse <- unname(rs$sigma)
refit_n <- length(keep)

refit_p <- 3
refit_cook_thr <- qf(0.5, refit_p, refit_n - refit_p)
refit_lev_thr <- 3 * refit_p / refit_n

json_num <- function(v) sprintf("%.17g", v)
body <- paste0(
  '{\n',
  '  "refit_omitted_indices": [', paste(omitted, collapse = ","), '],\n',
  '  "refit_regression": {\n',
  '    "r_squared": ', json_num(refit_r2), ',\n',
  '    "adjusted_r_squared": ', json_num(refit_adj), ',\n',
  '    "residual_standard_error": ', json_num(refit_rse), ',\n',
  '    "n": ', refit_n, '\n',
  '  },\n',
  '  "refit_influence": {\n',
  '    "cooks_distance_threshold": ', json_num(refit_cook_thr), ',\n',
  '    "leverage_threshold": ', json_num(refit_lev_thr), '\n',
  '  }\n',
  '}\n'
)
writeLines(body, out_path)
cat("wrote", out_path, "\n")
