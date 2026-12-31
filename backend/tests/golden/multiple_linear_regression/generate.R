#!/usr/bin/env Rscript

input_path <- "backend/tests/golden/multiple_linear_regression/input.csv"
out_path <- "backend/tests/golden/multiple_linear_regression/expected.json"

rows <- read.csv(input_path, check.names = FALSE)
x_names <- c("X1", "X2")
y_names <- c("Y1", "Y2")
confidence_level <- 0.95

compute_vif <- function(data, predictors) {
  vapply(
    seq_along(predictors),
    function(index) {
      others <- predictors[-index]
      aux <- lm(
        as.formula(paste(predictors[index], "~", paste(others, collapse = " + "))),
        data = data
      )
      r2 <- summary(aux)$r.squared
      1 / (1 - r2)
    },
    numeric(1)
  )
}

json_residual_guides <- function(standardized) {
  finite_index <- which(is.finite(standardized))
  order_json <- if (length(finite_index) == 0) {
    "[]"
  } else {
    paste0(
      "[",
      paste(
        sprintf(
          '{"order": %d, "standardized_residual": %.17g}',
          finite_index, standardized[finite_index]
        ),
        collapse = ", "
      ),
      "]"
    )
  }
  qq_values <- sort(standardized[finite_index])
  qq_json <- if (length(qq_values) == 0) {
    "[]"
  } else {
    paste0(
      "[",
      paste(
        sprintf(
          '{"theoretical": %.17g, "standardized_residual": %.17g}',
          qnorm(ppoints(length(qq_values))), qq_values
        ),
        collapse = ", "
      ),
      "]"
    )
  }
  list(order = order_json, qq = qq_json)
}

flag_json <- function(values) {
  paste(tolower(as.character(values)), collapse = ", ")
}

