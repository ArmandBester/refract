#!/usr/bin/env Rscript
# Generate golden expected values for the contingency table analysis (slice 78).
#
# Run from the repository root:
#   Rscript backend/tests/golden/contingency/generate.R
#
# Base R only (R 4.6.2): chisq.test for Pearson chi-square and Yates-corrected
# chi-square, fisher.test for the two-sided Fisher exact p-value, and qnorm for
# Woolf log confidence intervals for the sample odds ratio and relative risk.
# Fisher's conditional maximum likelihood odds ratio (fisher.test$estimate) is
# not used; effect sizes use the sample values with Woolf log intervals, and
# zero cells make them unavailable.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

jstr <- function(s) {
  s <- gsub("\\\\", "\\\\\\\\", s)
  s <- gsub("\"", "\\\\\"", s)
  paste0("\"", s, "\"")
}

to_json <- function(x) {
  if (is.null(x)) return("null")
  if (is.list(x)) {
    if (!is.null(names(x))) {
      parts <- character(length(x))
      for (i in seq_along(x)) {
        parts[i] <- paste0(jstr(names(x)[i]), ":", to_json(x[[i]]))
      }
      return(paste0("{", paste(parts, collapse = ","), "}"))
    }
    if (length(x) == 0) return("[]")
    parts <- vapply(x, to_json, character(1))
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
  if (length(x) == 0) return("null")
  if (is.character(x)) return(jstr(x))
  if (is.logical(x)) {
    if (is.na(x)) return("null")
    return(if (x) "true" else "false")
  }
  if (is.numeric(x)) {
    if (is.na(x) || !is.finite(x)) return("null")
    return(sprintf("%.17g", x))
  }
  stop("unsupported JSON value")
}

num_or_null <- function(v) {
  if (is.null(v) || length(v) == 0 || is.na(v) || !is.finite(v)) return(NULL)
  as.numeric(v)
}

read_table <- function(file_name) {
  data <- read.csv(file.path(out_dir, file_name), colClasses = "character",
                   check.names = FALSE, na.strings = character(0))
  row_labels <- trimws(data[[1]])
  column_labels <- names(data)[-1]
  counts <- apply(data[, -1, drop = FALSE], 2, function(column) {
    as.numeric(trimws(column))
  })
  counts <- matrix(counts, nrow = nrow(data), ncol = length(column_labels))
  list(row_labels = row_labels, column_labels = column_labels, counts = counts)
}

has_empty_total <- function(counts) {
  any(rowSums(counts) == 0) || any(colSums(counts) == 0)
}

chi_square_result <- function(counts, yates) {
  if (has_empty_total(counts)) {
    return(list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
                note = "Every row and column needs a positive total."))
  }
  result <- suppressWarnings(chisq.test(counts, correct = yates))
  list(
    available = TRUE,
    statistic = num_or_null(unname(result$statistic)),
    df = as.integer(result$parameter),
    p_value = num_or_null(result$p.value),
    note = NULL
  )
}

fisher_result <- function(counts) {
  if (nrow(counts) != 2 || ncol(counts) != 2) {
    return(list(available = FALSE, p_value = NULL,
                note = "Fisher exact test requires a 2 by 2 table."))
  }
  if (has_empty_total(counts)) {
    return(list(available = FALSE, p_value = NULL,
                note = "Every row and column needs a positive total."))
  }
  result <- fisher.test(counts, alternative = "two.sided")
  list(available = TRUE, p_value = num_or_null(result$p.value), note = NULL)
}

