#!/usr/bin/env Rscript

# Golden reference for nonlinear parameter comparison between two datasets.
# Fits each dataset with base R nls(), then applies the Prism FAQ 1765 t test.

dir <- "backend/tests/golden/nonlinear_parameter_comparison"
out_path <- file.path(dir, "expected.json")

num <- function(value) {
  if (is.null(value) || is.na(value) || !is.finite(value)) return("null")
  sprintf("%.17g", value)
}

read_input <- function(name) {
  rows <- read.csv(file.path(dir, name), colClasses = "character")
  list(
    titles = names(rows),
    x = as.numeric(rows[[1]]),
    ys = lapply(rows[-1], function(column) suppressWarnings(as.numeric(column))),
    missing = vapply(rows[-1], function(column) sum(is.na(column) | trimws(column) == ""), integer(1)),
    non_numeric = vapply(
      rows[-1],
      function(column) {
        sum(!is.na(column) & trimws(column) != "" & !is.finite(suppressWarnings(as.numeric(column))))
      },
      integer(1)
    )
  )
}

substitute_fixed <- function(rhs, fixed) {
  if (length(fixed) == 0) return(rhs)
  for (name in names(fixed)) {
    replacement <- sprintf("(%.17g)", fixed[[name]])
    rhs <- gsub(paste0("\\b", name, "\\b"), replacement, rhs, perl = TRUE)
  }
  rhs
}

fit_one <- function(x, y, equation, fixed_values, bounds, custom_equation = NULL, initial_values = NULL) {
  ok <- is.finite(x) & is.finite(y)
  data <- data.frame(x = x[ok], y = y[ok])
  names_order <- if (equation == "custom") {
    custom_equation$parameters
  } else {
    switch(
      equation,
      linear = c("Intercept", "Slope"),
      one_phase_decay = c("Plateau", "Span", "k")
    )
  }
  free_names <- setdiff(names_order, names(fixed_values))
  formula <- switch(
    equation,
    custom = {
      rhs <- substitute_fixed(gsub("X", "x", custom_equation$expression, fixed = TRUE), fixed_values)
      as.formula(paste("y ~", rhs))
    },
    linear = {
      if (identical(free_names, c("Intercept", "Slope"))) {
        y ~ Intercept + Slope * x
      } else if (identical(free_names, "Intercept")) {
        y ~ Intercept + offset_term * x
      } else if (identical(free_names, "Slope")) {
        y ~ offset_term + Slope * x
      } else {
        stop("unsupported linear fixed combination")
      }
    },
    one_phase_decay = {
      if (identical(free_names, c("Plateau", "Span", "k"))) {
        y ~ Plateau + Span * exp(-k * x)
      } else if (identical(free_names, c("Span", "k"))) {
        y ~ offset_term + Span * exp(-k * x)
      } else {
        stop("unsupported decay fixed combination")
      }
    }
  )
  offset_term <- if (equation == "linear") {
    if (identical(free_names, "Intercept")) fixed_values[["Slope"]] else fixed_values[["Intercept"]]
  } else if (equation == "one_phase_decay") {
    fixed_values[["Plateau"]]
  } else {
    NULL
  }
  start <- if (!is.null(initial_values)) {
    unlist(initial_values)[free_names]
  } else {
    switch(
      equation,
      custom = stop("custom equations require initial_values"),
      linear = {
        line <- coef(lm(y ~ x, data = data))
        out <- c()
        if ("Intercept" %in% free_names) out["Intercept"] <- unname(line[1])
        if ("Slope" %in% free_names) out["Slope"] <- unname(line[2])
        out
      },
      one_phase_decay = {
        out <- c()
        if ("Plateau" %in% free_names) out["Plateau"] <- min(data$y)
        if ("Span" %in% free_names) out["Span"] <- max(data$y) - min(data$y)
        if ("k" %in% free_names) out["k"] <- 0.5
        out
      }
    )
  }
  if (length(bounds) > 0) {
    lower <- vapply(
      names(start),
      function(name) if (name %in% names(bounds)) bounds[[name]][1] else -Inf,
      numeric(1)
    )
    upper <- vapply(
      names(start),
      function(name) if (name %in% names(bounds)) bounds[[name]][2] else Inf,
      numeric(1)
    )
    fit <- nls(
      formula,
      data = data,
      start = start,
      algorithm = "port",
      lower = lower,
      upper = upper,
      control = nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-8)
    )
  } else {
    fit <- nls(
      formula,
      data = data,
      start = start,
      control = nls.control(maxiter = 500, minFactor = 1e-12, tol = 1e-8)
    )
  }
  fit
}

