# Shared band, residual-point, and residual-guide helpers for nonlinear fixtures.

central_difference_gradient <- function(fn, x, theta) {
  gradient <- matrix(0, nrow = length(x), ncol = length(theta))
  for (j in seq_along(theta)) {
    step <- 1e-6 * max(1, abs(theta[[j]]))
    plus <- theta
    minus <- theta
    plus[[j]] <- plus[[j]] + step
    minus[[j]] <- minus[[j]] - step
    gradient[, j] <- (fn(x, plus) - fn(x, minus)) / (2 * step)
  }
  gradient
}

json_band <- function(grid, lower, upper) {
  paste(
    sprintf(
      '{"x": %.17g, "lower": %.17g, "upper": %.17g}',
      grid, lower, upper
    ),
    collapse = ", "
  )
}

json_residual_points <- function(
  x, y, residuals_values, residual_se, diagnostic_residuals = NULL
) {
  fitted <- y - residuals_values
  source <- if (is.null(diagnostic_residuals)) residuals_values else diagnostic_residuals
  standardized <- if (residual_se > 0) source / residual_se else source * 0
  paste(
    sprintf(
      '{"x": %.17g, "fitted": %.17g, "residual": %.17g, "standardized_residual": %.17g}',
      x, fitted, residuals_values, standardized
    ),
    collapse = ", "
  )
}

json_residual_guides <- function(standardized) {
  finite_index <- which(is.finite(standardized))
  order_json <- if (length(finite_index) == 0) {
    "[]"
  } else {
    paste0(
      "[",
      paste(
        sprintf(
          '{"order": %d, "standardized_residual": %.17g}',
          finite_index, standardized[finite_index]
        ),
        collapse = ", "
      ),
      "]"
    )
  }
  qq_values <- sort(standardized[finite_index])
  qq_json <- if (length(qq_values) == 0) {
    "[]"
  } else {
    paste0(
      "[",
      paste(
        sprintf(
          '{"theoretical": %.17g, "standardized_residual": %.17g}',
          qnorm(ppoints(length(qq_values))), qq_values
        ),
        collapse = ", "
      ),
      "]"
    )
  }
  list(order = order_json, qq = qq_json)
}
