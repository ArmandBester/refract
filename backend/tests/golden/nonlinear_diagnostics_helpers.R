# Shared residual diagnostics helpers for nonlinear golden reference generators.

residual_diagnostics_json <- function(residuals) {
  num <- function(value) {
    if (is.null(value) || length(value) == 0 || is.na(value) || !is.finite(value)) {
      return("null")
    }
    sprintf("%.17g", as.numeric(value))
  }
  sw_stat <- NA_real_
  sw_p <- NA_real_
  if (length(residuals) >= 3 && is.finite(sd(residuals)) && sd(residuals) > 0) {
    sw <- shapiro.test(residuals)
    sw_stat <- min(1, max(0, as.numeric(sw$statistic)))
    sw_p <- min(1, max(0, as.numeric(sw$p.value)))
  }
  signs <- sign(residuals)
  signs <- signs[signs != 0]
  runs <- NA_integer_
  expected_runs <- NA_real_
  runs_z <- NA_real_
  runs_p <- NA_real_
  if (length(signs) >= 2) {
    runs <- as.integer(1 + sum(diff(signs) != 0))
    n_pos <- sum(signs > 0)
    n_neg <- length(signs) - n_pos
    if (n_pos > 0 && n_neg > 0) {
      total <- n_pos + n_neg
      two_pn <- 2 * n_pos * n_neg
      expected_runs <- two_pn / total + 1
      variance <- two_pn * (two_pn - total) / (total^2 * (total - 1))
      if (variance > 0) {
        runs_z <- (runs - expected_runs) / sqrt(variance)
        runs_p <- 2 * pnorm(-abs(runs_z))
      }
    }
  }
  sprintf(
    paste0(
      '{"shapiro_wilk_statistic": %s, "shapiro_wilk_p_value": %s, ',
      '"runs": %s, "expected_runs": %s, "runs_z": %s, "runs_p_value": %s, ',
      '"residuals": [%s]}'
    ),
    num(sw_stat), num(sw_p),
    if (is.na(runs)) "null" else sprintf("%d", runs),
    num(expected_runs), num(runs_z), num(runs_p),
    paste(sprintf("%.17g", residuals), collapse = ", ")
  )
}
