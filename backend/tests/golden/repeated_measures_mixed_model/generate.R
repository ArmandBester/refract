# Generate golden expected values for the random-intercept mixed model.
# Run from the repository root:
#   Rscript backend/tests/golden/repeated_measures_mixed_model/generate.R
library(nlme)

input_path <- "backend/tests/golden/repeated_measures_mixed_model/input.csv"
rows <- read.csv(input_path, check.names = FALSE)
subjects <- seq_len(nrow(rows))
conditions <- colnames(rows)
long <- data.frame(
  subject = factor(rep(subjects, each = ncol(rows))),
  condition = factor(rep(conditions, times = nrow(rows))),
  y = as.vector(t(as.matrix(rows)))
)
long$y[is.nan(long$y)] <- NA

m0 <- lme(y ~ 1, random = ~ 1 | subject, data = long, method = "ML", na.action = na.omit)
m1 <- lme(y ~ condition, random = ~ 1 | subject, data = long, method = "ML", na.action = na.omit)
a <- anova(m0, m1)
vc <- VarCorr(m1)

subject_var <- as.numeric(vc["(Intercept)", "Variance"])
residual_var <- as.numeric(vc["Residual", "Variance"])
obs <- sum(!is.na(long$y))
miss <- sum(is.na(long$y))
subj_obs <- length(unique(long$subject[!is.na(long$y)]))
k <- length(conditions)
lrt <- as.numeric(a$`L.Ratio`[2])
pval <- as.numeric(a$`p-value`[2])

json <- sprintf(
'{
  "cases": [
    {
      "name": "all_conditions",
      "params": {"alpha": 0.05},
      "expected_kind": "grouped",
      "input_columns": [%s],
      "groups": [%s],
      "rows": {
        "total_rows": %d,
        "subjects": %d,
        "conditions": %d,
        "observations": %d,
        "missing_cells": %d,
        "non_numeric_cells": 0
      },
      "variance": {
        "subject": %.17g,
        "residual": %.17g
      },
      "likelihood_ratio": {
        "statistic": %.17g,
        "df": %d,
        "p_value": %.17g
      }
    }
  ]
}',
  paste(vapply(seq_along(conditions), function(i) {
    sprintf('{"source_index": %d, "title": "%s", "group": "%s"}', i - 1L, conditions[i], conditions[i])
  }, character(1)), collapse = ","),
  paste(vapply(seq_along(conditions), function(i) {
    sprintf('{"group_index": %d, "title": "%s", "column_index": %d}', i - 1L, conditions[i], i - 1L)
  }, character(1)), collapse = ","),
  nrow(rows), subj_obs, k, obs, miss, subject_var, residual_var, lrt, k - 1L, pval
)

writeLines(json, "backend/tests/golden/repeated_measures_mixed_model/expected.json")
cat("wrote expected.json\n")
EOF
Rscript backend/tests/golden/repeated_measures_mixed_model/generate.R