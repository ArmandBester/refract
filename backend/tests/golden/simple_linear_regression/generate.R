#!/usr/bin/env Rscript

input_path <- "backend/tests/golden/simple_linear_regression/input.csv"
out_path <- "backend/tests/golden/simple_linear_regression/expected.json"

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
slope_se <- unname(coef["x", "Std. Error"])
intercept_se <- unname(coef["(Intercept)", "Std. Error"])
slope_t <- unname(coef["x", "t value"])
slope_p <- unname(coef["x", "Pr(>|t|)"])
intercept_t <- unname(coef["(Intercept)", "t value"])
intercept_p <- unname(coef["(Intercept)", "Pr(>|t|)"])
r2 <- unname(s$r.squared)
adj_r2 <- unname(s$adj.r.squared)
rse <- unname(s$sigma)
f_stat <- unname(s$fstatistic[1])
f_df1 <- unname(s$fstatistic[2])
f_df2 <- unname(s$fstatistic[3])
f_p <- pf(f_stat, f_df1, f_df2, lower.tail = FALSE)
ci <- confint(fit, level = 0.95)
slope_ci <- ci["x", ]
intercept_ci <- ci["(Intercept)", ]

pearson <- cor.test(x, y, method = "pearson")
spearman <- cor.test(x, y, method = "spearman")

# Shapiro-Wilk on residuals.
sh <- shapiro.test(residuals(fit))

# Sign-based runs test (Wald-Wolfowitz) computed in base R.
res <- residuals(fit)
res_signs <- sign(res)
res_signs <- res_signs[res_signs != 0]
runs <- 1 + sum(diff(res_signs) != 0)
n_pos <- sum(res_signs > 0)
n_neg <- length(res_signs) - n_pos
expected_runs <- (2 * n_pos * n_neg) / (n_pos + n_neg) + 1
var_runs <- (2 * n_pos * n_neg * (2 * n_pos * n_neg - n_pos - n_neg)) /
  ((n_pos + n_neg)^2 * (n_pos + n_neg - 1))
runs_z <- (runs - expected_runs) / sqrt(var_runs)
runs_p <- 2 * pnorm(-abs(runs_z))

# Fitted line, confidence band, and prediction band on the graph X grid.
band_x <- seq(min(x), max(x), length.out = 100)
band_ci <- predict(fit, newdata = data.frame(x = band_x), interval = "confidence", level = 0.95)
band_pi <- predict(fit, newdata = data.frame(x = band_x), interval = "prediction", level = 0.95)
band_json <- sprintf(
  '{
      "confidence_level": 0.95,
      "grid_size": 100,
      "x": [%s],
      "fitted": [%s],
      "confidence_lower": [%s],
      "confidence_upper": [%s],
      "prediction_lower": [%s],
      "prediction_upper": [%s]
    }',
  paste(sprintf("%.17g", band_x), collapse = ", "),
  paste(sprintf("%.17g", band_ci[, "fit"]), collapse = ", "),
  paste(sprintf("%.17g", band_ci[, "lwr"]), collapse = ", "),
  paste(sprintf("%.17g", band_ci[, "upr"]), collapse = ", "),
  paste(sprintf("%.17g", band_pi[, "lwr"]), collapse = ", "),
  paste(sprintf("%.17g", band_pi[, "upr"]), collapse = ", ")
)

residuals_json <- paste(sprintf("%.17g", residuals(fit)), collapse = ", ")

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

# Residual points for the result residual plot, matching rstandard(fit).
residual_points_json <- paste(
  vapply(
    seq_along(x),
    function(i) {
      std <- rstandard(fit)[i]
      std_json <- if (is.na(std)) "null" else sprintf("%.17g", std)
      sprintf(
        '{"x": %.17g, "fitted": %.17g, "residual": %.17g, "standardized_residual": %s}',
        x[i], fitted(fit)[i], residuals(fit)[i], std_json
      )
    },
    character(1)
  ),
  collapse = ", "
)
residual_guides <- json_residual_guides(rstandard(fit))

# Outlier and influence diagnostics.
# Cook's distance threshold from base R influence.measures (k = 2 coefficients).
cooks_threshold <- qf(0.5, 2, n - 2)
leverage_threshold <- 3 * 2 / n
std_flags <- abs(rstandard(fit)) > 2
cook_flags <- unname(influence.measures(fit)$is.inf[, "cook.d"])
leverage_flags <- unname(influence.measures(fit)$is.inf[, "hat"])
influence_json <- sprintf(
  '{
          "available": true,
          "standardized_residual_threshold": 2,
          "cooks_distance_threshold": %.17g,
          "leverage_threshold": %.17g,
          "points": [%s]
        }',
  cooks_threshold,
  leverage_threshold,
  paste(
    sprintf(
      '{"standardized_residual": %.17g, "leverage": %.17g, "cooks_distance": %.17g, "standardized_residual_flagged": %s, "cooks_distance_flagged": %s, "leverage_flagged": %s}',
      rstandard(fit), hatvalues(fit), cooks.distance(fit),
      tolower(as.character(std_flags)), tolower(as.character(cook_flags)),
      tolower(as.character(leverage_flags))
    ),
    collapse = ", "
  )
)

# Threshold flags on an outlier example: same X values, first Y raised by 5.
outlier_y <- y
outlier_y[1] <- outlier_y[1] + 5
outlier_fit <- lm(outlier_y ~ x)
outlier_measures <- influence.measures(outlier_fit)
outlier_flags_json <- sprintf(
  '{
          "standardized_residual_flagged": [%s],
          "cooks_distance_flagged": [%s],
          "leverage_flagged": [%s]
        }',
  paste(tolower(as.character(abs(rstandard(outlier_fit)) > 2)), collapse = ", "),
  paste(
    tolower(as.character(unname(outlier_measures$is.inf[, "cook.d"]))),
    collapse = ", "
  ),
  paste(
    tolower(as.character(unname(outlier_measures$is.inf[, "hat"]))),
    collapse = ", "
  )
)

