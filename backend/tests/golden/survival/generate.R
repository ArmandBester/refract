# Generate golden expected values for the survival analysis (Phase 4 slice).
#
# Run from the repository root:
#   Rscript backend/tests/golden/survival/generate.R
#
# Uses R survival 3.8.13: survfit(Surv(time, event) ~ group, conf.type = "log")
# for Kaplan-Meier curves, medians with log confidence intervals, and RMST to
# the largest observed time; survdiff for the log-rank test (rho = 0).
# Rows with time 0 are dropped before fitting, matching Refract's convention.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

suppressPackageStartupMessages(library(survival))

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

read_survival <- function(file_name) {
  data <- read.csv(file.path(out_dir, file_name), colClasses = "character",
                   check.names = FALSE, na.strings = character(0))
  time <- as.numeric(trimws(data[[1]]))
  event <- as.numeric(trimws(data[[2]]))
  if (ncol(data) >= 3) {
    group <- trimws(data[[3]])
    group[group == ""] <- "All"
  } else {
    group <- rep("All", nrow(data))
  }
  keep <- !is.na(time) & !is.na(event)
  time <- time[keep]; event <- event[keep]; group <- group[keep]
  zero_time <- sum(time == 0)
  nz <- time > 0
  list(time = time[nz], event = event[nz], group = group[nz],
       zero_time_rows = zero_time, dropped_rows = nrow(data) - sum(keep))
}

km_case <- function(sim, confidence_level, trend_scores = NULL) {
  time <- sim$time; event <- sim$event; group <- sim$group
  groups <- unique(group)
  if (length(time) == 0) {
    return(list(rows = NULL, curves = list(), log_rank = NULL, log_rank_trend = NULL))
  }
  tau <- max(time)
  data <- data.frame(time = time, event = event, group = factor(group, levels = groups))
  fit <- survfit(Surv(time, event) ~ group, data = data,
                 conf.type = "log", conf.int = confidence_level)
  table <- summary(fit, rmean = tau)$table
  if (!is.matrix(table)) {
    table <- matrix(table, nrow = 1, dimnames = list(NULL, names(table)))
  }
  curves <- vector("list", length(groups))
  for (i in seq_along(groups)) {
    g <- groups[i]
    idx <- which(group == g)
    gt <- time[idx]; ge <- event[idx]; n <- length(gt)
    rows_idx <- integer(0)
    if (length(fit$strata) > 0) {
      starts <- cumsum(c(1, head(fit$strata, -1)))
      ends <- cumsum(fit$strata)
      rows_idx <- starts[i]:ends[i]
    } else {
      rows_idx <- seq_along(fit$time)
    }
    pts <- vector("list", length(rows_idx))
    for (k in seq_along(rows_idx)) {
      j <- rows_idx[k]
      std_err <- if (is.finite(fit$std.err[j])) fit$std.err[j] * fit$surv[j] else NULL
      pts[[k]] <- list(
        time = fit$time[j],
        n_at_risk = fit$n.risk[j],
        events = fit$n.event[j],
        censored = fit$n.censor[j],
        survival = fit$surv[j],
        standard_error = num_or_null(std_err),
        ci_lower = num_or_null(fit$lower[j]),
        ci_upper = num_or_null(fit$upper[j])
      )
    }
    curves[[i]] <- list(
      group = g,
      subjects = n,
      events = sum(ge == 1),
      censored = sum(ge == 0),
      median_survival = num_or_null(table[i, "median"]),
      median_ci_lower = num_or_null(table[i, ncol(table) - 1]),
      median_ci_upper = num_or_null(table[i, ncol(table)]),
      rmst = num_or_null(table[i, "rmean"]),
      points = pts
    )
  }
  lr <- list(available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
             groups = list(), note = "The log-rank test needs at least two groups.")
  scores <- if (is.null(trend_scores)) {
    as.numeric(seq_along(groups))
  } else {
    vapply(groups, function(g) {
      value <- trend_scores[[g]]
      if (is.null(value)) NA_real_ else as.numeric(value)
    }, numeric(1))
  }
  trend <- list(
    available = FALSE, statistic = NULL, df = NULL, p_value = NULL,
    scores = as.list(setNames(as.numeric(scores), groups)),
    note = "The log-rank trend test needs at least two groups."
  )
  if (length(groups) >= 2 && sum(event == 1) > 0) {
    sd_fit <- survdiff(Surv(time, event) ~ group, data = data, rho = 0)
    df <- length(sd_fit$n) - 1
    chi <- num_or_null(sd_fit$chisq)
    p <- if (!is.null(chi)) num_or_null(pchisq(chi, df, lower.tail = FALSE)) else NULL
    if (!is.null(chi) && !is.null(p)) {
      lr_groups <- lapply(seq_along(groups), function(i) {
        list(group = groups[i], subjects = as.integer(sd_fit$n[i]),
             events = as.integer(sd_fit$obs[i]),
             expected_events = num_or_null(sd_fit$exp[i]))
      })
      lr <- list(available = TRUE, statistic = chi, df = as.integer(df),
                 p_value = p, groups = lr_groups, note = NULL)
    } else {
      lr$note <- "The log-rank test could not be computed for these data."
    }
    if (any(!is.finite(scores))) {
      trend$note <- "Trend scores must be finite numbers for every group."
    } else if (length(unique(scores)) <= 1) {
      trend$note <- "The log-rank trend test needs scores that are not all equal."
    } else {
      cvec <- as.numeric(scores)
      u <- sum(cvec * (sd_fit$obs - sd_fit$exp))
      v <- as.numeric(t(cvec) %*% sd_fit$var %*% cvec)
      if (is.finite(u) && is.finite(v) && v > 0) {
        stat <- u^2 / v
        p_trend <- num_or_null(pchisq(stat, 1, lower.tail = FALSE))
        if (is.finite(stat) && !is.null(p_trend)) {
          trend <- list(available = TRUE, statistic = stat, df = 1L,
                        p_value = p_trend,
                        scores = as.list(setNames(cvec, groups)), note = NULL)
        } else {
          trend$note <- "The log-rank trend test could not be computed for these data."
        }
      } else {
        trend$note <- "The log-rank trend test could not be computed for these data."
      }
    }
  } else if (sum(event == 1) == 0) {
    lr$note <- "The log-rank test needs at least one event."
    trend$note <- "The log-rank trend test needs at least one event."
  }
  list(curves = curves, log_rank = lr, log_rank_trend = trend)
}

