#!/usr/bin/env Rscript
# Generate golden expected values for the one-sample Wilcoxon signed-rank path.
#
# Run from the repository root:
#   Rscript backend/tests/golden/one_sample_wilcoxon/generate.R
#
# Base R only (R 4.6.2). The reference calls wilcox.test directly:
# exact conditional distribution for n < 50, normal approximation otherwise,
# exact order-statistic CI when there are no ties/zeros, and normal-approximation
# CI otherwise (exact = FALSE, correct as requested, tol.root = 1e-12).
# Formulas and conventions are documented in docs/stats/one-sample.md.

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

parse_column <- function(raw) {
  raw <- trimws(as.character(raw))
  is_missing <- is.na(raw) | raw == ""
  candidates <- raw[!is_missing]
  parsed <- suppressWarnings(as.numeric(candidates))
  x <- parsed[!is.na(parsed) & is.finite(parsed)]
  as.numeric(x)
}

wilcoxon_z <- function(x, mu, alternative, continuity_correction) {
  differences <- x - mu
  differences <- differences[differences != 0]
  n <- length(differences)
  if (n == 0) return(NULL)
  ranks <- rank(abs(differences))
  statistic <- sum(ranks[differences > 0])
  mean_value <- n * (n + 1) / 4
  variance <- n * (n + 1) * (2 * n + 1) / 24
  tie_counts <- as.numeric(table(ranks))
  variance <- variance - sum(tie_counts^3 - tie_counts) / 48
  if (variance <= 0) return(NULL)
  difference <- statistic - mean_value
  correction <- 0
  if (continuity_correction) {
    if (alternative == "two-sided") {
      correction <- if (difference == 0) 0 else if (difference > 0) 0.5 else -0.5
    } else if (alternative == "greater") {
      correction <- 0.5
    } else {
      correction <- -0.5
    }
  }
  (difference - correction) / sqrt(variance)
}

compute_wilcoxon <- function(x, mu, alternative, confidence_level,
                             continuity_correction) {
  n <- length(x)
  differences <- x - mu
  zeros <- sum(differences == 0)
  nonzero <- differences[differences != 0]
  n_used <- length(nonzero)
  ranks_all <- rank(abs(differences))
  ranks_nonzero <- if (n_used > 0) rank(abs(nonzero)) else numeric(0)
  has_ties_all <- length(ranks_all) != length(unique(ranks_all))
  has_ties_nonzero <- length(ranks_nonzero) != length(unique(ranks_nonzero))
  total_rank <- n_used * (n_used + 1) / 2
  effect_size <- if (total_rank > 0) {
    positive_rank <- sum(ranks_nonzero[nonzero > 0])
    (2 * positive_rank - total_rank) / total_rank
  } else {
    NULL
  }

  z_value <- NULL
  r_alternative <- if (alternative == "two-sided") "two.sided" else alternative
  if (n < 50) {
    method <- "exact"
    ties <- has_ties_all
    wt <- wilcox.test(x, mu = mu, alternative = r_alternative, exact = TRUE,
                      conf.int = FALSE)
    statistic <- unname(wt$statistic)
    p_value <- wt$p.value
    if (zeros == 0 && !ties) {
      ci_method <- "exact"
      wc <- wilcox.test(x, mu = mu, alternative = r_alternative, exact = TRUE,
                        conf.int = TRUE, conf.level = confidence_level)
    } else {
      ci_method <- "normal_approximation"
      wc <- wilcox.test(x, mu = mu, alternative = r_alternative, exact = FALSE,
                        correct = continuity_correction, conf.int = TRUE,
                        conf.level = confidence_level, tol.root = 1e-12)
    }
  } else {
    method <- "normal_approximation"
    ties <- has_ties_nonzero
    wc <- wilcox.test(x, mu = mu, alternative = r_alternative, exact = FALSE,
                      correct = continuity_correction, conf.int = TRUE,
                      conf.level = confidence_level, tol.root = 1e-12)
    statistic <- unname(wc$statistic)
    p_value <- wc$p.value
    ci_method <- "normal_approximation"
    z_value <- wilcoxon_z(x, mu, alternative, continuity_correction)
  }

  bounds <- as.numeric(wc$conf.int)
  achieved <- attr(wc$conf.int, "conf.level")
  if (!is.null(achieved) && (length(achieved) == 0 || !is.finite(achieved))) {
    achieved <- NULL
  }
  # Refract always reports the Hodges-Lehmann estimate as the median of all
  # Walsh averages; R's exact CI reports the same value.
  walsh <- outer(x, x, "+")
  estimate <- median(sort(walsh[upper.tri(walsh, diag = TRUE)]) / 2)

  list(
    available = TRUE,
    statistic = num_or_null(statistic),
    p_value = num_or_null(min(1, max(0, p_value))),
    method = method,
    z = num_or_null(z_value),
    effect_size = num_or_null(effect_size),
    pseudo_median = num_or_null(estimate),
    ci_lower = num_or_null(bounds[1]),
    ci_upper = num_or_null(bounds[2]),
    ci_method = ci_method,
    achieved_confidence_level = num_or_null(achieved),
    zeros = as.integer(zeros),
    ties = ties,
    n_used = as.integer(n_used)
  )
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE,
                 na.strings = character(0))

case_defs <- list(
  list(
    name = "wilcoxon_two_sided_null5",
    params = list(test = "wilcoxon", null_value = 5, alternative = "two-sided",
                  confidence_level = 0.95, alpha = 0.05,
                  continuity_correction = TRUE),
    columns = c("Normal", "Shifted", "Zeros", "Ties", "Mixed",
                "LargeTie", "LargeNoTies")
  ),
  list(
    name = "wilcoxon_greater_null2_5",
    params = list(test = "wilcoxon", null_value = 2.5, alternative = "greater",
                  confidence_level = 0.9, alpha = 0.05,
                  continuity_correction = TRUE),
    columns = c("Normal", "Shifted", "Zeros", "Ties", "Mixed",
                "LargeTie", "LargeNoTies")
  ),
  list(
    name = "wilcoxon_less_null0_no_correction",
    params = list(test = "wilcoxon", null_value = 0, alternative = "less",
                  confidence_level = 0.99, alpha = 0.01,
                  continuity_correction = FALSE),
    columns = c("Normal", "Shifted", "Ties", "Mixed",
                "LargeTie", "LargeNoTies")
  ),
  list(
    name = "wilcoxon_two_sided_no_correction",
    params = list(test = "wilcoxon", null_value = 5, alternative = "two-sided",
                  confidence_level = 0.95, alpha = 0.05,
                  continuity_correction = FALSE),
    columns = c("Normal", "Shifted", "Zeros", "Ties",
                "LargeTie", "LargeNoTies")
  )
)

build_case <- function(def) {
  p <- def$params
  columns <- lapply(def$columns, function(title) {
    x <- parse_column(data[[title]])
    list(
      title = title,
      wilcoxon = compute_wilcoxon(x, p$null_value, p$alternative,
                                  p$confidence_level, p$continuity_correction)
    )
  })
  list(name = def$name, params = p, columns = columns)
}

root <- list(cases = lapply(case_defs, build_case))
output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
