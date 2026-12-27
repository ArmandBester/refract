# Generate golden expected values for the Bland-Altman analysis (Phase 4 slice).
#
# Run from the repository root:
#   Rscript backend/tests/golden/bland_altman/generate.R
#
# Uses base R 4.6.2. The bias, standard error, confidence interval, t statistic,
# and p-value come from t.test(d, conf.level = confidence_level) on the paired
# differences d = Y - X. Limits of agreement are bias +/- z * sd, where z is
# the normal quantile qnorm(1 - (1 - confidence_level) / 2). Their confidence
# intervals follow Bland & Altman (1999): SE(limit) = sqrt(sd^2 / n +
# z^2 * sd^2 / (2 * (n - 1))) and limit +/- t(1 - (1 - confidence_level) / 2,
# n - 1) * SE(limit).

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

num <- function(value) {
  if (length(value) == 0 || is.na(value) || !is.finite(value)) return("null")
  sprintf("%.17g", value)
}

parse_cell <- function(text) {
  trimmed <- trimws(text)
  if (identical(trimmed, "")) return(list(kind = "missing", value = NA_real_))
  value <- suppressWarnings(as.numeric(trimmed))
  if (is.na(value) || !is.finite(value)) return(list(kind = "non_numeric", value = NA_real_))
  list(kind = "value", value = value)
}