cases <- list(
  list(name = "two_groups", input_file = "two_groups.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "three_groups", input_file = "three_groups.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "heavy_censoring", input_file = "heavy_censoring.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "ties", input_file = "ties.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "all_events", input_file = "all_events.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "one_group", input_file = "one_group.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "zero_events", input_file = "zero_events.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "zero_time", input_file = "zero_time.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "blank_group", input_file = "blank_group.csv",
       params = list(alpha = 0.05, confidence_level = 0.95)),
  list(name = "confidence_90", input_file = "two_groups.csv",
       params = list(alpha = 0.01, confidence_level = 0.9)),
  list(name = "trend_custom_scores", input_file = "three_groups.csv",
       params = list(alpha = 0.05, confidence_level = 0.95,
                     trend_scores = list(Control = 0, Low = 1, High = 3))),
  list(name = "trend_equal_scores", input_file = "three_groups.csv",
       params = list(alpha = 0.05, confidence_level = 0.95,
                     trend_scores = list(Control = 1, Low = 1, High = 1))),
  list(name = "near_collinear", input_file = "near_collinear.csv",
       params = list(alpha = 0.05, confidence_level = 0.95))
)

out_cases <- lapply(cases, function(case) {
  sim <- read_survival(case$input_file)
  km <- km_case(sim, case$params$confidence_level, case$params$trend_scores)
  list(
    name = case$name,
    input_file = case$input_file,
    params = case$params,
    zero_time_rows = sim$zero_time_rows,
    dropped_rows = sim$dropped_rows,
    curves = km$curves,
    log_rank = km$log_rank,
    log_rank_trend = km$log_rank_trend
  )
})

writeLines(to_json(list(cases = out_cases)), file.path(out_dir, "expected.json"))
cat("Wrote", file.path(out_dir, "expected.json"), "\n")
