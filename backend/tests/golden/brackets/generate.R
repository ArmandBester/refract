#!/usr/bin/env Rscript
# Generate golden expected values for post-hoc significance brackets.
# Run from the repository root:
#   Rscript backend/tests/golden/brackets/generate.R
# Base R only (R 4.6.2): TukeyHSD() p-values and conventional star thresholds.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

jstr <- function(s) {
  s <- gsub("\\\\", "\\\\\\\\", s)
  s <- gsub("\"", "\\\\\"", s)
  paste0("\"", s, "\"")
}

jarr <- function(items) paste0("[", paste(items, collapse = ","), "]")

stars <- function(p, alpha) {
  if (p >= alpha) return("ns")
  if (p < 0.0001) return("****")
  if (p < 0.001) return("***")
  if (p < 0.01) return("**")
  return("*")
}

data <- read.csv(file.path(script_dir, "input.csv"), check.names = FALSE)
# Build a long data frame so TukeyHSD can use the column names as group labels.
long <- data.frame(
  value = as.numeric(unlist(data)),
  group = factor(rep(names(data), each = nrow(data)), levels = names(data))
)
tukey <- TukeyHSD(aov(value ~ group, data = long))$group
rows <- rownames(tukey)

comparisons <- list()
for (i in seq_along(rows)) {
  parts <- strsplit(rows[i], "-", fixed = TRUE)[[1]]
  # tukey rows are "later-earlier" with diff later-earlier; Refract pairs use a<b.
  a <- match(parts[2], names(data))
  b <- match(parts[1], names(data))
  comparisons[[length(comparisons) + 1]] <- list(
    group_a_index = a - 1,
    group_b_index = b - 1,
    group_a_title = parts[2],
    group_b_title = parts[1],
    p_value = as.numeric(tukey[i, "p adj"])
  )
}

case_defs <- list(
  list(name = "alpha 0.05 significant only", alpha = 0.05, only_significant = TRUE),
  list(name = "alpha 0.05 all comparisons", alpha = 0.05, only_significant = FALSE),
  list(name = "alpha 0.000001 significant only", alpha = 0.000001, only_significant = TRUE)
)

case_json <- character(length(case_defs))
for (i in seq_along(case_defs)) {
  c <- case_defs[[i]]
  expected <- character(0)
  for (cmp in comparisons) {
    p <- cmp$p_value
    if (c$only_significant && p >= c$alpha) next
    expected <- c(expected, paste0(
      "{\"group_a_index\":", cmp$group_a_index,
      ",\"group_b_index\":", cmp$group_b_index,
      ",\"group_a_title\":", jstr(cmp$group_a_title),
      ",\"group_b_title\":", jstr(cmp$group_b_title),
      ",\"label\":", jstr(stars(p, c$alpha)),
      ",\"p_value\":", sprintf("%.17g", p), "}"
    ))
  }
  case_json[i] <- paste0(
    "{\"name\":", jstr(c$name),
    ",\"alpha\":", sprintf("%.17g", c$alpha),
    ",\"only_significant\":", if (c$only_significant) "true" else "false",
    ",\"expected_brackets\":", jarr(expected), "}"
  )
}

comparison_json <- vapply(comparisons, function(cmp) paste0(
  "{\"group_a_index\":", cmp$group_a_index,
  ",\"group_b_index\":", cmp$group_b_index,
  ",\"group_a_title\":", jstr(cmp$group_a_title),
  ",\"group_b_title\":", jstr(cmp$group_b_title),
  ",\"p_value\":", sprintf("%.17g", cmp$p_value), "}"
), character(1))

json <- paste0(
  "{\n",
  "  \"reference\": \"base R 4.6.2 TukeyHSD p adj and conventional stars\",\n",
  "  \"comparisons\": ", jarr(comparison_json), ",\n",
  "  \"cases\": ", jarr(case_json), "\n",
  "}\n"
)
writeLines(json, file.path(out_dir, "expected.json"))
