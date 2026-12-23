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

# Estimated marginal means and pairwise contrasts from fixed effects and vcov.
b <- fixef(m1)
V <- vcov(m1)
df <- obs - subj_obs - k + 1
A <- diag(k)
A[2:k, 1] <- 1
emm <- as.numeric(A %*% b)
C <- A %*% V %*% t(A)
ses <- sqrt(diag(C))
t_emm <- emm / ses
p_emm <- 2 * pt(-abs(t_emm), df)

emm_json <- paste(vapply(seq_len(k), function(i) {
  sprintf(
    '{"term": "%s", "estimate": %.17g, "standard_error": %.17g, "df": %.17g, "statistic": %.17g, "p_value": %.17g}',
    conditions[i], emm[i], ses[i], df, t_emm[i], p_emm[i]
  )
}, character(1)), collapse = ", ")

pairs <- list()
pv <- numeric(0)
idx <- 1
for (i in 1:(k - 1)) {
  for (j in (i + 1):k) {
    d <- emm[j] - emm[i]
    se <- sqrt(C[i, i] + C[j, j] - 2 * C[i, j])
    t <- d / se
    p <- 2 * pt(-abs(t), df)
    pairs[[idx]] <- list(i = i, j = j, d = d, se = se, t = t, p = p)
    pv <- c(pv, p)
    idx <- idx + 1
  }
}
padj <- p.adjust(pv, method = "holm")
crit <- qt(1 - 0.05 / 2, df)
contrasts_json <- paste(vapply(seq_along(pairs), function(n) {
  r <- pairs[[n]]
  margin <- crit * r$se
  sprintf(
    '{"group_a": "%s", "group_b": "%s", "estimate": %.17g, "standard_error": %.17g, "df": %.17g, "statistic": %.17g, "p_value": %.17g, "p_adjusted": %.17g, "ci_lower": %.17g, "ci_upper": %.17g, "rejected": %s}',
    conditions[r$i], conditions[r$j], r$d, r$se, df, r$t, r$p, padj[n],
    r$d - margin, r$d + margin,
    ifelse(padj[n] < 0.05, "true", "false")
  )
}, character(1)), collapse = ", ")

json <- sprintf(
'{
  "cases": [
    {
      "name": "all_conditions",
      "params": {"alpha": 0.05, "adjustment": "holm"},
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
      },
      "fixed_effects": [%s],
      "contrasts": [%s]
    }
  ]
}',
  paste(vapply(seq_along(conditions), function(i) {
    sprintf('{"source_index": %d, "title": "%s", "group": "%s"}', i - 1L, conditions[i], conditions[i])
  }, character(1)), collapse = ", "),
  paste(vapply(seq_along(conditions), function(i) {
    sprintf('{"group_index": %d, "title": "%s", "column_index": %d}', i - 1L, conditions[i], i - 1L)
  }, character(1)), collapse = ", "),
  nrow(rows), subj_obs, k, obs, miss, subject_var, residual_var, lrt, k - 1L, pval,
  emm_json, contrasts_json
)

writeLines(json, "backend/tests/golden/repeated_measures_mixed_model/expected.json")
cat("wrote expected.json\n")
