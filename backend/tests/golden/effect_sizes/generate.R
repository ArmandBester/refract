#!/usr/bin/env Rscript
# Generate golden expected values for Hedges' g intervals, Dunn CIs, and Nemenyi CIs.
# Run from the repository root:
#   Rscript backend/tests/golden/effect_sizes/generate.R
# Base R only (R 4.6.2): pt(ncp), qtukey, qnorm, uniroot.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

jstr <- function(s) paste0("\"", gsub("\"", "\\\\\"", s), "\"")
jnum <- function(x) sprintf("%.17g", x)
jarr <- function(items) paste0("[", paste(items, collapse = ","), "]")

data <- read.csv(file.path(script_dir, "input.csv"), check.names = FALSE)
k <- ncol(data)
n <- nrow(data)
col <- function(i) as.numeric(data[[i]])
means <- sapply(seq_len(k), function(i) mean(col(i)))
sds <- sapply(seq_len(k), function(i) sd(col(i)))

solve_ncp <- function(tobs, df, target) {
  f <- function(ncp) pt(tobs, df, ncp = ncp) - target
  uniroot(f, c(-30, 30), tol = 1e-12)$root
}

pairs <- list()
for (a in 1:(k - 1)) {
  for (b in (a + 1):k) {
    na <- n
    nb <- n
    df <- na + nb - 2
    pooled <- sqrt(((na - 1) * sds[a]^2 + (nb - 1) * sds[b]^2) / df)
    diff <- means[a] - means[b]
    d <- diff / pooled
    j <- 1 - 3 / (4 * df - 1)
    g <- j * d
    neff <- na * nb / (na + nb)
    tobs <- d * sqrt(neff)
    lo <- solve_ncp(tobs, df, 0.975) / sqrt(neff) * j
    hi <- solve_ncp(tobs, df, 0.025) / sqrt(neff) * j
    pairs[[length(pairs) + 1]] <- list(
      group_a_index = a - 1, group_b_index = b - 1,
      effect_size = g, effect_size_ci_lower = lo, effect_size_ci_upper = hi
    )
  }
}

# Dunn rank intervals with the Refract tie correction.
values <- as.numeric(unlist(data))
ranks <- rank(values, ties.method = "average")
mean_ranks <- sapply(seq_len(k), function(i) mean(ranks[((i - 1) * n + 1):(i * n)]))
total_n <- length(values)
counts <- table(values)
tie_term <- sum(counts^3 - counts)
rank_var <- total_n * (total_n + 1) / 12 - tie_term / (12 * (total_n - 1))
zcrit <- qnorm(0.975)
dunn <- list()
for (a in 1:(k - 1)) {
  for (b in (a + 1):k) {
    diff <- mean_ranks[a] - mean_ranks[b]
    se <- sqrt(rank_var * (1 / n + 1 / n))
    dunn[[length(dunn) + 1]] <- list(
      group_a_index = a - 1, group_b_index = b - 1,
      mean_rank_difference = diff,
      ci_lower = diff - zcrit * se, ci_upper = diff + zcrit * se
    )
  }
}

# Nemenyi within-block rank intervals.
block_ranks <- t(apply(data, 1, rank, ties.method = "average"))
nenyi_mean <- colMeans(block_ranks)
qcrit <- qtukey(0.95, nmeans = k, df = Inf)
nenyi_se <- sqrt(k * (k + 1) / (12 * n))
nenyi <- list()
for (a in 1:(k - 1)) {
  for (b in (a + 1):k) {
    diff <- nenyi_mean[a] - nenyi_mean[b]
    nenyi[[length(nenyi) + 1]] <- list(
      group_a_index = a - 1, group_b_index = b - 1,
      mean_rank_difference = diff,
      ci_lower = diff - qcrit * nenyi_se, ci_upper = diff + qcrit * nenyi_se
    )
  }
}

pair_item <- function(p) paste0(
  "{\"group_a_index\":", p$group_a_index,
  ",\"group_b_index\":", p$group_b_index,
  ",\"effect_size\":", jnum(p$effect_size),
  ",\"effect_size_ci_lower\":", jnum(p$effect_size_ci_lower),
  ",\"effect_size_ci_upper\":", jnum(p$effect_size_ci_upper), "}"
)
rank_item <- function(p) paste0(
  "{\"group_a_index\":", p$group_a_index,
  ",\"group_b_index\":", p$group_b_index,
  ",\"mean_rank_difference\":", jnum(p$mean_rank_difference),
  ",\"ci_lower\":", jnum(p$ci_lower),
  ",\"ci_upper\":", jnum(p$ci_upper), "}"
)

json <- paste0(
  "{\n",
  "  \"reference\": \"base R 4.6.2 pt(ncp), qtukey, qnorm\",\n",
  "  \"hedges_g\": ", jarr(vapply(pairs, pair_item, character(1))), ",\n",
  "  \"dunn\": ", jarr(vapply(dunn, rank_item, character(1))), ",\n",
  "  \"nemenyi\": ", jarr(vapply(nenyi, rank_item, character(1))), "\n",
  "}\n"
)
writeLines(json, file.path(out_dir, "expected.json"))
