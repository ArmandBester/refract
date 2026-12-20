#!/usr/bin/env Rscript
# Generate golden expected values for Column descriptive statistics.
#
# Run from the repository root:
#   Rscript backend/tests/golden/descriptive/generate.R
#
# Base R only. Formulas and reference citations are documented in
# docs/stats/descriptive.md.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) dirname(normalizePath(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

confidence_level <- 0.95
frequency_bins <- 5L
alpha <- 0.05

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

na_if_null <- function(v) if (is.null(v) || length(v) == 0 || !is.finite(v)) NA_real_ else as.numeric(v)

normal_test <- function(statistic, p_value, available, note = "") {
  list(
    available = available,
    statistic = if (available) statistic else NA_real_,
    p_value = if (available) p_value else NA_real_,
    note = if (available) "" else note
  )
}

compute_column <- function(title, raw) {
  raw <- trimws(as.character(raw))
  is_missing <- is.na(raw) | raw == ""
  missing <- sum(is_missing)
  parsed <- suppressWarnings(as.numeric(raw[!is_missing]))
  non_numeric <- sum(is.na(parsed))
  valid_positions <- which(!is_missing)[!is.na(parsed)]
  x <- parsed[!is.na(parsed)]
  n <- length(x)

  empty_result <- function(n, missing, non_numeric, note) {
    list(
      column_title = title,
      n = as.integer(n),
      missing = as.integer(missing),
      non_numeric = as.integer(non_numeric),
      min = NA_real_, q1 = NA_real_, median = NA_real_, q3 = NA_real_, max = NA_real_,
      mean = NA_real_, sd = NA_real_, sem = NA_real_,
      ci_lower = NA_real_, ci_upper = NA_real_,
      cv_percent = NA_real_, skewness = NA_real_, kurtosis = NA_real_,
      geometric_mean = NA_real_,
      frequency = list(),
      qq = list(),
      shapiro_wilk = normal_test(NA_real_, NA_real_, FALSE, note),
      d_agostino_k2 = normal_test(NA_real_, NA_real_, FALSE, note),
      anderson_darling = list(
        available = FALSE, statistic = NA_real_, critical_values = list(), note = note
      ),
      kolmogorov_smirnov = normal_test(NA_real_, NA_real_, FALSE, note),
      grubbs = list(
        available = FALSE, statistic = NA_real_, critical_value = NA_real_,
        p_value = NA_real_, is_outlier = NA, row_index = NA_real_, value = NA_real_,
        note = note
      )
    )
  }

  if (n == 0) {
    return(empty_result(n, missing, non_numeric, "No numeric values"))
  }

  m <- mean(x)
  s <- if (n >= 2) sd(x) else NA_real_
  sem <- if (n >= 2) s / sqrt(n) else NA_real_
  tcrit <- if (n >= 2) qt(1 - (1 - confidence_level) / 2, n - 1) else NA_real_
  ci_lower <- if (n >= 2) m - tcrit * sem else NA_real_
  ci_upper <- if (n >= 2) m + tcrit * sem else NA_real_
  qs <- quantile(x, probs = c(0.25, 0.5, 0.75), type = 7, names = FALSE)

  m2 <- mean((x - m)^2)
  m3 <- mean((x - m)^3)
  m4 <- mean((x - m)^4)
  g1 <- if (n >= 3 && m2 > 0) m3 / m2^1.5 else NA_real_
  skewness <- if (n >= 3 && m2 > 0) sqrt(n * (n - 1)) / (n - 2) * g1 else NA_real_
  g2 <- if (n >= 4 && m2 > 0) m4 / m2^2 - 3 else NA_real_
  kurtosis <- if (n >= 4 && m2 > 0) ((n + 1) * g2 + 6) * (n - 1) / ((n - 2) * (n - 3)) else NA_real_
  cv_percent <- if (n >= 2 && m != 0) 100 * s / m else NA_real_
  geometric_mean <- if (all(x > 0)) exp(mean(log(x))) else NA_real_

  # Frequency bins match numpy.histogram: [lower, upper) except the last bin is closed.
  if (min(x) == max(x)) {
    frequency <- list(list(lower = min(x), upper = max(x), count = as.integer(n)))
  } else {
    edges <- seq(min(x), max(x), length.out = frequency_bins + 1L)
    counts <- integer(frequency_bins)
    width <- (max(x) - min(x)) / frequency_bins
    for (v in x) {
      idx <- floor((v - min(x)) / width) + 1L
      if (v >= max(x)) idx <- frequency_bins
      idx <- max(1L, min(frequency_bins, idx))
      counts[idx] <- counts[idx] + 1L
    }
    frequency <- lapply(seq_len(frequency_bins), function(i) {
      list(lower = edges[i], upper = edges[i + 1L], count = as.integer(counts[i]))
    })
  }

  qq <- if (n >= 2 && s > 0) {
    xs <- sort(x)
    probs <- (seq_len(n) - 0.5) / n
    lapply(seq_len(n), function(i) {
      list(theoretical = qnorm(probs[i]), sample = xs[i])
    })
  } else {
    list()
  }

  all_identical <- (n >= 2 && s == 0) || n < 3
  norm_note <- if (n < 3) {
    "Requires at least 3 numeric values"
  } else if (s == 0) {
    "All values are identical; normality test is not meaningful"
  } else {
    ""
  }

  shapiro <- if (!all_identical) {
    st <- shapiro.test(x)
    normal_test(unname(st$statistic), st$p.value, TRUE)
  } else {
    normal_test(NA_real_, NA_real_, FALSE, norm_note)
  }

  dagostino <- if (n >= 8 && s > 0) {
    b2 <- m3 / m2^1.5
    y <- b2 * sqrt((n + 1) * (n + 3) / (6 * (n - 2)))
    beta2 <- 3 * (n^2 + 27 * n - 70) * (n + 1) * (n + 3) /
      ((n - 2) * (n + 5) * (n + 7) * (n + 9))
    W2 <- -1 + sqrt(2 * (beta2 - 1))
    delta <- 1 / sqrt(0.5 * log(W2))
    a1 <- sqrt(2 / (W2 - 1))
    yz <- ifelse(y == 0, 1, y)
    z1 <- delta * log(yz / a1 + sqrt((yz / a1)^2 + 1))
    b2k <- m4 / m2^2
    E <- 3 * (n - 1) / (n + 1)
    varb2 <- 24 * n * (n - 2) * (n - 3) / ((n + 1)^2 * (n + 3) * (n + 5))
    xx <- (b2k - E) / sqrt(varb2)
    sqrtbeta1 <- 6 * (n^2 - 5 * n + 2) / ((n + 7) * (n + 9)) *
      sqrt((6 * (n + 3) * (n + 5)) / (n * (n - 2) * (n - 3)))
    A <- 6 + 8 / sqrtbeta1 * (2 / sqrtbeta1 + sqrt(1 + 4 / sqrtbeta1^2))
    term1 <- 1 - 2 / (9 * A)
    denom <- 1 + xx * sqrt(2 / (A - 4))
    term2 <- sign(denom) * ((1 - 2 / A) / abs(denom))^(1 / 3)
    z2 <- (term1 - term2) / sqrt(2 / (9 * A))
    k2 <- z1^2 + z2^2
    p <- pchisq(k2, df = 2, lower.tail = FALSE)
    normal_test(k2, p, TRUE)
  } else {
    note <- if (n < 8) "Requires at least 8 numeric values" else "All values are identical; normality test is not meaningful"
    if (n >= 8 && s == 0) note <- "All values are identical; normality test is not meaningful"
    normal_test(NA_real_, NA_real_, FALSE, note)
  }

  anderson <- if (n >= 3 && s > 0) {
    xs <- sort(x)
    z <- (xs - m) / s
    logcdf <- pnorm(z, lower.tail = TRUE, log.p = TRUE)
    logsf <- pnorm(z, lower.tail = FALSE, log.p = TRUE)
    i <- seq_len(n)
    a2 <- -n - (1 / n) * sum((2 * i - 1) * (logcdf + rev(logsf)))
    avals <- c(0.561, 0.631, 0.752, 0.873, 1.035)
    sig <- c(0.15, 0.10, 0.05, 0.025, 0.01)
    critical <- round(avals / (1 + 0.75 / n + 2.25 / n^2), 3)
    list(
      available = TRUE,
      statistic = a2,
      critical_values = lapply(seq_along(sig), function(j) {
        list(significance = sig[j], value = critical[j])
      }),
      note = ""
    )
  } else {
    list(
      available = FALSE, statistic = NA_real_, critical_values = list(),
      note = if (n < 3) "Requires at least 3 numeric values" else "All values are identical; normality test is not meaningful"
    )
  }

  ks <- if (n >= 2 && s > 0) {
    st <- suppressWarnings(ks.test(x, "pnorm", mean = m, sd = s))
    normal_test(unname(st$statistic), st$p.value, TRUE)
  } else {
    normal_test(NA_real_, NA_real_, FALSE, norm_note)
  }

  grubbs <- if (n >= 3 && s > 0) {
    deviations <- abs(x - m)
    local_idx <- which.max(deviations)
    G <- deviations[local_idx] / s
    tcrit_g <- qt(1 - alpha / (2 * n), n - 2)
    gcrit <- (n - 1) / sqrt(n) * sqrt(tcrit_g^2 / (n - 2 + tcrit_g^2))
    tstat <- sqrt(G^2 * n * (n - 2) / ((n - 1)^2 - G^2 * n))
    pval <- min(1, 2 * n * pt(-abs(tstat), n - 2))
    list(
      available = TRUE, statistic = G, critical_value = gcrit, p_value = pval,
      is_outlier = G > gcrit,
      row_index = as.integer(valid_positions[local_idx] - 1),
      value = x[local_idx],
      note = ""
    )
  } else {
    list(
      available = FALSE, statistic = NA_real_, critical_value = NA_real_,
      p_value = NA_real_, is_outlier = NA, row_index = NA_real_, value = NA_real_,
      note = if (n < 3) "Requires at least 3 numeric values" else "All values are identical; Grubbs test is undefined"
    )
  }

  list(
    column_title = title,
    n = as.integer(n),
    missing = as.integer(missing),
    non_numeric = as.integer(non_numeric),
    min = min(x),
    q1 = qs[1],
    median = qs[2],
    q3 = qs[3],
    max = max(x),
    mean = m,
    sd = na_if_null(s),
    sem = na_if_null(sem),
    ci_lower = na_if_null(ci_lower),
    ci_upper = na_if_null(ci_upper),
    cv_percent = na_if_null(cv_percent),
    skewness = na_if_null(skewness),
    kurtosis = na_if_null(kurtosis),
    geometric_mean = na_if_null(geometric_mean),
    frequency = frequency,
    qq = qq,
    shapiro_wilk = shapiro,
    d_agostino_k2 = dagostino,
    anderson_darling = anderson,
    kolmogorov_smirnov = ks,
    grubbs = grubbs
  )
}

input_path <- file.path(out_dir, "input.csv")
data <- read.csv(input_path, colClasses = "character", check.names = FALSE, na.strings = character(0))

columns <- lapply(names(data), function(name) compute_column(name, data[[name]]))
root <- list(
  params = list(
    confidence_level = confidence_level,
    frequency_bins = as.integer(frequency_bins),
    alpha = alpha
  ),
  columns = columns
)

output_path <- file.path(out_dir, "expected.json")
writeLines(to_json(root), output_path)
cat("Wrote", output_path, "\n")