odds_ratio_result <- function(counts, confidence_level) {
  if (nrow(counts) != 2 || ncol(counts) != 2) {
    return(list(available = FALSE, estimate = NULL, ci_lower = NULL,
                ci_upper = NULL, method = "woolf_log", note = "2 by 2 table required."))
  }
  if (any(counts <= 0)) {
    return(list(available = FALSE, estimate = NULL, ci_lower = NULL,
                ci_upper = NULL, method = "woolf_log", note = "Zero cell."))
  }
  a <- counts[1, 1]; b <- counts[1, 2]; c <- counts[2, 1]; d <- counts[2, 2]
  estimate <- (a * d) / (b * c)
  log_estimate <- log(estimate)
  se <- sqrt(1 / a + 1 / b + 1 / c + 1 / d)
  z <- qnorm(1 - (1 - confidence_level) / 2)
  list(
    available = TRUE,
    estimate = num_or_null(estimate),
    ci_lower = num_or_null(exp(log_estimate - z * se)),
    ci_upper = num_or_null(exp(log_estimate + z * se)),
    method = "woolf_log",
    note = NULL
  )
}

relative_risk_result <- function(counts, confidence_level) {
  if (nrow(counts) != 2 || ncol(counts) != 2) {
    return(list(available = FALSE, estimate = NULL, ci_lower = NULL,
                ci_upper = NULL, method = "woolf_log", note = "2 by 2 table required."))
  }
  if (any(counts <= 0)) {
    return(list(available = FALSE, estimate = NULL, ci_lower = NULL,
                ci_upper = NULL, method = "woolf_log", note = "Zero cell."))
  }
  a <- counts[1, 1]; b <- counts[1, 2]; c <- counts[2, 1]; d <- counts[2, 2]
  risk_1 <- a / (a + b)
  risk_2 <- c / (c + d)
  estimate <- risk_1 / risk_2
  log_estimate <- log(estimate)
  se <- sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
  z <- qnorm(1 - (1 - confidence_level) / 2)
  list(
    available = TRUE,
    estimate = num_or_null(estimate),
    ci_lower = num_or_null(exp(log_estimate - z * se)),
    ci_upper = num_or_null(exp(log_estimate + z * se)),
    method = "woolf_log",
    note = NULL
  )
}

expected_and_residuals <- function(counts) {
  if (has_empty_total(counts)) {
    return(list(expected = NULL, pearson_residuals = NULL))
  }
  test <- suppressWarnings(chisq.test(counts))
  expected <- unname(test$expected)
  residuals <- unname(residuals(test, type = "pearson"))
  list(
    expected = lapply(seq_len(nrow(counts)), function(i) as.list(as.numeric(expected[i, ]))),
    pearson_residuals = lapply(seq_len(nrow(counts)), function(i) {
      as.list(as.numeric(residuals[i, ]))
    })
  )
}

make_case <- function(name, file_name, alpha = 0.05, yates_correction = FALSE,
                      confidence_level = 0.95) {
  input <- read_table(file_name)
  counts <- input$counts
  hover <- expected_and_residuals(counts)
  list(
    name = name,
    input_file = file_name,
    params = list(alpha = alpha, yates_correction = yates_correction,
                  confidence_level = confidence_level),
    row_labels = as.list(input$row_labels),
    column_labels = as.list(input$column_labels),
    counts = lapply(seq_len(nrow(counts)), function(i) as.list(as.integer(counts[i, ]))),
    expected = hover$expected,
    pearson_residuals = hover$pearson_residuals,
    chi_square = chi_square_result(counts, yates_correction),
    fisher_exact = fisher_result(counts),
    odds_ratio = odds_ratio_result(counts, confidence_level),
    relative_risk = relative_risk_result(counts, confidence_level)
  )
}

cases <- list(
  make_case("2x2_uncorrected", "input_2x2.csv"),
  make_case("2x2_yates", "input_2x2.csv", yates_correction = TRUE),
  make_case("2x2_small_uncorrected", "input_2x2_small.csv"),
  make_case("2x2_small_yates", "input_2x2_small.csv", yates_correction = TRUE),
  make_case("2x2_zero_cell", "input_2x2_zero.csv"),
  make_case("3x2_chi_square", "input_3x2.csv"),
  make_case("2x3_chi_square", "input_2x3.csv"),
  make_case("3x3_chi_square", "input_3x3.csv"),
  make_case("2x2_empty_row", "input_empty_row.csv"),
  make_case("2x2_alpha_confidence", "input_2x2.csv", alpha = 0.01, confidence_level = 0.9)
)

root <- list(cases = cases)
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
