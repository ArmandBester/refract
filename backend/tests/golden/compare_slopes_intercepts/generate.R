#!/usr/bin/env Rscript

# Golden reference for comparing slopes and intercepts of two lines.
# Uses base R lm() and anova() extra sum-of-squares F tests.

input_path <- "backend/tests/golden/compare_slopes_intercepts/input.csv"
out_path <- "backend/tests/golden/compare_slopes_intercepts/expected.json"

rows <- read.csv(input_path)
x <- as.numeric(rows[[1]])
y1 <- suppressWarnings(as.numeric(rows[[2]]))
y2 <- suppressWarnings(as.numeric(rows[[3]]))

num <- function(value) sprintf("%.17g", value)

line_json <- function(title, y, column_index) {
  ok <- is.finite(x) & is.finite(y)
  fit <- lm(y[ok] ~ x[ok])
  coef <- coef(fit)
  sprintf(
    paste0(
      '{\n',
      '        "column_index": %d,\n',
      '        "title": "%s",\n',
      '        "n_pairs": %d,\n',
      '        "missing_pairs": %d,\n',
      '        "non_numeric_pairs": %d,\n',
      '        "slope": %s,\n',
      '        "intercept": %s,\n',
      '        "residual_degrees_of_freedom": %d\n',
      '      }'
    ),
    column_index, title,
    sum(ok),
    sum(is.na(rows[[column_index + 1]]) | trimws(rows[[column_index + 1]]) == ""),
    sum(!is.na(rows[[column_index + 1]]) &
      trimws(rows[[column_index + 1]]) != "" &
      !is.finite(suppressWarnings(as.numeric(rows[[column_index + 1]])))),
    num(unname(coef[2])), num(unname(coef[1])), as.integer(df.residual(fit))
  )
}

make_group_data <- function(y1, y2) {
  ok1 <- is.finite(x) & is.finite(y1)
  ok2 <- is.finite(x) & is.finite(y2)
  data.frame(
    y = c(y1[ok1], y2[ok2]),
    x = c(x[ok1], x[ok2]),
    group = factor(c(rep("Y1", sum(ok1)), rep("Y2", sum(ok2))), levels = c("Y1", "Y2"))
  )
}

d <- make_group_data(y1, y2)
separate <- lm(y ~ x * group, data = d)
parallel <- lm(y ~ x + group, data = d)
common <- lm(y ~ x, data = d)

slope_anova <- anova(parallel, separate)
intercept_anova <- anova(common, parallel)

parallel_coef <- coef(parallel)
separate_coef <- coef(separate)

slope_test_json <- sprintf(
  paste0(
    '{\n',
    '      "available": true,\n',
    '      "f_statistic": %s,\n',
    '      "df1": %d,\n',
    '      "df2": %d,\n',
    '      "p_value": %s,\n',
    '      "full_residual_sum_of_squares": %s,\n',
    '      "reduced_residual_sum_of_squares": %s\n',
    '    }'
  ),
  num(unname(slope_anova$F[2])),
  as.integer(slope_anova$Df[2]),
  as.integer(slope_anova$Res.Df[2]),
  num(unname(slope_anova$`Pr(>F)`[2])),
  num(unname(slope_anova$RSS[2])),
  num(unname(slope_anova$RSS[1]))
)

intercept_test_json <- sprintf(
  paste0(
    '{\n',
    '      "available": true,\n',
    '      "f_statistic": %s,\n',
    '      "df1": %d,\n',
    '      "df2": %d,\n',
    '      "p_value": %s,\n',
    '      "full_residual_sum_of_squares": %s,\n',
    '      "reduced_residual_sum_of_squares": %s\n',
    '    }'
  ),
  num(unname(intercept_anova$F[2])),
  as.integer(intercept_anova$Df[2]),
  as.integer(intercept_anova$Res.Df[2]),
  num(unname(intercept_anova$`Pr(>F)`[2])),
  num(unname(intercept_anova$RSS[2])),
  num(unname(intercept_anova$RSS[1]))
)

parallel_intercepts_json <- sprintf(
  '[\n        {"title": "Y1", "intercept": %s},\n        {"title": "Y2", "intercept": %s}\n      ]',
  num(unname(parallel_coef[1])),
  num(unname(parallel_coef[1] + parallel_coef[3]))
)

output <- sprintf(
  paste0(
    '{\n',
    '  "cases": [\n',
    '    {\n',
    '      "params": {"alpha": 0.05},\n',
    '      "x_column_index": 0,\n',
    '      "x_column_title": "X",\n',
    '      "lines": [\n',
    '      %s,\n',
    '      %s\n',
    '      ],\n',
    '      "parallel_fit": {\n',
    '        "available": true,\n',
    '        "common_slope": %s,\n',
    '        "intercepts": %s\n',
    '      },\n',
    '      "slope_test": %s,\n',
    '      "intercept_test": %s\n',
    '    }\n',
    '  ]\n',
    '}\n'
  ),
  line_json("Y1", y1, 1),
  line_json("Y2", y2, 2),
  num(unname(parallel_coef[2])),
  parallel_intercepts_json,
  slope_test_json,
  intercept_test_json
)

writeLines(output, out_path)
cat("wrote", out_path, "\n")
