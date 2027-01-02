# Generate golden expected values for nested mixed model.
# Run from repository root:
#   Rscript backend/tests/golden/nested/generate.R
library(nlme)

input_path <- Sys.getenv("INPUT_PATH", "backend/tests/golden/nested/input.csv")
out_path <- Sys.getenv("OUTPUT_PATH", "backend/tests/golden/nested/expected.json")
reml <- Sys.getenv("REML", "0") == "1"
method <- if (reml) "REML" else "ML"

rows <- read.csv(input_path, check.names = FALSE)
col_names <- colnames(rows)

# Define groups (conditions) and their subcolumns.
group_defs <- list(
  list(title = "A", columns = c("A1", "A2")),
  list(title = "B", columns = c("B1", "B2")),
  list(title = "C", columns = c("C1", "C2"))
)

# Build long format.
long <- data.frame()
for (gi in seq_along(group_defs)) {
  g <- group_defs[[gi]]
  for (ci in g$columns) {
    sub <- paste(g$title, ci, sep = ":")
    for (r in seq_len(nrow(rows))) {
      val <- rows[r, ci]
      long <- rbind(long, data.frame(
        value = as.numeric(val),
        condition = g$title,
        sub = sub,
        row = r,
        group_index = gi - 1L,
        column_title = ci
      ))
    }
  }
}
long$condition <- factor(long$condition, levels = vapply(group_defs, function(g) g$title, character(1)))
long$sub <- factor(long$sub)

# Fit models.
m_full <- lme(value ~ condition - 1, random = ~1 | sub, method = method, data = long, na.action = na.omit)
m_null <- lme(value ~ 1, random = ~1 | sub, method = method, data = long, na.action = na.omit)

# Values.
k <- length(group_defs)
S <- length(unique(long$sub))
obs <- sum(is.finite(long$value))
residual_var <- m_full$sigma^2
sub_var <- as.numeric(getVarCov(m_full)[1, 1])
sub_sd <- sqrt(sub_var)
resid_sd <- sqrt(residual_var)

b <- fixef(m_full)
V <- vcov(m_full)
df_fixed <- S - k

# fixed effects are cell means.
fe_list <- vapply(seq_len(k), function(i) {
  est <- as.numeric(b[i])
  se <- sqrt(V[i, i])
  tval <- est / se
  pval <- 2 * pt(-abs(tval), df_fixed)
  sprintf('{"group_index": %d, "title": "%s", "estimate": %.17g, "standard_error": %.17g, "df": %.17g, "statistic": %.17g, "p_value": %.17g}',
          i - 1L, group_defs[[i]]$title, est, se, df_fixed, tval, pval)
}, character(1))

# contrasts
pairs <- list()
pv <- numeric(0)
ci_list <- list()
idx <- 1
for (i in 1:(k - 1)) {
  for (j in (i + 1):k) {
    d <- as.numeric(b[j] - b[i])
    se <- sqrt(V[i, i] + V[j, j] - 2 * V[i, j])
    tval <- d / se
    pval <- 2 * pt(-abs(tval), df_fixed)
    pairs[[idx]] <- list(i = i, j = j, d = d, se = se, t = tval, p = pval)
    pv <- c(pv, pval)
    idx <- idx + 1
  }
}
padj <- p.adjust(pv, method = "holm")
alpha <- 0.05
contrast_json <- vapply(seq_along(pairs), function(n) {
  r <- pairs[[n]]
  crit <- qt(1 - alpha / 2, df_fixed)
  margin <- crit * r$se
  sprintf('{"group_a_index": %d, "group_b_index": %d, "group_a_title": "%s", "group_b_title": "%s", "estimate": %.17g, "standard_error": %.17g, "df": %.17g, "statistic": %.17g, "p_value": %.17g, "p_adjusted": %.17g, "ci_lower": %.17g, "ci_upper": %.17g, "rejected": %s}',
          r$i - 1L, r$j - 1L,
          group_defs[[r$i]]$title, group_defs[[r$j]]$title,
          r$d, r$se, df_fixed, r$t, r$p, padj[n],
          r$d - margin, r$d + margin,
          ifelse(padj[n] < alpha, "true", "false"))
}, character(1))