bland_altman_case <- function(file_name, confidence_level, alpha) {
  data <- read.csv(file.path(out_dir, file_name), colClasses = "character",
                   check.names = FALSE, na.strings = character(0))
  x_raw <- data[[1]]
  y_raw <- data[[2]]
  n_rows <- length(x_raw)
  xs <- numeric(0)
  ys <- numeric(0)
  row_indices <- integer(0)
  missing_pairs <- 0L
  non_numeric_pairs <- 0L
  for (index in seq_len(n_rows)) {
    x_cell <- parse_cell(x_raw[index])
    y_cell <- parse_cell(y_raw[index])
    if (x_cell$kind == "value" && y_cell$kind == "value") {
      xs <- c(xs, x_cell$value)
      ys <- c(ys, y_cell$value)
      row_indices <- c(row_indices, index - 1L)
    } else if (x_cell$kind == "non_numeric" || y_cell$kind == "non_numeric") {
      non_numeric_pairs <- non_numeric_pairs + 1L
    } else {
      missing_pairs <- missing_pairs + 1L
    }
  }
  n <- length(xs)
  available <- n >= 2
  bias <- NA_real_
  s <- NA_real_
  se <- NA_real_
  ci_lo <- NA_real_
  ci_hi <- NA_real_
  tstat <- NA_real_
  df <- if (available) n - 1L else NA_integer_
  p_value <- NA_real_
  lower <- NA_real_
  upper <- NA_real_
  lower_ci_lo <- NA_real_
  lower_ci_hi <- NA_real_
  upper_ci_lo <- NA_real_
  upper_ci_hi <- NA_real_
  prop_available <- FALSE
  prop_slope <- NA_real_
  prop_intercept <- NA_real_
  prop_se <- NA_real_
  prop_ci_lo <- NA_real_
  prop_ci_hi <- NA_real_
  prop_t <- NA_real_
  prop_df <- NA_integer_
  prop_p <- NA_real_
  means <- numeric(0)
  differences <- numeric(0)
  if (available) {
    d <- ys - xs
    means <- (xs + ys) / 2
    differences <- d
    bias <- mean(d)
    s <- sd(d)
    if (s > 0) {
      test <- t.test(d, conf.level = confidence_level)
      se <- unname(test$stderr)
      ci_lo <- test$conf.int[1]
      ci_hi <- test$conf.int[2]
      tstat <- unname(test$statistic)
      p_value <- test$p.value
    } else {
      se <- 0
      ci_lo <- bias
      ci_hi <- bias
    }
    z <- qnorm(1 - (1 - confidence_level) / 2)
    tcrit <- qt(1 - (1 - confidence_level) / 2, df)
    lower <- bias - z * s
    upper <- bias + z * s
    se_limit <- sqrt(s^2 / n + z^2 * s^2 / (2 * (n - 1)))
    lower_ci_lo <- lower - tcrit * se_limit
    lower_ci_hi <- lower + tcrit * se_limit
    upper_ci_lo <- upper - tcrit * se_limit
    upper_ci_hi <- upper + tcrit * se_limit
    if (n >= 3 && var(means) > 0) {
      fit <- lm(differences ~ means)
      co <- summary(fit)$coefficients
      ci <- confint(fit, "means", level = confidence_level)
      prop_slope <- unname(co["means", "Estimate"])
      prop_intercept <- unname(co["(Intercept)", "Estimate"])
      prop_ci_lo <- ci[1, 1]
      prop_ci_hi <- ci[1, 2]
      prop_df <- n - 2L
      if (all(residuals(fit) == 0)) {
        prop_se <- 0
      } else {
        prop_se <- unname(co["means", "Std. Error"])
        prop_t <- unname(co["means", "t value"])
        prop_p <- unname(co["means", "Pr(>|t|)"])
      }
      prop_available <- TRUE
    }
  }
  point_json <- if (n > 0) {
    paste(
      vapply(
        seq_len(length(means)),
        function(index) sprintf(
          '{"row_index": %d, "mean": %s, "difference": %s}',
          row_indices[index], num(means[index]), num(differences[index])
        ),
        character(1)
      ),
      collapse = ",\n        "
    )
  } else {
    ""
  }
  sprintf(
    paste0(
      '    {\n',
      '      "name": "%s-%s-%s",\n',
      '      "input_file": "%s",\n',
      '      "params": {"confidence_level": %s, "alpha": %s},\n',
      '      "result": {\n',
      '        "available": %s,\n',
      '        "n_pairs": %d,\n',
      '        "missing_pairs": %d,\n',
      '        "non_numeric_pairs": %d,\n',
      '        "bias": %s,\n',
      '        "sd_differences": %s,\n',
      '        "bias_standard_error": %s,\n',
      '        "bias_ci_lower": %s,\n',
      '        "bias_ci_upper": %s,\n',
      '        "bias_t": %s,\n',
      '        "bias_df": %s,\n',
      '        "bias_p_value": %s,\n',
      '        "lower_loa": %s,\n',
      '        "upper_loa": %s,\n',
      '        "lower_loa_ci_lower": %s,\n',
      '        "lower_loa_ci_upper": %s,\n',
      '        "upper_loa_ci_lower": %s,\n',
      '        "upper_loa_ci_upper": %s,\n',
      '        "proportional_available": %s,\n',
      '        "proportional_slope": %s,\n',
      '        "proportional_intercept": %s,\n',
      '        "proportional_slope_standard_error": %s,\n',
      '        "proportional_slope_ci_lower": %s,\n',
      '        "proportional_slope_ci_upper": %s,\n',
      '        "proportional_t": %s,\n',
      '        "proportional_df": %s,\n',
      '        "proportional_p_value": %s,\n',
      '        "points": [\n        %s\n        ]\n',
      '      }\n',
      '    }'
    ),
    sub("\\.csv$", "", file_name), confidence_level, alpha,
    file_name,
    num(confidence_level), num(alpha),
    tolower(as.character(available)),
    n, missing_pairs, non_numeric_pairs,
    num(bias), num(s), num(se), num(ci_lo), num(ci_hi), num(tstat),
    if (is.na(df)) "null" else sprintf("%d", df),
    num(p_value), num(lower), num(upper),
    num(lower_ci_lo), num(lower_ci_hi), num(upper_ci_lo), num(upper_ci_hi),
    tolower(as.character(prop_available)),
    num(prop_slope), num(prop_intercept), num(prop_se),
    num(prop_ci_lo), num(prop_ci_hi), num(prop_t),
    if (is.na(prop_df)) "null" else sprintf("%d", prop_df),
    num(prop_p),
    point_json
  )
}

cases <- list(
  list(file = "basic.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "basic.csv", confidence_level = 0.9, alpha = 0.01),
  list(file = "small.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "two_pairs.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "zero_sd.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "missing_cells.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "one_pair.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "empty.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "negative_bias.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "proportional_bias.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "equal_means.csv", confidence_level = 0.95, alpha = 0.05),
  list(file = "three_pairs.csv", confidence_level = 0.95, alpha = 0.05)
)

case_json <- vapply(
  cases,
  function(case) bland_altman_case(case$file, case$confidence_level, case$alpha),
  character(1)
)
output <- sprintf('{\n  "cases": [\n%s\n  ]\n}\n', paste(case_json, collapse = ",\n"))
out_path <- file.path(out_dir, "expected.json")
writeLines(output, out_path)
cat("wrote", out_path, "\n")
