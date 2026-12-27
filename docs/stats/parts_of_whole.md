# Parts-of-whole analysis

Describes how the slices of a Parts-of-whole table divide the total.

## Table shape

- Column 1 role `label`: slice name.
- Column 2 role `value`: non-negative finite number (whole or decimal).
- Exactly two columns. Cell validation rejects negative, non-numeric, and
  non-finite values (HTTP 422 on table create/update, cell updates, and CSV
  import). Blank cells are allowed.

## Parameters

`PartsOfWholeParams` has no options yet; results echo `params: {}`.

## Formulas

For each used row `i` with value `x_i`:

- total: `T = sum(x_i)`
- proportion: `p_i = x_i / T` (matches base R `prop.table(x)`)
- percent: `100 * p_i`

Proportions and percents are available when `T > 0`; a zero total returns
`available: false` with `proportion` and `percent` set to `null`.

## Row conventions

- A row with a blank label and a blank value is ignored and counted in
  `rows.ignored_rows` with a note.
- A blank label becomes `Row N` where `N` is the 1-based row number in the
  table (including ignored rows).
- A blank value counts as zero (matches the R golden generator, where
  `read.csv` reads empty cells as `""` and the reference script uses 0).
- Slice order follows table order.

## Reference implementation and golden tests

The golden fixture is `backend/tests/golden/parts_of_whole/` and is generated
by `generate.R` using base R only (`prop.table` and `sum`). Cases cover
integers, decimals, a single slice, blank labels/values/rows, a zero total,
and six slices. `backend/tests/golden/test_parts_of_whole_golden.py` compares
total, row counts, availability, and each slice value, proportion, and percent
to the R output.

## Tests

- Golden: `tests/golden/test_parts_of_whole_golden.py`
- Unit: `tests/unit/test_parts_of_whole.py`
- API: `tests/api/test_parts_of_whole.py`