# group summaries
group_summary_json <- vapply(seq_along(group_defs), function(gi) {
  g <- group_defs[[gi]]
  vals <- unlist(lapply(g$columns, function(col) as.numeric(rows[[col]])), use.names = FALSE)
  vals <- vals[is.finite(vals)]
  n <- length(vals)
  m <- if (n >= 1) mean(vals) else NA_real_
  s <- if (n >= 2) sd(vals) else NA_real_
  med <- if (n >= 1) median(vals) else NA_real_
  # normality
  if (n >= 3 && is.finite(s) && s > 0) {
    sw <- shapiro.test(vals)
    sw_avail <- "true"
    sw_stat <- sprintf("%.17g", as.numeric(sw$statistic))
    sw_p <- sprintf("%.17g", as.numeric(sw$p.value))
  } else {
    sw_avail <- "false"
    sw_stat <- "null"
    sw_p <- "null"
  }
  # missing/non_numeric per group
  missing_count <- sum(is.na(unlist(lapply(g$columns, function(col) rows[[col]]))))
  nonnum_count <- 0
  # per-condition subcolumn spread: sd of subcolumn means
  sub_means <- vapply(g$columns, function(col) {
    vals <- as.numeric(rows[[col]]); vals <- vals[is.finite(vals)]; if (length(vals) >= 1) mean(vals) else NA_real_
  }, numeric(1))
  sub_means <- sub_means[is.finite(sub_means)]
  sub_spread <- if (length(sub_means) >= 2) sd(sub_means) else NA_real_
  sprintf('{"group_index": %d, "title": "%s", "subcolumn_count": %d, "n": %d, "missing": %d, "non_numeric": %d, "mean": %.17g, "sd": %.17g, "median": %.17g, "subcolumn_spread": %.17g, "normality": {"available": %s, "statistic": %s, "p_value": %s}, "notes": []}',
          gi - 1L, g$title, length(g$columns), n, as.integer(missing_count), as.integer(nonnum_count),
          m, s, med, sub_spread, sw_avail, sw_stat, sw_p)
}, character(1))

# subcolumn summaries
sub_summary_json <- c()
for (gi in seq_along(group_defs)) {
  g <- group_defs[[gi]]
  for (col in g$columns) {
    vals <- as.numeric(rows[[col]])
    vals <- vals[is.finite(vals)]
    n <- length(vals)
    m <- if (n >= 1) mean(vals) else NA_real_
    s <- if (n >= 2) sd(vals) else NA_real_
    # column index in flat input
    flat_idx <- which(col_names == col) - 1L
    sub_summary_json <- c(sub_summary_json, sprintf(
      '{"group_index": %d, "group_title": "%s", "column_index": %d, "title": "%s", "n": %d, "mean": %.17g, "sd": %.17g}',
      gi - 1L, g$title, flat_idx, col, n, m, s))
  }
}

# LRT
if (reml) {
  lrt <- NA_real_
  lrt_p <- NA_real_
} else {
  lrt <- as.numeric(anova(m_null, m_full)$`L.Ratio`[2])
  lrt_p <- as.numeric(anova(m_null, m_full)$`p-value`[2])
}
loglik_null <- as.numeric(logLik(m_null))
loglik_full <- as.numeric(logLik(m_full))

# omnibus df
omnibus_df <- k - 1L
omnibus_avail_str <- if (reml) "false" else "true"
omnibus_stat_str <- if (reml) "null" else sprintf("%.17g", lrt)
omnibus_p_str <- if (reml) "null" else sprintf("%.17g", lrt_p)
omnibus_df_str <- if (reml) "null" else sprintf("%d", omnibus_df)

