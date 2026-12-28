# Generate golden expected values for Cox proportional-hazards analysis.
#
# Run from the repository root:
#   Rscript backend/tests/golden/cox/generate.R
#
# Uses R survival 3.8.13: coxph(..., ties = "efron"/"breslow") for the model and
# cox.zph(..., transform = "km") for the proportional-hazards score test.
# Model rows follow Refract's rules: valid time/event, time > 0, group blanks
# join "All", and covariate blanks exclude the row.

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

read_case <- function(file_name) {
  data <- read.csv(file.path(out_dir, file_name), colClasses = "character",
                   check.names = FALSE, na.strings = character(0))
  for (i in seq_along(data)) {
    values <- trimws(data[[i]])
    values[is.na(values)] <- ""
    data[[i]] <- values
  }
  data
}

cox_case <- function(case) {
  params <- case$params
  raw <- read_case(case$input_file)
  header <- names(raw)
  roles <- case$roles
  total <- nrow(raw)
  time <- suppressWarnings(as.numeric(raw[[1]]))
  event <- suppressWarnings(as.numeric(raw[[2]]))
  valid <- is.finite(time) & is.finite(event) & event %in% c(0, 1) & time > 0
  time <- time[valid]
  event <- as.integer(event[valid])

  pred_indices <- which(roles %in% c("group", "covariate"))
  pred_indices <- pred_indices[pred_indices > 2]
  pred_values <- list()
  missing <- rep(FALSE, length(time))
  for (idx in pred_indices) {
    values <- raw[[idx]][valid]
    if (roles[idx] == "group") {
      values[values == ""] <- "All"
    } else {
      missing <- missing | values == ""
    }
    pred_values[[as.character(idx)]] <- values
  }
  keep <- !missing
  time <- time[keep]
  event <- event[keep]
  for (key in names(pred_values)) {
    pred_values[[key]] <- pred_values[[key]][keep]
  }
  n_excluded <- total - length(time)

  predictors <- list()
  design_labels <- character()
  model_df <- data.frame(time = time, event = event)
  term_columns <- list()
  coef_cursor <- 0L
  for (idx in pred_indices) {
    title <- header[idx]
    role <- roles[idx]
    values <- pred_values[[as.character(idx)]]
    coding <- "numeric"
    levels_vec <- character()
    reference <- NULL
    if (role == "group") {
      coding <- "categorical"
    } else {
      numeric_values <- suppressWarnings(as.numeric(values))
      if (!all(is.finite(numeric_values))) {
        coding <- "categorical"
      }
    }
    if (coding == "categorical") {
      levels_vec <- unique(values)
      reference <- levels_vec[1]
      model_df[[title]] <- factor(values, levels = levels_vec)
      term_start <- coef_cursor + 1L
      if (length(levels_vec) > 1) {
        for (level in levels_vec[-1]) {
          design_labels <- c(design_labels, paste0(title, ": ", level, " vs ", reference))
          coef_cursor <- coef_cursor + 1L
        }
      }
      term_columns[[title]] <- seq.int(term_start, coef_cursor)
    } else {
      model_df[[title]] <- as.numeric(values)
      design_labels <- c(design_labels, title)
      coef_cursor <- coef_cursor + 1L
      term_columns[[title]] <- coef_cursor
    }
    predictors[[length(predictors) + 1L]] <- list(
      column = title,
      role = role,
      coding = coding,
      levels = as.list(levels_vec),
      reference_level = reference
    )
  }

  n_subjects <- length(time)
  n_events <- sum(event == 1)

  unavailable <- function(note, ph_note = "The proportional-hazards test needs a fitted Cox model.") {
    list(
      available = FALSE,
      note = note,
      n_subjects = n_subjects,
      n_events = n_events,
      n_excluded = n_excluded,
      predictors = predictors,
      coefficients = list(),
      log_likelihood = NULL,
      null_log_likelihood = NULL,
      aic = NULL,
      overall = list(statistic = NULL, df = NULL, p_value = NULL),
      ph_test = list(
        available = FALSE, terms = list(),
        global_statistic = NULL, global_df = NULL, global_p_value = NULL,
        note = ph_note
      )
    )
  }

  if (length(pred_indices) == 0) {
    return(unavailable("Cox regression needs at least one group or covariate column."))
  }
  if (n_events == 0) {
    return(unavailable("Cox regression needs at least one event."))
  }
  for (predictor in predictors) {
    if (predictor$coding == "categorical" && length(predictor$levels) < 2) {
      return(unavailable("Cox regression needs each categorical predictor to have at least two levels."))
    }
  }

  term_titles <- vapply(predictors, function(p) p$column, character(1))
  formula <- as.formula(paste("Surv(time, event) ~", paste(term_titles, collapse = " + ")))
  fit <- tryCatch(
    suppressWarnings(coxph(formula, data = model_df, ties = params$ties, x = TRUE)),
    error = function(e) NULL
  )
  if (is.null(fit) || length(fit$coefficients) != length(design_labels)) {
    return(unavailable("Cox regression could not be computed for these data."))
  }
  beta <- as.numeric(fit$coefficients)
  variance <- tryCatch(as.matrix(vcov(fit)), error = function(e) NULL)
  if (is.null(variance) || any(!is.finite(beta)) || any(!is.finite(variance))) {
    return(unavailable("Cox regression could not be computed for these data."))
  }
  se <- sqrt(diag(variance))
  if (any(!is.finite(se)) || any(se <= 0)) {
    return(unavailable("Cox regression could not be computed for these data."))
  }
  z_crit <- qnorm(1 - (1 - params$confidence_level) / 2)
  z_values <- beta / se
  p_values <- 2 * pnorm(-abs(z_values))
  coefficients <- list()
  coef_index <- 0L
  for (predictor in predictors) {
    if (predictor$coding == "numeric") {
      coef_index <- coef_index + 1L
      i <- coef_index
      coefficients[[i]] <- list(
        term = design_labels[i], column = predictor$column, role = predictor$role,
        level = NULL, reference_level = NULL,
        coefficient = beta[i], standard_error = se[i], z = z_values[i],
        p_value = p_values[i], hazard_ratio = exp(beta[i]),
        ci_lower = exp(beta[i] - z_crit * se[i]),
        ci_upper = exp(beta[i] + z_crit * se[i])
      )
    } else {
      for (level in predictor$levels[-1]) {
        coef_index <- coef_index + 1L
        i <- coef_index
        coefficients[[i]] <- list(
          term = design_labels[i], column = predictor$column, role = predictor$role,
          level = level, reference_level = predictor$reference_level,
          coefficient = beta[i], standard_error = se[i], z = z_values[i],
          p_value = p_values[i], hazard_ratio = exp(beta[i]),
          ci_lower = exp(beta[i] - z_crit * se[i]),
          ci_upper = exp(beta[i] + z_crit * se[i])
        )
      }
    }
  }

  loglik <- as.numeric(fit$loglik)
  null_ll <- loglik[1]
  fitted_ll <- loglik[2]
  df <- length(beta)
  lr_stat <- 2 * (fitted_ll - null_ll)
  lr_p <- pchisq(lr_stat, df, lower.tail = FALSE)
  aic <- -2 * fitted_ll + 2 * df

  zph <- tryCatch(
    suppressWarnings(cox.zph(fit, transform = "km", global = TRUE)),
    error = function(e) NULL
  )
  ph_test <- list(
    available = FALSE, terms = list(),
    global_statistic = NULL, global_df = NULL, global_p_value = NULL,
    note = "The proportional-hazards test could not be computed for these data."
  )
  if (!is.null(zph)) {
    table <- zph$table
    if (!is.null(table) && nrow(table) == length(term_titles) + 1) {
      ph_terms <- vector("list", length(term_titles))
      ok <- TRUE
      for (i in seq_along(term_titles)) {
        chisq <- num_or_null(table[i, "chisq"])
        p_value <- num_or_null(table[i, "p"])
        if (is.null(chisq) || is.null(p_value) || rownames(table)[i] != term_titles[i]) {
          ok <- FALSE
          break
        }
        ph_terms[[i]] <- list(
          term = term_titles[i],
          statistic = chisq,
          df = as.integer(table[i, "df"]),
          p_value = p_value
        )
      }
      global_stat <- num_or_null(table[nrow(table), "chisq"])
      global_df <- as.integer(table[nrow(table), "df"])
      global_p <- num_or_null(table[nrow(table), "p"])
      if (ok && !is.null(global_stat) && !is.null(global_p)) {
        ph_test <- list(
          available = TRUE, terms = ph_terms,
          global_statistic = global_stat, global_df = global_df,
          global_p_value = global_p, note = NULL
        )
      }
    }
  }

  list(
    available = TRUE,
    note = NULL,
    n_subjects = n_subjects,
    n_events = n_events,
    n_excluded = n_excluded,
    predictors = predictors,
    coefficients = coefficients,
    log_likelihood = fitted_ll,
    null_log_likelihood = null_ll,
    aic = aic,
    overall = list(statistic = lr_stat, df = df, p_value = lr_p),
    ph_test = ph_test
  )
}

