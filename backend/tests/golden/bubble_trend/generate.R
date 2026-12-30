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

expected <- sprintf(
  '{\n  "confidence_level": %.17g,\n  "slope": %.17g,\n  "intercept": %.17g,\n  "r_squared": %.17g,\n  "p_value": %.17g,\n  "slope_stderr": %.17g,\n  "intercept_stderr": %.17g,\n  "slope_ci_lower": %.17g,\n  "slope_ci_upper": %.17g,\n  "intercept_ci_lower": %.17g,\n  "intercept_ci_upper": %.17g,\n  "point_count": %d\n}',
  confidence_level, slope, intercept, r2, slope_p, slope_se, intercept_se,
  as.numeric(slope_ci[1]), as.numeric(slope_ci[2]),
  as.numeric(intercept_ci[1]), as.numeric(intercept_ci[2]), n
)

writeLines(expected, out_path)
cat("wrote", out_path, "\n")