run_case <- function(id, input_name, equation, parameter, fixed_values, bounds, confidence_level = 0.95, alpha = 0.05, custom_equation = NULL, initial_values = NULL) {
  input <- read_input(input_name)
  y1 <- input$ys[[1]]
  y2 <- input$ys[[2]]
  fit1 <- fit_one(input$x, y1, equation, fixed_values, bounds, custom_equation, initial_values)
  fit2 <- fit_one(input$x, y2, equation, fixed_values, bounds, custom_equation, initial_values)
  coef1 <- summary(fit1)$coefficients
  coef2 <- summary(fit2)$coefficients
  est_a <- unname(coef1[parameter, "Estimate"])
  est_b <- unname(coef2[parameter, "Estimate"])
  se_a <- unname(coef1[parameter, "Std. Error"])
  se_b <- unname(coef2[parameter, "Std. Error"])
  df_a <- as.integer(df.residual(fit1))
  df_b <- as.integer(df.residual(fit2))
  difference <- est_a - est_b
  se_diff <- sqrt(se_a^2 + se_b^2)
  t_value <- difference / se_diff
  df <- df_a + df_b
  p_value <- 2 * pt(-abs(t_value), df)
  t_critical <- qt((1 + confidence_level) / 2, df)
  ci_lower <- difference - t_critical * se_diff
  ci_upper <- difference + t_critical * se_diff
  fixed_json <- if (length(fixed_values) == 0) {
    "null"
  } else {
    paste0(
      "{",
      paste(
        vapply(
          names(fixed_values),
          function(name) sprintf('"%s": %s', name, num(fixed_values[[name]])),
          character(1)
        ),
        collapse = ", "
      ),
      "}"
    )
  }
  bounds_json <- if (length(bounds) == 0) {
    "null"
  } else {
    paste0(
      "{",
      paste(
        vapply(
          names(bounds),
          function(name) sprintf('"%s": {"lower": %s, "upper": %s}', name, num(bounds[[name]][1]), num(bounds[[name]][2])),
          character(1)
        ),
        collapse = ", "
      ),
      "}"
    )
  }
  initial_json <- if (is.null(initial_values)) {
    "null"
  } else {
    paste0(
      "{",
      paste(
        vapply(
          names(initial_values),
          function(name) sprintf('"%s": %s', name, num(initial_values[[name]])),
          character(1)
        ),
        collapse = ", "
      ),
      "}"
    )
  }
  custom_json <- if (is.null(custom_equation)) {
    "null"
  } else {
    sprintf(
      '{"expression": "%s", "parameters": [%s]}',
      custom_equation$expression,
      paste(sprintf('"%s"', custom_equation$parameters), collapse = ", ")
    )
  }
  sprintf(
    paste0(
      '  {\n',
      '    "id": "%s",\n',
      '    "input": "%s",\n',
      '    "params": {"equation": "%s", "parameter": "%s", "fixed_values": %s, "bounds": %s, "custom_equation": %s, "initial_values": %s, "confidence_level": %s, "alpha": %s},\n',
      '    "x_column_index": 0,\n',
      '    "x_column_title": "%s",\n',
      '    "datasets": [\n',
      '      {"column_index": 1, "title": "%s", "n_pairs": %d, "missing_pairs": %d, "non_numeric_pairs": %d, "estimate": %s, "standard_error": %s, "df": %d},\n',
      '      {"column_index": 2, "title": "%s", "n_pairs": %d, "missing_pairs": %d, "non_numeric_pairs": %d, "estimate": %s, "standard_error": %s, "df": %d}\n',
      '    ],\n',
      '    "comparison": {"available": true, "difference": %s, "standard_error_difference": %s, "t": %s, "df": %d, "p_value": %s, "ci_lower": %s, "ci_upper": %s}\n',
      '  }'
    ),
    id, input_name, equation, parameter, fixed_json, bounds_json, custom_json, initial_json,
    num(confidence_level), num(alpha), input$titles[1],
    input$titles[2], sum(is.finite(input$x) & is.finite(y1)), as.integer(input$missing[1]), as.integer(input$non_numeric[1]),
    num(est_a), num(se_a), df_a,
    input$titles[3], sum(is.finite(input$x) & is.finite(y2)), as.integer(input$missing[2]), as.integer(input$non_numeric[2]),
    num(est_b), num(se_b), df_b,
    num(difference), num(se_diff), num(t_value), df, num(p_value), num(ci_lower), num(ci_upper)
  )
}

cases <- c(
  run_case("linear-slope", "input_linear.csv", "linear", "Slope", list(), list()),
  run_case("linear-intercept-90", "input_linear.csv", "linear", "Intercept", list(), list(), confidence_level = 0.90),
  run_case("decay-rate-missing", "input_decay.csv", "one_phase_decay", "k", list(), list()),
  run_case("decay-rate-fixed-plateau", "input_decay.csv", "one_phase_decay", "k", list(Plateau = 5), list()),
  run_case(
    "custom-linear-slope", "input_linear.csv", "custom", "b", list(), list(),
    custom_equation = list(expression = "a + b * X", parameters = c("a", "b")),
    initial_values = c(a = 2, b = 1)
  ),
  run_case(
    "custom-decay-fixed-bounds", "input_decay.csv", "custom", "k",
    list(Plateau = 5), list(k = c(lower = 0.05, upper = 5)),
    custom_equation = list(
      expression = "Plateau + Span * exp(-k * X)",
      parameters = c("Plateau", "Span", "k")
    ),
    initial_values = c(Span = 8, k = 0.5)
  )
)

output <- paste0('{\n  "cases": [\n', paste(cases, collapse = ",\n"), "\n  ]\n}\n")
writeLines(output, out_path)
cat("wrote", out_path, "\n")
