#!/usr/bin/env Rscript
# Generate golden expected values for PCA on Multiple variables tables.
#
# Run from the repository root:
#   Rscript backend/tests/golden/pca/generate.R
#
# Reference implementation: base R prcomp(center = TRUE, scale. = TRUE) and
# eigen(cor(random_data)) for Horn's parallel analysis. The fixture also stores
# a fixed matrix of standard-normal draws so Python can check the parallel
# analysis eigenvalue and percentile step without matching R's RNG stream.

args <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg) == 1) {
  normalizePath(dirname(sub("^--file=", "", script_arg)))
} else {
  "."
}
out_dir <- if (length(args) >= 1) args[1] else script_dir

PARALLEL_SEED <- 20261227L
PARALLEL_REPLICATES <- 50L
PARALLEL_N <- 12L
PARALLEL_P <- 4L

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
  if (length(x) > 1L) {
    parts <- vapply(seq_along(x), function(i) to_json(x[[i]]), character(1))
    return(paste0("[", paste(parts, collapse = ","), "]"))
  }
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

read_case <- function(file_name) {
  data <- read.csv(
    file.path(out_dir, file_name),
    colClasses = "character",
    check.names = FALSE,
    na.strings = character(0)
  )
  for (i in seq_along(data)) {
    values <- trimws(data[[i]])
    values[is.na(values)] <- ""
    data[[i]] <- values
  }
  data
}

is_numeric_text <- function(value) {
  if (value == "") return(FALSE)
  parsed <- suppressWarnings(as.numeric(value))
  is.finite(parsed)
}

sign_align <- function(rotation, scores) {
  for (j in seq_len(ncol(rotation))) {
    column <- rotation[, j]
    index <- which.max(abs(column))
    if (length(index) > 0L && column[index] < 0) {
      rotation[, j] <- -column
      scores[, j] <- -scores[, j]
    }
  }
  list(rotation = rotation, scores = scores)
}

pca_case <- function(case, parallel_normals) {
  params <- case$params
  raw <- read_case(case$input_file)
  header <- names(raw)
  column_indices <- as.integer(unlist(params$column_indices))
  selected <- raw[, column_indices + 1L, drop = FALSE]
  complete <- apply(selected, 1, function(row) {
    all(vapply(row, is_numeric_text, logical(1)))
  })
  used_indices <- which(complete)
  used <- selected[complete, , drop = FALSE]
  n_rows_used <- nrow(used)
  n_rows_excluded <- nrow(raw) - n_rows_used
  if (n_rows_used < 2L) {
    stop("golden PCA inputs need at least 2 complete rows")
  }
  values <- matrix(
    as.numeric(as.matrix(used)),
    nrow = n_rows_used,
    ncol = length(column_indices)
  )
  colnames(values) <- header[column_indices + 1L]

  means <- colMeans(values)
  standard_deviations <- apply(values, 2, sd)
  if (any(!is.finite(standard_deviations)) || any(standard_deviations <= 0)) {
    stop("golden PCA inputs need positive variance in every selected column")
  }

  fit <- prcomp(values, center = TRUE, scale. = TRUE)
  eigenvalues_all <- fit$sdev^2
  tolerance <- max(nrow(values), ncol(values)) * .Machine$double.eps * max(eigenvalues_all)
  keep <- which(eigenvalues_all > tolerance)
  available_components <- length(keep)

  rotation <- fit$rotation[, keep, drop = FALSE]
  scores <- fit$x[, keep, drop = FALSE]
  aligned <- sign_align(rotation, scores)
  rotation <- aligned$rotation
  scores <- aligned$scores

  eigenvalues <- eigenvalues_all[keep]
  total <- sum(eigenvalues_all)
  proportions <- eigenvalues / total
  cumulative <- cumsum(proportions)
  kaiser_retained <- eigenvalues > 1

  requested_components <- as.integer(params$components)
  if (requested_components < 1L || requested_components > length(column_indices)) {
    stop("invalid component count in golden fixture")
  }
  reported_components <- min(requested_components, available_components)

  if (isTRUE(params$parallel_analysis)) {
    if (is.null(parallel_normals)) {
      stop("parallel analysis requires the fixed normal matrix")
    }
    dimensions <- dim(parallel_normals)
    if (
      dimensions[1] != as.integer(params$parallel_replicates) ||
        dimensions[2] != nrow(values) ||
        dimensions[3] != ncol(values)
    ) {
      stop("parallel analysis normal matrix does not match the case")
    }
    random_eigenvalues <- matrix(
      NA_real_,
      nrow = as.integer(params$parallel_replicates),
      ncol = ncol(values)
    )
    for (replicate in seq_len(as.integer(params$parallel_replicates))) {
      random_matrix <- parallel_normals[replicate, , ]
      eigen_values <- eigen(
        cor(random_matrix),
        symmetric = TRUE,
        only.values = TRUE
      )$values
      random_eigenvalues[replicate, ] <- sort(eigen_values, decreasing = TRUE)
    }
    thresholds <- vapply(seq_len(available_components), function(component) {
      as.numeric(quantile(
        random_eigenvalues[, component],
        probs = as.numeric(params$parallel_percentile) / 100,
        type = 7,
        names = FALSE
      ))
    }, numeric(1))
    parallel_retained <- eigenvalues > thresholds
    parallel <- list(
      available = TRUE,
      replicates = as.integer(params$parallel_replicates),
      percentile = as.numeric(params$parallel_percentile),
      seed = as.integer(params$seed),
      thresholds = as.list(as.numeric(thresholds)),
      retained_components = as.integer(sum(parallel_retained)),
      note = NULL
    )
  } else {
    parallel_retained <- rep(NA, available_components)
    parallel <- list(
      available = FALSE,
      replicates = as.integer(params$parallel_replicates),
      percentile = as.numeric(params$parallel_percentile),
      seed = as.integer(params$seed),
      thresholds = list(),
      retained_components = NULL,
      note = "Parallel analysis is off."
    )
  }

  variables <- lapply(seq_along(column_indices), function(index) {
    list(
      column_index = column_indices[index],
      column = header[column_indices[index] + 1L],
      mean = as.numeric(means[index]),
      standard_deviation = as.numeric(standard_deviations[index])
    )
  })

  eigenvalue_rows <- lapply(seq_len(available_components), function(index) {
    list(
      component = as.integer(index),
      eigenvalue = as.numeric(eigenvalues[index]),
      proportion_of_variance = as.numeric(proportions[index]),
      cumulative_proportion = as.numeric(cumulative[index]),
      kaiser_retained = isTRUE(kaiser_retained[index]),
      parallel_retained = if (isTRUE(params$parallel_analysis)) {
        isTRUE(parallel_retained[index])
      } else {
        NULL
      }
    )
  })

  loadings <- lapply(seq_len(reported_components), function(component) {
    list(
      component = as.integer(component),
      loadings = lapply(seq_along(column_indices), function(index) {
        list(
          column_index = column_indices[index],
          column = header[column_indices[index] + 1L],
          loading = as.numeric(rotation[index, component])
        )
      })
    )
  })

  scores_list <- lapply(seq_len(n_rows_used), function(row) {
    list(
      row_index = as.integer(used_indices[row] - 1L),
      scores = as.list(as.numeric(scores[row, seq_len(reported_components)]))
    )
  })

  list(
    name = case$name,
    input_file = case$input_file,
    params = params,
    available = TRUE,
    note = NULL,
    n_rows_used = as.integer(n_rows_used),
    n_rows_excluded = as.integer(n_rows_excluded),
    column_indices = as.list(column_indices),
    column_titles = as.list(header[column_indices + 1L]),
    available_components = as.integer(available_components),
    reported_components = as.integer(reported_components),
    variables = variables,
    eigenvalues = eigenvalue_rows,
    kaiser = list(
      threshold = 1,
      retained_components = as.integer(sum(kaiser_retained))
    ),
    parallel_analysis = parallel,
    loadings = loadings,
    scores = scores_list
  )
}