cases <- list(
  list(name = "group_only", input_file = "group.csv",
       roles = c("time", "event", "group"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron")),
  list(name = "numeric_only", input_file = "numeric.csv",
       roles = c("time", "event", "covariate"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron")),
  list(name = "mixed_efron", input_file = "mixed.csv",
       roles = c("time", "event", "group", "covariate", "covariate"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron")),
  list(name = "mixed_breslow", input_file = "mixed.csv",
       roles = c("time", "event", "group", "covariate", "covariate"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "breslow")),
  list(name = "mixed_narrow_ci", input_file = "mixed.csv",
       roles = c("time", "event", "group", "covariate", "covariate"),
       params = list(alpha = 0.01, confidence_level = 0.90, ties = "efron")),
  list(name = "ties_efron", input_file = "ties.csv",
       roles = c("time", "event", "group", "covariate"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron")),
  list(name = "ties_breslow", input_file = "ties.csv",
       roles = c("time", "event", "group", "covariate"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "breslow")),
  list(name = "no_predictors", input_file = "no_predictors.csv",
       roles = c("time", "event"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron")),
  list(name = "one_level_group", input_file = "one_level.csv",
       roles = c("time", "event", "group"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron")),
  list(name = "no_events", input_file = "no_events.csv",
       roles = c("time", "event", "group"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron")),
  list(name = "constant_covariate", input_file = "constant.csv",
       roles = c("time", "event", "covariate"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron")),
  list(name = "near_collinear", input_file = "near_collinear.csv",
       roles = c("time", "event", "covariate", "covariate"),
       params = list(alpha = 0.05, confidence_level = 0.95, ties = "efron"))
)

out_cases <- lapply(cases, function(case) {
  result <- cox_case(case)
  c(list(
    name = case$name,
    input_file = case$input_file,
    roles = as.list(case$roles),
    params = case$params
  ), result)
})

writeLines(to_json(list(cases = out_cases)), file.path(out_dir, "expected.json"))
cat("Wrote", file.path(out_dir, "expected.json"), "\n")
