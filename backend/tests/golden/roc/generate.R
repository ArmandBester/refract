# Generate golden expected values for the ROC analysis (Phase 4 slice).
#
# Run from the repository root:
#   Rscript backend/tests/golden/roc/generate.R
#
# Uses R pROC 1.19.1: roc(response, predictor, direction = "<") for the ROC
# curve points, AUC, and DeLong variance (pROC::var), and ci.auc(method =
# "delong") for the DeLong confidence interval. Direction "<" means higher
# values indicate the positive group. The z test for AUC = 0.5 uses the DeLong
# standard error: z = (AUC - 0.5) / SE, p = 2 * pnorm(-|z|). When the standard
# error is zero the z test is not available. DeLong variance needs at least
# two values in each group (pROC returns NA otherwise).

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

suppressPackageStartupMessages(library(pROC))

jstr <- function(s) {
  s <- gsub("\\\\", "\\\\\\\\", s)
  s <- gsub("\"", "\\\\\"", s)
  paste0("\"", s, "\"")
}

to_json <- function(x) {
  if (is.null(x)) return("null")
  if (is.list(x)) {
    if (!is.null(names(x))) {
      parts <- character(length(x))
      for (i in seq_along(x)) {
        parts[i] <- paste0(jstr(names(x)[i]), ":", to_json(x[[i]]))
      }
      return(paste0("{", paste(parts, collapse = ","), "}"))
    }
    if (length(x) == 0) return("[]")
    parts <- vapply(x, to_json, character(1))
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
  if (length(x) == 0) return("null")
  if (is.character(x)) return(jstr(x))
  if (is.logical(x)) {
    if (is.na(x)) return("null")
    return(if (x) "true" else "false")
  }
  if (is.numeric(x)) {
    if (is.na(x) || !is.finite(x)) return("null")
    return(sprintf("%.17g", x))
  }
  stop("unsupported JSON value")
}

num_or_null <- function(v) {
  if (is.null(v) || length(v) == 0 || is.na(v) || !is.finite(v)) return(NULL)
  as.numeric(v)
}

parse_group <- function(raw) {
  text <- trimws(raw)
  missing <- text == ""
  num <- suppressWarnings(as.numeric(ifelse(missing, NA, text)))
  non_numeric <- !missing & is.na(num)
  list(values = num[!is.na(num)],
       missing = as.integer(sum(missing)),
       non_numeric = as.integer(sum(non_numeric)))
}

roc_case <- function(file_name, confidence_level) {
  data <- read.csv(file.path(out_dir, file_name), colClasses = "character",
                   check.names = FALSE, na.strings = character(0))
  negative <- parse_group(data[[1]])
  positive <- parse_group(data[[2]])
  n_neg <- length(negative$values)
  n_pos <- length(positive$values)
  result <- list(
    available = FALSE,
    auc = NULL, standard_error = NULL, ci_lower = NULL, ci_upper = NULL,
    z = NULL, p_value = NULL, points = list()
  )
  if (n_neg == 0 || n_pos == 0) {
    return(list(
      negative = c(list(n = n_neg), negative[c("missing", "non_numeric")]),
      positive = c(list(n = n_pos), positive[c("missing", "non_numeric")]),
      result = result
    ))
  }
  response <- c(rep(0, n_neg), rep(1, n_pos))
  predictor <- c(negative$values, positive$values)
  r <- roc(response = response, predictor = predictor, levels = c(0, 1),
           direction = "<", quiet = TRUE)
  auc_value <- as.numeric(auc(r))
  thresholds <- r$thresholds
  points <- lapply(seq_along(thresholds), function(i) {
    list(
      threshold = if (is.finite(thresholds[i])) thresholds[i] else NULL,
      sensitivity = as.numeric(r$sensitivities[i]),
      specificity = as.numeric(r$specificities[i])
    )
  })
  var_value <- suppressWarnings(as.numeric(var(r)))
  se <- if (is.na(var_value)) NULL else sqrt(var_value)
  ci_lower <- NULL
  ci_upper <- NULL
  z <- NULL
  p_value <- NULL
  if (!is.null(se)) {
    if (se > 0) {
      ci <- ci.auc(r, conf.level = confidence_level, method = "delong")
      ci_lower <- as.numeric(ci[1])
      ci_upper <- as.numeric(ci[3])
      z <- (auc_value - 0.5) / se
      p_value <- 2 * pnorm(-abs(z))
    } else {
      ci_lower <- auc_value
      ci_upper <- auc_value
    }
  }
  list(
    negative = c(list(n = n_neg), negative[c("missing", "non_numeric")]),
    positive = c(list(n = n_pos), positive[c("missing", "non_numeric")]),
    result = list(
      available = TRUE,
      auc = auc_value,
      standard_error = se,
      ci_lower = num_or_null(ci_lower),
      ci_upper = num_or_null(ci_upper),
      z = num_or_null(z),
      p_value = num_or_null(p_value),
      points = points
    )
  )
}

cases <- list(
  list(name = "basic", input_file = "basic.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "separation", input_file = "separation.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "reversed", input_file = "reversed.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "ties", input_file = "ties.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "small", input_file = "small.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "one_each", input_file = "one_each.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "confidence_90", input_file = "basic.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.01, confidence_level = 0.90)),
  list(name = "missing_cells", input_file = "missing_cells.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "all_tied", input_file = "all_tied.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "low_auc", input_file = "low_auc.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95)),
  list(name = "empty_positive", input_file = "empty_positive.csv",
       params = list(positive_group = 1, negative_group = 0,
                     alpha = 0.05, confidence_level = 0.95))
)

out_cases <- lapply(cases, function(case) {
  computed <- roc_case(case$input_file, case$params$confidence_level)
  list(
    name = case$name,
    input_file = case$input_file,
    params = case$params,
    negative = computed$negative,
    positive = computed$positive,
    result = computed$result
  )
})

writeLines(to_json(list(cases = out_cases)), file.path(out_dir, "expected.json"))
cat("Wrote", file.path(out_dir, "expected.json"), "\n")