# Lack-of-fit F test against the saturated model with one level per distinct X.
saturated <- lm(y ~ factor(x))
lof <- anova(fit, saturated)
distinct_x <- length(unique(x))
pure_error_ss <- deviance(saturated)
pure_error_df <- df.residual(saturated)
lack_of_fit_ss <- unname(lof[["Sum of Sq"]][2])
lack_of_fit_df <- unname(lof$Df[2])
pure_error_ms <- pure_error_ss / pure_error_df
lack_of_fit_ms <- lack_of_fit_ss / lack_of_fit_df
lof_f <- unname(lof$F[2])
lof_p <- unname(lof[["Pr(>F)"]][2])
lack_of_fit_json <- sprintf(
  '{
          "available": true,
          "distinct_x": %d,
          "pure_error_ss": %.17g,
          "pure_error_df": %d,
          "pure_error_mean_square": %.17g,
          "lack_of_fit_ss": %.17g,
          "lack_of_fit_df": %d,
          "lack_of_fit_mean_square": %.17g,
          "f_statistic": %.17g,
          "p_value": %.17g
        }',
  distinct_x, pure_error_ss, as.integer(pure_error_df), pure_error_ms,
  lack_of_fit_ss, as.integer(lack_of_fit_df), lack_of_fit_ms, lof_f, lof_p
)

# Prediction at one chosen X.
pred_x <- 2.5
pred_ci <- predict(fit, newdata = data.frame(x = pred_x), interval = "confidence", level = 0.95)
pred_pi <- predict(fit, newdata = data.frame(x = pred_x), interval = "prediction", level = 0.95)
prediction_json <- sprintf(
  '{
          "available": true,
          "x": %.17g,
          "fitted": %.17g,
          "confidence_lower": %.17g,
          "confidence_upper": %.17g,
          "prediction_lower": %.17g,
          "prediction_upper": %.17g
        }',
  pred_x, as.numeric(pred_ci[, "fit"]),
  as.numeric(pred_ci[, "lwr"]), as.numeric(pred_ci[, "upr"]),
  as.numeric(pred_pi[, "lwr"]), as.numeric(pred_pi[, "upr"])
)

case_json <- sprintf(
  '{
    "params": {"confidence_level": 0.95, "alpha": 0.05, "predict_x": %.17g},
    "x_column_index": 0,
    "x_column_title": "X",
    "y_results": [
      {
        "column_index": 1,
        "title": "Y",
        "n_pairs": %d,
        "missing_pairs": %d,
        "non_numeric_pairs": %d,
        "x_title": "X",
        "correlation": {
          "n": %d,
          "pearson_r": %.17g,
          "pearson_p_value": %.17g,
          "pearson_ci_lower": %.17g,
          "pearson_ci_upper": %.17g,
          "spearman_rho": %.17g,
          "spearman_p_value": %.17g
        },
        "regression": {
          "available": true,
          "n": %d,
          "slope": %.17g,
          "intercept": %.17g,
          "slope_standard_error": %.17g,
          "intercept_standard_error": %.17g,
          "slope_t": %.17g,
          "slope_p_value": %.17g,
          "intercept_t": %.17g,
          "intercept_p_value": %.17g,
          "slope_ci_lower": %.17g,
          "slope_ci_upper": %.17g,
          "intercept_ci_lower": %.17g,
          "intercept_ci_upper": %.17g,
          "r_squared": %.17g,
          "adjusted_r_squared": %.17g,
          "residual_standard_error": %.17g,
          "f_statistic": %.17g,
          "f_p_value": %.17g,
          "residual_degrees_of_freedom": %d
        },
        "lack_of_fit": %s,
        "prediction": %s,
        "diagnostics": {
          "shapiro_wilk_statistic": %.17g,
          "shapiro_wilk_p_value": %.17g,
          "runs": %d,
          "expected_runs": %.17g,
          "runs_z": %.17g,
          "runs_p_value": %.17g,
          "residuals": [%s]
        },
        "influence": %s,
        "residual_points": [%s],
        "residual_order": %s,
        "normal_qq": %s,
        "influence_outlier_example": %s
      }
    ],
    "bands": %s
  }',
  pred_x,
  n, 0, 0,
  n, as.numeric(pearson$estimate), as.numeric(pearson$p.value),
  as.numeric(pearson$conf.int[1]), as.numeric(pearson$conf.int[2]),
  as.numeric(spearman$estimate), as.numeric(spearman$p.value),
  n, slope, intercept, slope_se, intercept_se, slope_t, slope_p, intercept_t, intercept_p,
  as.numeric(slope_ci[1]), as.numeric(slope_ci[2]),
  as.numeric(intercept_ci[1]), as.numeric(intercept_ci[2]),
  r2, adj_r2, rse, f_stat, f_p, as.integer(f_df2),
  lack_of_fit_json,
  prediction_json,
  as.numeric(sh$statistic), as.numeric(sh$p.value),
  as.integer(runs), expected_runs, runs_z, runs_p, residuals_json,
  influence_json,
  residual_points_json,
  residual_guides$order,
  residual_guides$qq,
  outlier_flags_json,
  band_json
)

expected <- sprintf('{\n  "cases": [\n    %s\n  ]\n}\n', case_json)
writeLines(expected, out_path)
cat("wrote", out_path, "\n")
