#!/usr/bin/env Rscript

# Golden reference for unweighted Deming regression with jackknife intervals.
# Requires the mcr package (https://cran.r-project.org/package=mcr).
# mcr::mcreg error.ratio is X error variance divided by Y error variance, so
# it is the inverse of the app's error_variance_ratio (Y variance / X variance).

input_path <- "backend/tests/golden/deming_regression/input.csv"
out_path <- "backend/tests/golden/deming_regression/expected.json"

rows <- read.csv(input_path)
x <- as.numeric(rows[[1]])
y <- as.numeric(rows[[2]])
ok <- is.finite(x) & is.finite(y)
x <- x[ok]
y <- y[ok]

cases <- list(
  list(confidence_level = 0.95, alpha = 0.05, error_variance_ratio = 1.0),
  list(confidence_level = 0.95, alpha = 0.05, error_variance_ratio = 4.0),
  list(confidence_level = 0.95, alpha = 0.05, error_variance_ratio = 0.25),
  list(confidence_level = 0.9, alpha = 0.1, error_variance_ratio = 1.5)
)

num <- function(value) sprintf("%.17g", value)
cases_json <- vapply(
  cases,
  function(case) {
    lambda <- case$error_variance_ratio
    alpha_ci <- 1 - case$confidence_level
    fit <- mcr::mcreg(
      x, y,
      error.ratio = 1 / lambda,
      alpha = alpha_ci,
      method.reg = "Deming",
      method.ci = "jackknife"
    )
    para <- fit@para
    sprintf(
      paste0(
        '{\n',
        '  "params": {"confidence_level": %s, "alpha": %s, "error_variance_ratio": %s},\n',
        '  "n_pairs": %d,\n',
        '  "available": true,\n',
        '  "slope": %s,\n',
        '  "intercept": %s,\n',
        '  "slope_standard_error": %s,\n',
        '  "intercept_standard_error": %s,\n',
        '  "slope_ci_lower": %s,\n',
        '  "slope_ci_upper": %s,\n',
        '  "intercept_ci_lower": %s,\n',
        '  "intercept_ci_upper": %s,\n',
        '  "residual_degrees_of_freedom": %d\n',
        '}'
      ),
      num(case$confidence_level), num(case$alpha), num(lambda),
      length(x),
      num(para["Slope", "EST"]),
      num(para["Intercept", "EST"]),
      num(para["Slope", "SE"]),
      num(para["Intercept", "SE"]),
      num(para["Slope", "LCI"]),
      num(para["Slope", "UCI"]),
      num(para["Intercept", "LCI"]),
      num(para["Intercept", "UCI"]),
      length(x) - 2
    )
  },
  character(1)
)

output <- sprintf('{\n  "cases": [\n%s\n  ]\n}\n', paste(cases_json, collapse = ",\n"))
writeLines(output, out_path)
