# Generate golden expected values for the random-intercept mixed model.
# Run from the repository root:
#   Rscript backend/tests/golden/repeated_measures_mixed_model/generate.R
library(nlme)

make_case <- function(input_path, case_name, input_file) {

rows <- read.csv(input_path, check.names = FALSE)
subjects <- seq_len(nrow(rows))
conditions <- colnames(rows)
long <- data.frame(
  subject = factor(rep(subjects, each = ncol(rows))),
  condition = factor(rep(conditions, times = nrow(rows))),
  y = as.vector(t(as.matrix(rows)))
)
long$y[is.nan(long$y)] <- NA

control <- lmeControl(tolerance = 1e-12, msTol = 1e-12, msMaxIter = 1000, niterEM = 1000)
m0 <- lme(
  y ~ 1, random = ~ 1 | subject, data = long, method = "ML", na.action = na.omit,
  control = control
)
m1 <- lme(
  y ~ condition, random = ~ 1 | subject, data = long, method = "ML", na.action = na.omit,
  control = control
)
a <- anova(m0, m1)
# VarCorr rounds to 7 significant digits; use full-precision model values.
residual_var <- m1$sigma^2
subject_var <- as.numeric(getVarCov(m1)[1, 1])
obs <- sum(!is.na(long$y))
miss <- sum(is.na(long$y))
subj_obs <- length(unique(long$subject[!is.na(long$y)]))
k <- length(conditions)
lrt <- as.numeric(a$`L.Ratio`[2])
pval <- as.numeric(a$`p-value`[2])
loglik_null <- as.numeric(logLik(m0))
loglik_full <- as.numeric(logLik(m1))
aic_value <- as.numeric(AIC(m1))
bic_value <- as.numeric(BIC(m1))
subject_sd <- sqrt(subject_var)
residual_sd <- sqrt(residual_var)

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

# Residuals and per-subject influence diagnostics (marginal, population-level).
residual_var_original <- residual_var
residual_sd_original <- sqrt(residual_var_original)
residuals_json <- character()
re_values <- ranef(m1)
residual_values <- numeric()
condition_values <- character()
for (subj in seq_len(nrow(rows))) {
  vals <- as.numeric(rows[subj, ])
  obs_cond <- which(!is.na(vals))
  if (length(obs_cond) == 0) next
  re_val <- as.numeric(re_values[as.character(subj), 1])
  for (ci in obs_cond) {
    fitted_val <- emm[ci]
    resid_val <- vals[ci] - fitted_val
    cond_resid <- resid_val - re_val
    residual_values <- c(residual_values, cond_resid)
    condition_values <- c(condition_values, conditions[ci])
    std_resid <- resid_val / residual_sd_original
    cond_resid <- resid_val - re_val
    residuals_json <- c(residuals_json, sprintf(
      '{"subject": %d, "condition": "%s", "fitted": %.17g, "residual": %.17g, "standardized_residual": %.17g, "conditional_residual": %.17g}',
      subj, conditions[ci], fitted_val, resid_val, std_resid, cond_resid
    ))
  }
}
residuals_json <- paste(residuals_json, collapse = ", ")

influence_json <- character()
tau2 <- subject_var
observed_subjects <- which(vapply(seq_len(nrow(rows)), function(s) any(!is.na(rows[s, ])), logical(1)))
for (subj in observed_subjects) {
  vals <- as.numeric(rows[subj, ])
  obs_cond <- which(!is.na(vals))
  y <- vals[obs_cond]
  count <- length(obs_cond)
  # Population design matrix (intercept + condition indicators).
  X <- matrix(0, nrow = count, ncol = k)
  for (r in seq_len(count)) {
    X[r, 1] <- 1
    if (obs_cond[r] > 1) X[r, obs_cond[r]] <- 1
  }
  # Marginal covariance V_i = sigma2 * I + tau2 * J.
  Vi <- diag(count) * residual_var_original + matrix(tau2 * residual_var_original * 0 + tau2, nrow = count, ncol = count)
  # Actually tau2 is subject variance; use original subject_var.
  Vi <- diag(count) * residual_var_original + matrix(subject_var, nrow = count, ncol = count)
  Vi_inv <- solve(Vi)
  fitted_vec <- X %*% b
  r_vec <- y - fitted_vec
  score <- t(X) %*% Vi_inv %*% r_vec
  delta <- V %*% score
  gram <- solve(V)
  cook <- as.numeric(t(delta) %*% gram %*% delta) / k
  std_resids <- r_vec / residual_sd_original
  max_abs <- max(abs(std_resids))
  flagged <- cook > (4.0 / length(observed_subjects)) || max_abs > 2.0
  influence_json <- c(influence_json, sprintf(
    '{"subject": %d, "cook_distance": %.17g, "max_abs_residual": %.17g, "flagged": %s}',
    subj, cook, max_abs, ifelse(flagged, "true", "false")
  ))
}
influence_json <- paste(influence_json, collapse = ", ")

subject_random_effects_json <- character()
for (subj in rownames(re_values)) {
  subject_random_effects_json <- c(subject_random_effects_json, sprintf(
    '{"subject": %d, "random_effect": %.17g}',
    as.integer(subj), as.numeric(re_values[subj, 1])
  ))
}
subject_random_effects_json <- paste(subject_random_effects_json, collapse = ", ")

sw <- shapiro.test(residual_values)
bt <- bartlett.test(residual_values ~ factor(condition_values))
residual_normality_stat <- as.numeric(sw$statistic)
residual_normality_p <- as.numeric(sw$p.value)
residual_homogeneity_stat <- as.numeric(bt$statistic)
residual_homogeneity_df <- as.numeric(bt$parameter)
residual_homogeneity_p <- as.numeric(bt$p.value)

missing_by_subject <- as.integer(rowSums(is.na(rows)))
missing_by_condition <- as.integer(colSums(is.na(rows)))
pattern_keys <- character(0)
pattern_counts <- integer(0)
for (subj in seq_len(nrow(rows))) {
  miss_cond <- conditions[which(is.na(rows[subj, ]))]
  key <- paste(miss_cond, collapse = "\u0001")
  idx <- match(key, pattern_keys)
  if (is.na(idx)) {
    pattern_keys <- c(pattern_keys, key)
    pattern_counts <- c(pattern_counts, 1L)
  } else {
    pattern_counts[idx] <- pattern_counts[idx] + 1L
  }
}
ord <- order(-pattern_counts, pattern_keys)
missingness_patterns_json <- paste(vapply(ord, function(i) {
  miss_cond <- if (pattern_keys[i] == "") character(0) else strsplit(pattern_keys[i], "\u0001", fixed = TRUE)[[1]]
  sprintf(
    '{"missing_conditions": [%s], "subjects": %d}',
    paste(vapply(miss_cond, function(x) sprintf('"%s"', x), character(1)), collapse = ", "),
    pattern_counts[i]
  )
}, character(1)), collapse = ", ")

group_summaries_json <- paste(vapply(seq_along(conditions), function(i) {
  raw <- rows[[i]]
  missing_count <- sum(is.na(raw))
  numeric_values <- suppressWarnings(as.numeric(as.character(raw)))
  non_numeric_count <- sum(!is.na(raw) & !is.finite(numeric_values))
  x <- numeric_values[!is.na(numeric_values) & is.finite(numeric_values)]
  n <- length(x)
  m <- if (n >= 1) mean(x) else NA_real_
  s <- if (n >= 2) sd(x) else NA_real_
  med <- if (n >= 1) median(x) else NA_real_
  sw <- if (n >= 3 && is.finite(s) && s > 0) shapiro.test(x) else NULL
  sw_available <- if (is.null(sw)) "false" else "true"
  sw_stat <- if (is.null(sw)) "null" else sprintf("%.17g", as.numeric(sw$statistic))
  sw_p <- if (is.null(sw)) "null" else sprintf("%.17g", as.numeric(sw$p.value))
  sprintf(
    '{"group_index": %d, "title": "%s", "column_index": %d, "n": %d, "missing": %d, "non_numeric": %d, "mean": %.17g, "sd": %.17g, "median": %.17g, "normality": {"available": %s, "statistic": %s, "p_value": %s}, "notes": []}',
    i - 1L, conditions[i], i - 1L, n, missing_count, non_numeric_count,
    m, s, med, sw_available, sw_stat, sw_p
  )
}, character(1)), collapse = ", ")

json <- sprintf(
'{
      "name": "%s",
      "input_file": "%s",
      "params": {"alpha": 0.05, "adjustment": "holm"},
      "expected_kind": "grouped",
      "input_columns": [%s],
      "groups": [%s],
      "group_summaries": [%s],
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
        "residual": %.17g,
        "subject_sd": %.17g,
        "residual_sd": %.17g
      },
      "variance_components": [
        {"source": "Subjects (random intercept)", "variance": %.17g, "sd": %.17g},
        {"source": "Residual", "variance": %.17g, "sd": %.17g}
      ],
      "random_effects": [
        {"source": "Subjects (random intercept)", "variance": %.17g, "sd": %.17g}
      ],
      "omnibus": {
        "available": true,
        "statistic": %.17g,
        "df": %d,
        "p_value": %.17g,
        "subjects": %d,
        "num_groups": %d,
        "observations": %d
      },
      "likelihood_ratio": {
        "available": true,
        "statistic": %.17g,
        "df": %d,
        "p_value": %.17g,
        "log_likelihood_null": %.17g,
        "log_likelihood_full": %.17g
      },
      "log_likelihood_null": %.17g,
      "log_likelihood_full": %.17g,
      "aic": %.17g,
      "bic": %.17g,
      "fixed_effects": [%s],
      "contrasts": [%s],
      "residuals": [%s],
      "influence": [%s],
      "subject_random_effects": [%s],
      "residual_normality": {"available": true, "statistic": %.17g, "p_value": %.17g},
      "residual_homogeneity": {"available": true, "statistic": %.17g, "df": %d, "p_value": %.17g},
      "missingness_by_subject": [%s],
      "missingness_by_condition": [%s],
      "missingness_patterns": [%s]
    }',
  case_name,
  input_file,
  paste(vapply(seq_along(conditions), function(i) {
    sprintf('{"source_index": %d, "title": "%s", "group": "%s"}', i - 1L, conditions[i], conditions[i])
  }, character(1)), collapse = ", "),
  paste(vapply(seq_along(conditions), function(i) {
    sprintf('{"group_index": %d, "title": "%s", "column_index": %d}', i - 1L, conditions[i], i - 1L)
  }, character(1)), collapse = ", "),
  group_summaries_json,
  nrow(rows), subj_obs, k, obs, miss,
  subject_var, residual_var, subject_sd, residual_sd,
  subject_var, subject_sd, residual_var, residual_sd,
  subject_var, subject_sd,
  lrt, k - 1L, pval, subj_obs, k, obs,
  lrt, k - 1L, pval, loglik_null, loglik_full,
  loglik_null, loglik_full, aic_value, bic_value,
  emm_json, contrasts_json, residuals_json, influence_json, subject_random_effects_json,
  residual_normality_stat, residual_normality_p,
  residual_homogeneity_stat, residual_homogeneity_df, residual_homogeneity_p,
  paste(missing_by_subject, collapse = ", "),
  paste(missing_by_condition, collapse = ", "),
  missingness_patterns_json
)
}


cases <- c(
  make_case(
    "backend/tests/golden/repeated_measures_mixed_model/input.csv",
    "all_conditions",
    "input.csv"
  ),
  make_case(
    "backend/tests/golden/repeated_measures_mixed_model/near_collinear.csv",
    "near_collinear",
    "near_collinear.csv"
  )
)

json <- sprintf('{\n  "cases": [\n    %s\n  ]\n}', paste(cases, collapse = ",\n    "))
writeLines(json, "backend/tests/golden/repeated_measures_mixed_model/expected.json")
cat("wrote expected.json\n")

