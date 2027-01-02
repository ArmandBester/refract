# Summary-statistic entry (Mean, SD, N)

A summary-mode column table stores one summary statistic per row for each group
column:

- Row 0: mean
- Row 1: standard deviation, or standard error when `sd_kind="sem"`
- Row 2: sample size

The backend helper `app/stats/summary_entry.py` parses these rows into
`SummaryColumn` records with `mean`, `sd`, `sem`, and `n`.

This is the first backend slice. Table metadata, UI entry, import support, and
analysis/graph integration are tracked as follow-ups.
