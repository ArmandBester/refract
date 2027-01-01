#!/usr/bin/env Rscript

input_path <- "backend/tests/golden/simple_linear_regression_refit/input.csv"
out_path <- "backend/tests/golden/simple_linear_regression_refit/expected.json"

rows <- read.csv(input_path)
x <- as.numeric(rows[[1]])
y <- as.numeric(rows[[2]])
ok <- is.finite(x) & is.finite(y)
x <- x[ok]
y <- y[ok]
n <- length(x)

fit <- lm(y ~ x)
s <- summary(fit)
coef <- coef(s)
slope <- unname(coef["x", "Estimate"])
intercept <- unname(coef["(Intercept)", "Estimate"])
r2 <- unname(s$r.squared)

std <- rstandard(fit)
cook <- cooks.distance(fit)
hat <- hatvalues(fit)
thr_cook <- qf(0.5, 2, n - 2)
thr_lev <- 3 * 2 / n
flagged <- which(abs(std) > 2 | cook > thr_cook | hat > thr_lev)

omitted <- sort(flagged)
keep <- setdiff(seq_len(n), omitted)
refit_fit <- lm(y[keep] ~ x[keep])
rs <- summary(refit_fit)
rcoef <- coef(rs)
refit_slope <- unname(rcoef[2, "Estimate"])
refit_intercept <- unname(rcoef[1, "Estimate"])
refit_r2 <- unname(rs$r.squared)
refit_n <- length(keep)

# Refit influence diagnostics on the kept points.
refit_cook_thr <- qf(0.5, 2, refit_n - 2)
refit_lev_thr <- 3 * 2 / refit_n

json_num <- function(v) sprintf("%.17g", v)
body <- paste0(
  '{\n',
  '  "refit_omitted_indices": [', paste(omitted, collapse = ","), '],\n',
  '  "refit_regression": {\n',
  '    "slope": ', json_num(refit_slope), ',\n',
  '    "intercept": ', json_num(refit_intercept), ',\n',
  '    "r_squared": ', json_num(refit_r2), ',\n',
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
