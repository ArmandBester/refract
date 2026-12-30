#!/usr/bin/env Rscript

input_path <- "backend/tests/golden/bubble_trend/input.csv"
out_path <- "backend/tests/golden/bubble_trend/expected.json"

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
slope_p <- unname(coef["x", "Pr(>|t|)"])
r2 <- unname(s$r.squared)

ci <- confint(fit, level = 0.95)
slope_ci <- ci["x", ]
intercept_ci <- ci["(Intercept)", ]

confidence_level <- 0.95

# Residual diagnostics for the fit.
residual_sum_of_squares <- sum((y - (slope * x + intercept)) ^ 2)
residual_degrees_of_freedom <- n - 2L
if (residual_degrees_of_freedom >= 1L) {
  residual_standard_error <- sqrt(residual_sum_of_squares / residual_degrees_of_freedom)
} else {
  residual_standard_error <- NA
}

# Confidence band for the mean response (mirrors Python).
steps <- 99L
x_min <- min(x)
x_max <- max(x)
grid <- x_min + (x_max - x_min) * (0:steps) / steps
mean_x <- mean(x)
var_x <- sum((x - mean_x) ^ 2)
degrees_of_freedom <- n - 2L
sse <- sum((y - (slope * x + intercept)) ^ 2)
mse <- sse / degrees_of_freedom
t_critical <- qt((1.0 + confidence_level) / 2.0, degrees_of_freedom)

points_x <- c()
for (value in grid) {
  fitted <- slope * value + intercept
  if (is.finite(fitted)) {
    points_x <- c(points_x, value)
  }
}

upper <- c()
lower <- c()
band_xs <- c()
for (value in points_x) {
  fitted <- slope * value + intercept
  se_mean <- sqrt(mse * (1.0 / n + (value - mean_x) ^ 2 / var_x))
  if (!is.finite(se_mean)) {
    band_xs <- c()
    break
  }
  margin <- t_critical * se_mean
  upper <- c(upper, fitted + margin)
  lower <- c(lower, fitted - margin)
  band_xs <- c(band_xs, value)
}

band_x <- c()
band_y <- c()
if (length(band_xs) == length(points_x)) {
  band_x <- c(band_xs, rev(band_xs))
  band_y <- c(upper, rev(lower))
}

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
  '  "band": {\n',
  '    "x": ', json_array(band_x), ',\n',
  '    "y": ', json_array(band_y), '\n',
  '  }\n',
  '}\n'
)

writeLines(body, out_path)
cat("wrote", out_path, "\n")