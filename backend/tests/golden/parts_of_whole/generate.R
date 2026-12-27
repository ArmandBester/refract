# Generate golden expected values for the parts-of-whole analysis (Phase 4 slice).
#
# Run from the repository root:
#   Rscript backend/tests/golden/parts_of_whole/generate.R
#
# Uses base R only: prop.table(x) gives each slice's proportion of the total
# (x / sum(x)), and percent is 100 times the proportion.
# Rows where both the label and the value are blank are ignored. A blank label
# becomes "Row N" (N is the 1-based row number in the CSV data). A blank value
# counts as 0. A zero total makes proportions unavailable.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) normalizePath(dirname(sub("^--file=", "", script_arg))) else "."
out_dir <- if (length(args) >= 1) args[1] else script_dir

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

parts_case <- function(file_name) {
  data <- read.csv(file.path(out_dir, file_name), colClasses = "character",
                   check.names = FALSE, na.strings = character(0))
  labels <- trimws(data[[1]])
  raw_values <- trimws(data[[2]])
  keep <- !(labels == "" & raw_values == "")
  used <- which(keep)
  labels_used <- labels[used]
  labels_used[labels_used == ""] <- paste0("Row ", used[labels_used == ""])
  values <- numeric(length(used))
  for (i in seq_along(used)) {
    text <- raw_values[used[i]]
    values[i] <- if (text == "") 0 else as.numeric(text)
  }
  total <- sum(values)
  available <- total > 0
  rows <- vector("list", length(used))
  if (length(used) == 0) {
    rows <- list()
  } else {
    proportions <- if (available) prop.table(values) else rep(NA_real_, length(values))
    for (i in seq_along(used)) {
      rows[[i]] <- list(
        label = labels_used[i],
        value = values[i],
        proportion = num_or_null(proportions[i]),
        percent = num_or_null(proportions[i] * 100)
      )
    }
  }
  list(
    total = total,
    total_rows = nrow(data),
    used_rows = length(used),
    ignored_rows = nrow(data) - length(used),
    available = available,
    slices = rows
  )
}

case_files <- list(
  list(name = "integers", input_file = "integers.csv"),
  list(name = "decimals", input_file = "decimals.csv"),
  list(name = "single", input_file = "single.csv"),
  list(name = "blanks", input_file = "blanks.csv"),
  list(name = "zero_total", input_file = "zero_total.csv"),
  list(name = "many", input_file = "many.csv")
)

out_cases <- lapply(case_files, function(case) {
  result <- parts_case(case$input_file)
  c(list(name = case$name, input_file = case$input_file), result)
})

writeLines(to_json(list(cases = out_cases)), file.path(out_dir, "expected.json"))
cat("Wrote", file.path(out_dir, "expected.json"), "\n")
