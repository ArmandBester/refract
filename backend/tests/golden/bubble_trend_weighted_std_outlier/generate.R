#!/usr/bin/env Rscript

input_path <- "backend/tests/golden/bubble_trend_weighted_std_outlier/input.csv"
out_path <- "backend/tests/golden/bubble_trend_weighted_std_outlier/expected.json"

rows <- read.csv(input_path)
x <- as.numeric(rows[[1]])
y <- as.numeric(rows[[2]])
w <- as.numeric(rows[[3]])
ok <- is.finite(x) & is.finite(y) & is.finite(w) & w > 0
x <- x[ok]
y <- y[ok]
w <- w[ok]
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

ci <- confint(fit, level = 0.95)
slope_ci <- ci["x", ]
intercept_ci <- ci["(Intercept)", ]

confidence_level <- 0.95

# Residual diagnostics for the weighted fit.
residuals_values <- y - (slope * x + intercept)
residual_sum_of_squares <- sum(w * residuals_values ^ 2)
residual_degrees_of_freedom <- n - 2L
if (residual_degrees_of_freedom >= 1L) {
  residual_standard_error <- sqrt(residual_sum_of_squares / residual_degrees_of_freedom)
} else {
  residual_standard_error <- NA
}

# Weighted band inputs.
steps <- 99L
x_min <- min(x)
x_max <- max(x)
grid <- x_min + (x_max - x_min) * (0:steps) / steps
weight_sum <- sum(w)
mean_x <- sum(w * x) / weight_sum
sxx <- sum(w * (x - mean_x) ^ 2)
degrees_of_freedom <- n - 2L
sse <- residual_sum_of_squares
mse <- sse / degrees_of_freedom
t_critical <- qt((1.0 + confidence_level) / 2.0, degrees_of_freedom)

points_x <- c()
for (value in grid) {
  fitted <- slope * value + intercept
  if (is.finite(fitted)) {
    points_x <- c(points_x, value)
  }
}

# Confidence band for the weighted mean response.
upper <- c()
lower <- c()
band_xs <- c()
for (value in points_x) {
  fitted <- slope * value + intercept
  se_mean <- sqrt(mse * (1.0 / weight_sum + (value - mean_x) ^ 2 / sxx))
  if (!is.finite(se_mean)) {
    band_xs <- c()
    break
  }
  margin <- t_critical * se_mean
  upper <- c(upper, fitted + margin)
  lower <- c(lower, fitted - margin)
  band_xs <- c(band_xs, value)
}

confidence_band_x <- c()
confidence_band_y <- c()
if (length(band_xs) == length(points_x)) {
  confidence_band_x <- c(band_xs, rev(band_xs))
  confidence_band_y <- c(upper, rev(lower))
}

# Prediction band for new observations.
p_upper <- c()
p_lower <- c()
p_band_xs <- c()
for (value in points_x) {
  fitted <- slope * value + intercept
  se_pred <- sqrt(mse * (1.0 + 1.0 / weight_sum + (value - mean_x) ^ 2 / sxx))
  if (!is.finite(se_pred)) {
    p_band_xs <- c()
    break
  }
  margin <- t_critical * se_pred
  p_upper <- c(p_upper, fitted + margin)
  p_lower <- c(p_lower, fitted - margin)
  p_band_xs <- c(p_band_xs, value)
}

prediction_band_x <- c()
prediction_band_y <- c()
if (length(p_band_xs) == length(points_x)) {
  prediction_band_x <- c(p_band_xs, rev(p_band_xs))
  prediction_band_y <- c(p_upper, rev(p_lower))
}

# Outlier and influence diagnostics for the weighted fit.
cooks_threshold <- qf(0.5, 2, residual_degrees_of_freedom)
std_flags <- abs(rstandard(fit)) > 2
cook_flags <- unname(influence.measures(fit)$is.inf[, "cook.d"])
hat_flags <- unname(influence.measures(fit)$is.inf[, "hat"])
influence_json <- sprintf(
  '{\n    "available": true,\n    "standardized_residual_threshold": 2,\n    "cooks_distance_threshold": %.17g,\n    "leverage_threshold": %.17g,\n    "points": [%s]\n  }',
  cooks_threshold,
  3 * 2 / n,
  paste(
    sprintf(
      '{\"standardized_residual\": %.17g, \"leverage\": %.17g, \"cooks_distance\": %.17g, \"standardized_residual_flagged\": %s, \"cooks_distance_flagged\": %s, \"leverage_flagged\": %s}',
      rstandard(fit), hatvalues(fit), cooks.distance(fit),
      tolower(as.character(std_flags)), tolower(as.character(cook_flags)), tolower(as.character(hat_flags))
    ),
    collapse = ", "
  )
)

json_num <- function(v) sprintf("%.17g", v)
json_array <- function(v) paste0("[", paste(vapply(v, json_num, ""), collapse = ","), "]")

body <- paste0(
  '{\n',
  '  "confidence_level": ', json_num(confidence_level), ',\n',
  '  "slope": ', json_num(slope), ',\n',
  '  "intercept": ', json_num(intercept), ',\n',
  '  "r_squared": ', json_num(r2), ',\n',
  '  "p_value": ', json_num(slope_p), ',\n',
  '  "slope_stderr": ', json_num(slope_se), ',\n',
  '  "intercept_stderr": ', json_num(intercept_se), ',\n',
  '  "slope_ci_lower": ', json_num(as.numeric(slope_ci[1])), ',\n',
  '  "slope_ci_upper": ', json_num(as.numeric(slope_ci[2])), ',\n',
  '  "intercept_ci_lower": ', json_num(as.numeric(intercept_ci[1])), ',\n',
  '  "intercept_ci_upper": ', json_num(as.numeric(intercept_ci[2])), ',\n',
  '  "point_count": ', n, ',\n',
  '  "residual_sum_of_squares": ', json_num(residual_sum_of_squares), ',\n',
  '  "residual_standard_error": ', json_num(residual_standard_error), ',\n',
  '  "residual_degrees_of_freedom": ', residual_degrees_of_freedom, ',\n',
  '  "influence": ', influence_json, ',\n',
  '  "confidence_band": {\n',
  '    "x": ', json_array(confidence_band_x), ',\n',
  '    "y": ', json_array(confidence_band_y), '\n',
  '  },\n',
  '  "prediction_band": {\n',
  '    "x": ', json_array(prediction_band_x), ',\n',
  '    "y": ', json_array(prediction_band_y), '\n',
  '  }\n',
  '}\n'
)

writeLines(body, out_path)
cat("wrote", out_path, "\n")