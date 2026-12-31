#!/usr/bin/env Rscript

input_path <- "backend/tests/golden/bubble_trend_weighted_per_category/input.csv"
out_path <- "backend/tests/golden/bubble_trend_weighted_per_category/expected.json"

rows <- read.csv(input_path)
confidence_level <- 0.95

json_num <- function(v) sprintf("%.17g", v)
json_array <- function(v) paste0("[", paste(vapply(v, json_num, ""), collapse = ","), "]")
json_bool <- function(v) if (isTRUE(v)) "true" else "false"

trend_jsons <- c()
for (g in unique(rows$Group)) {
  sub <- rows[rows$Group == g, ]
  x <- as.numeric(sub[[1]])
  y <- as.numeric(sub[[2]])
  w <- as.numeric(sub[[3]])
  ok <- is.finite(x) & is.finite(y) & is.finite(w) & w > 0
  x <- x[ok]; y <- y[ok]; w <- w[ok]
  n <- length(x)

  fit <- lm(y ~ x, weights = w)
  s <- summary(fit)
  coef <- coef(s)
  slope <- unname(coef["x", "Estimate"])
  intercept <- unname(coef["(Intercept)", "Estimate"])
  slope_se <- unname(coef["x", "Std. Error"])
  intercept_se <- unname(coef["(Intercept)", "Std. Error"])
  slope_p <- unname(coef["x", "Pr(>|t|)"])
  r2 <- unname(s$r.squared)

  ci <- confint(fit, level = confidence_level)
  slope_ci <- ci["x", ]
  intercept_ci <- ci["(Intercept)", ]

  residuals_values <- y - (slope * x + intercept)
  residual_sum_of_squares <- sum(w * residuals_values ^ 2)
  residual_degrees_of_freedom <- n - 2L
  if (residual_degrees_of_freedom >= 1L) {
    residual_standard_error <- sqrt(residual_sum_of_squares / residual_degrees_of_freedom)
  } else {
    residual_standard_error <- NA
  }

  weight_sum <- sum(w)
  mean_x <- sum(w * x) / weight_sum
  sxx <- sum(w * (x - mean_x) ^ 2)
  degrees_of_freedom <- n - 2L
  sse <- residual_sum_of_squares
  mse <- sse / degrees_of_freedom
  t_critical <- qt((1.0 + confidence_level) / 2.0, degrees_of_freedom)

  steps <- 99L
  x_min <- min(x)
  x_max <- max(x)
  grid <- x_min + (x_max - x_min) * (0:steps) / steps

  points_x <- c()
  for (value in grid) {
    fitted <- slope * value + intercept
    if (is.finite(fitted)) {
      points_x <- c(points_x, value)
    }
  }

  upper <- c(); lower <- c(); band_xs <- c()
  for (value in points_x) {
    fitted <- slope * value + intercept
    se_mean <- sqrt(mse * (1.0 / weight_sum + (value - mean_x) ^ 2 / sxx))
    if (!is.finite(se_mean)) { band_xs <- c(); break }
    margin <- t_critical * se_mean
    upper <- c(upper, fitted + margin)
    lower <- c(lower, fitted - margin)
    band_xs <- c(band_xs, value)
  }
  confidence_band_x <- c(); confidence_band_y <- c()
  if (length(band_xs) == length(points_x)) {
    confidence_band_x <- c(band_xs, rev(band_xs))
    confidence_band_y <- c(upper, rev(lower))
  }

  p_upper <- c(); p_lower <- c(); p_band_xs <- c()
  for (value in points_x) {
    fitted <- slope * value + intercept
    se_pred <- sqrt(mse * (1.0 + 1.0 / weight_sum + (value - mean_x) ^ 2 / sxx))
    if (!is.finite(se_pred)) { p_band_xs <- c(); break }
    margin <- t_critical * se_pred
    p_upper <- c(p_upper, fitted + margin)
    p_lower <- c(p_lower, fitted - margin)
    p_band_xs <- c(p_band_xs, value)
  }
  prediction_band_x <- c(); prediction_band_y <- c()
  if (length(p_band_xs) == length(points_x)) {
    prediction_band_x <- c(p_band_xs, rev(p_band_xs))
    prediction_band_y <- c(p_upper, rev(p_lower))
  }

  cooks_threshold <- qf(0.5, 2, residual_degrees_of_freedom)
  std_flags <- abs(rstandard(fit)) > 2
  cook_flags <- unname(influence.measures(fit)$is.inf[, "cook.d"])
hat_flags <- unname(influence.measures(fit)$is.inf[, "hat"])

  influence_points <- paste(
    vapply(seq_along(x), function(i) {
      sprintf(
        '{"standardized_residual": %.17g, "leverage": %.17g, "cooks_distance": %.17g, "standardized_residual_flagged": %s, "cooks_distance_flagged": %s}',
        rstandard(fit)[i], hatvalues(fit)[i], cooks.distance(fit)[i],
        tolower(as.character(std_flags[i])), tolower(as.character(cook_flags[i]))
      )
    }, ""),
    collapse = ", "
  )
  influence_json <- sprintf(
    '{"available": true, "standardized_residual_threshold": 2, "cooks_distance_threshold": %.17g, "points": [%s]}',
    cooks_threshold, influence_points
  )

  trend_body <- paste0(
    '{\n',
    '    "label": "', g, '",\n',
    '    "confidence_level": ', json_num(confidence_level), ',\n',
    '    "slope": ', json_num(slope), ',\n',
    '    "intercept": ', json_num(intercept), ',\n',
    '    "r_squared": ', json_num(r2), ',\n',
    '    "p_value": ', json_num(slope_p), ',\n',
    '    "slope_stderr": ', json_num(slope_se), ',\n',
    '    "intercept_stderr": ', json_num(intercept_se), ',\n',
    '    "slope_ci_lower": ', json_num(as.numeric(slope_ci[1])), ',\n',
    '    "slope_ci_upper": ', json_num(as.numeric(slope_ci[2])), ',\n',
    '    "intercept_ci_lower": ', json_num(as.numeric(intercept_ci[1])), ',\n',
    '    "intercept_ci_upper": ', json_num(as.numeric(intercept_ci[2])), ',\n',
    '    "point_count": ', n, ',\n',
    '    "residual_sum_of_squares": ', json_num(residual_sum_of_squares), ',\n',
    '    "residual_standard_error": ', json_num(residual_standard_error), ',\n',
    '    "residual_degrees_of_freedom": ', residual_degrees_of_freedom, ',\n',
    '    "influence": ', influence_json, ',\n',
    '    "confidence_band": {\n',
    '      "x": ', json_array(confidence_band_x), ',\n',
    '      "y": ', json_array(confidence_band_y), '\n',
    '    },\n',
    '    "prediction_band": {\n',
    '      "x": ', json_array(prediction_band_x), ',\n',
    '      "y": ', json_array(prediction_band_y), '\n',
    '    }\n',
    '  }'
  )
  trend_jsons <- c(trend_jsons, trend_body)
}

body <- paste0(
  '{\n',
  '  "confidence_level": ', json_num(confidence_level), ',\n',
  '  "trends": [\n',
  paste(trend_jsons, collapse = ",\n"),
  '\n  ]\n',
  '}\n'
)

writeLines(body, out_path)
cat("wrote", out_path, "\n")