y_entries <- character(length(y_names))
for (i in seq_along(y_names)) {
  y_name <- y_names[i]
  formula <- as.formula(paste(y_name, "~", paste(x_names, collapse = " + ")))
  fit <- lm(formula, data = rows)
  s <- summary(fit)
  coef_matrix <- coef(s)
  terms_r <- c("(Intercept)", x_names)
  terms_out <- c("Intercept", x_names)
  vif_values <- compute_vif(rows, x_names)
  ci <- confint(fit, level = confidence_level)
  coef_json <- paste(
    vapply(
      seq_along(terms_r),
      function(index) {
        term <- terms_r[index]
        vif_json <- if (index == 1) "null" else sprintf("%.17g", vif_values[index - 1])
        sprintf(
          '{"term": "%s", "estimate": %.17g, "standard_error": %.17g, "t": %.17g, "p_value": %.17g, "ci_lower": %.17g, "ci_upper": %.17g, "vif": %s}',
          terms_out[index],
          coef_matrix[term, "Estimate"],
          coef_matrix[term, "Std. Error"],
          coef_matrix[term, "t value"],
          coef_matrix[term, "Pr(>|t|)"],
          ci[term, 1],
          ci[term, 2],
          vif_json
        )
      },
      character(1)
    ),
    collapse = ", "
  )

  residuals_values <- residuals(fit)
  sh <- shapiro.test(residuals_values)
  res_signs <- sign(residuals_values)
  res_signs <- res_signs[res_signs != 0]
  runs <- 1 + sum(diff(res_signs) != 0)
  n_pos <- sum(res_signs > 0)
  n_neg <- length(res_signs) - n_pos
  expected_runs <- (2 * n_pos * n_neg) / (n_pos + n_neg) + 1
  var_runs <- (2 * n_pos * n_neg * (2 * n_pos * n_neg - n_pos - n_neg)) /
    ((n_pos + n_neg)^2 * (n_pos + n_neg - 1))
  runs_z <- (runs - expected_runs) / sqrt(var_runs)
  runs_p <- 2 * pnorm(-abs(runs_z))

  f_stat <- unname(s$fstatistic[1])
  f_df1 <- unname(s$fstatistic[2])
  f_df2 <- unname(s$fstatistic[3])
  f_p <- pf(f_stat, f_df1, f_df2, lower.tail = FALSE)
  residuals_json <- paste(sprintf("%.17g", residuals_values), collapse = ", ")

  fitted_values <- fitted(fit)
  leverage_values <- hatvalues(fit)
  standardized_values <- rstandard(fit)
  cooks_values <- cooks.distance(fit)
  cooks_threshold <- qf(0.5, length(x_names) + 1, df.residual(fit))
  std_flags <- abs(standardized_values) > 2
  cook_flags <- unname(influence.measures(fit)$is.inf[, "cook.d"])
  leverage_flags <- unname(influence.measures(fit)$is.inf[, "hat"])
  leverage_threshold <- 3 * (length(x_names) + 1) / nrow(rows)
  residual_points_json <- paste(
    vapply(
      seq_len(nrow(rows)),
      function(index) {
        std <- standardized_values[index]
        std_json <- if (is.na(std)) "null" else sprintf("%.17g", std)
        cooks <- cooks_values[index]
        cooks_json <- if (is.na(cooks)) "null" else sprintf("%.17g", cooks)
        sprintf(
          '{"fitted": %.17g, "leverage": %.17g, "residual": %.17g, "standardized_residual": %s, "cooks_distance": %s, "standardized_residual_flagged": %s, "cooks_distance_flagged": %s, "leverage_flagged": %s}',
          fitted_values[index], leverage_values[index], residuals_values[index],
          std_json, cooks_json,
          tolower(as.character(std_flags[index])),
          tolower(as.character(cook_flags[index])),
          tolower(as.character(leverage_flags[index]))
        )
      },
      character(1)
    ),
    collapse = ", "
  )
  residual_guides <- json_residual_guides(standardized_values)
  influence_json <- sprintf(
    '{
          "available": true,
          "standardized_residual_threshold": 2,
          "cooks_distance_threshold": %.17g,
          "leverage_threshold": %.17g
        }',
    cooks_threshold,
    leverage_threshold
  )

  outlier_rows <- rows
  outlier_rows[[y_name]][1] <- outlier_rows[[y_name]][1] + 5
  outlier_fit <- lm(formula, data = outlier_rows)
  outlier_flags_json <- sprintf(
    '{"standardized_residual_flagged": [%s], "cooks_distance_flagged": [%s], "leverage_flagged": [%s]}',
    flag_json(abs(rstandard(outlier_fit)) > 2),
    flag_json(unname(influence.measures(outlier_fit)$is.inf[, "cook.d"])),
    flag_json(unname(influence.measures(outlier_fit)$is.inf[, "hat"]))
  )

  y_entries[i] <- sprintf(
    '{
        "column_index": %d,
        "title": "%s",
        "n_rows": %d,
        "missing_rows": 0,
        "non_numeric_rows": 0,
        "regression": {
          "available": true,
          "n": %d,
          "predictor_count": %d,
          "residual_degrees_of_freedom": %d,
          "r_squared": %.17g,
          "adjusted_r_squared": %.17g,
          "residual_standard_error": %.17g,
          "f_statistic": %.17g,
          "f_p_value": %.17g,
          "vif_threshold": 5,
          "coefficients": [%s]
        },
        "diagnostics": {
          "shapiro_wilk_statistic": %.17g,
          "shapiro_wilk_p_value": %.17g,
          "runs": %d,
          "expected_runs": %.17g,
          "runs_z": %.17g,
          "runs_p_value": %.17g,
          "residuals": [%s]
        },
        "residual_points": [%s],
        "residual_order": %s,
        "normal_qq": %s,
        "influence": %s,
        "influence_outlier_example": %s
      }',
    i + 1, y_name, nrow(rows), nrow(rows), length(x_names),
    as.integer(f_df2),
    unname(s$r.squared), unname(s$adj.r.squared), unname(s$sigma),
    f_stat, f_p,
    coef_json,
    as.numeric(sh$statistic), as.numeric(sh$p.value),
    as.integer(runs), expected_runs, runs_z, runs_p,
    residuals_json,
    residual_points_json,
    residual_guides$order,
    residual_guides$qq,
    influence_json,
    outlier_flags_json
  )
}

case_json <- sprintf(
  '{
  "cases": [
    {
      "params": {"confidence_level": %g, "alpha": 0.05},
      "x_column_indices": [0, 1],
      "x_column_titles": ["X1", "X2"],
      "y_results": [
        %s
      ]
    }
  ]
}',
  confidence_level,
  paste(y_entries, collapse = ",\n        ")
)

writeLines(case_json, out_path)
cat("wrote", out_path, "\n")