# conditional residuals matching the backend.
complete_long <- long[is.finite(long$value), , drop = FALSE]
complete_long$fitted <- as.numeric(predict(m_full, newdata = complete_long, level = 0))
complete_long$raw <- complete_long$value - complete_long$fitted
cond_resid <- numeric(nrow(complete_long))
for (s in levels(complete_long$sub)) {
  idx <- which(complete_long$sub == s)
  raw_vals <- complete_long$raw[idx]
  n <- length(raw_vals)
  re <- sub_var * sum(raw_vals) / (residual_var + n * sub_var)
  cond_resid[idx] <- raw_vals - re
}
resid_vals <- cond_resid
sw_resid <- shapiro.test(resid_vals)
bt <- bartlett.test(cond_resid ~ complete_long$sub)
# variance components
vc_json <- sprintf('[{"source": "Subcolumns (random intercept)", "variance": %.17g, "sd": %.17g}, {"source": "Residual", "variance": %.17g, "sd": %.17g}]',
                   sub_var, sub_sd, residual_var, resid_sd)

# input_columns for test
input_columns_json <- vapply(col_names, function(col) {
  grp <- NA
  for (g in group_defs) {
    if (col %in% g$columns) grp <- g$title
  }
  sprintf('{"source_index": %d, "title": "%s", "group": "%s"}',
          which(col_names == col) - 1L, col, grp)
}, character(1))

groups_json <- vapply(seq_along(group_defs), function(gi) {
  g <- group_defs[[gi]]
  idxs <- vapply(g$columns, function(col) which(col_names == col) - 1L, integer(1))
  sprintf('{"group_index": %d, "title": "%s", "column_indices": [%s]}',
          gi - 1L, g$title, paste(idxs, collapse = ", "))
}, character(1))

# missing cells
missing_cells <- sum(vapply(group_defs, function(g) sum(is.na(unlist(lapply(g$columns, function(col) rows[[col]])))), integer(1)))
non_numeric_cells <- 0

json <- sprintf('{
  "cases": [
    {
      "name": "three_groups",
      "input_file": "input.csv",
      "params": {"alpha": 0.05, "confidence_level": 0.95, "adjustment": "holm", "reml": %s},
      "expected_kind": "grouped",
      "input_columns": [%s],
      "groups": [%s],
      "group_summaries": [%s],
      "subcolumns": [%s],
      "group_count": %d,
      "subcolumn_count": %d,
      "observation_count": %d,
      "missing_cells": %d,
      "non_numeric_cells": %d,
      "fixed_effects": [%s],
      "variance_components": %s,
      "subcolumn_variance": %.17g,
      "subcolumn_sd": %.17g,
      "residual_variance": %.17g,
      "residual_sd": %.17g,
      "omnibus_available": %s,
      "omnibus_statistic": %s,
      "omnibus_df": %s,
      "omnibus_p_value": %s,
      "omnibus_note": null,
      "contrasts": [%s],
      "checks": [
        {"name": "Gaussian residuals", "status": "passed", "detail": ""},
        {"name": "Homogeneity of variance", "status": "passed", "detail": ""}
      ],
      "summary": "placeholder",
      "residual_normality": {"available": true, "statistic": %.17g, "p_value": %.17g},
      "residual_homogeneity": {"available": true, "statistic": %.17g, "df": %d, "p_value": %.17g}
    }
  ]
}',
if (reml) "true" else "false",
paste(input_columns_json, collapse = ", "),
paste(groups_json, collapse = ", "),
paste(group_summary_json, collapse = ", "),
paste(sub_summary_json, collapse = ", "),
k,
length(col_names),
obs,
missing_cells,
non_numeric_cells,
paste(fe_list, collapse = ", "),
vc_json,
sub_var, sub_sd, residual_var, resid_sd,
omnibus_avail_str, omnibus_stat_str, omnibus_df_str, omnibus_p_str,
paste(contrast_json, collapse = ", "),
as.numeric(sw_resid$statistic), as.numeric(sw_resid$p.value),
as.numeric(bt$statistic), as.numeric(bt$parameter), as.numeric(bt$p.value)
)

writeLines(json, out_path)
cat("wrote", out_path, "\n")