set.seed(PARALLEL_SEED)
parallel_normals <- array(
  rnorm(PARALLEL_REPLICATES * PARALLEL_N * PARALLEL_P),
  dim = c(PARALLEL_REPLICATES, PARALLEL_N, PARALLEL_P)
)
parallel_normals_json <- lapply(seq_len(dim(parallel_normals)[1]), function(replicate) {
  lapply(seq_len(dim(parallel_normals)[2]), function(row) {
    as.numeric(parallel_normals[replicate, row, ])
  })
})
writeLines(
  to_json(list(
    n = PARALLEL_N,
    p = PARALLEL_P,
    replicates = PARALLEL_REPLICATES,
    values = parallel_normals_json
  )),
  file.path(out_dir, "parallel_normals.json")
)

base_params <- list(
  components = 2L,
  parallel_analysis = FALSE,
  parallel_replicates = 1000L,
  parallel_percentile = 95,
  seed = 0L
)

cases <- list(
  list(
    name = "basic",
    input_file = "basic.csv",
    params = list(
      column_indices = list(0L, 1L, 2L, 3L),
      components = 2L,
      parallel_analysis = TRUE,
      parallel_replicates = PARALLEL_REPLICATES,
      parallel_percentile = 95,
      seed = 17L
    )
  ),
  list(
    name = "small_n",
    input_file = "small_n.csv",
    params = list(
      column_indices = list(0L, 1L, 2L, 3L, 4L),
      components = 5L,
      parallel_analysis = FALSE,
      parallel_replicates = 1000L,
      parallel_percentile = 95,
      seed = 0L
    )
  ),
  list(
    name = "missing_rows",
    input_file = "missing_rows.csv",
    params = list(
      column_indices = list(0L, 1L, 2L),
      components = 2L,
      parallel_analysis = FALSE,
      parallel_replicates = 1000L,
      parallel_percentile = 95,
      seed = 0L
    )
  ),
  list(
    name = "two_columns",
    input_file = "two_columns.csv",
    params = list(
      column_indices = list(0L, 1L),
      components = 2L,
      parallel_analysis = FALSE,
      parallel_replicates = 1000L,
      parallel_percentile = 95,
      seed = 0L
    )
  )
)

out_cases <- lapply(cases, function(case) {
  pca_case(case, if (identical(case$name, "basic")) parallel_normals else NULL)
})

writeLines(
  to_json(list(cases = out_cases)),
  file.path(out_dir, "expected.json")
)
cat("Wrote", file.path(out_dir, "expected.json"), "\n")
