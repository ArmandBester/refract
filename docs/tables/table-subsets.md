# Table subsets

Table subsets create a new table in the same project from selected columns and rows
of an existing table. The source table is not changed. Supported table kinds are
validated for the selected columns, so a subset cannot break a kind's column rules.

## API

`POST /api/tables/{table_id}/subset` returns the new table with HTTP 201.

Request fields are all explicit:

- `name`: name of the new table; trimmed and must not be blank.
- `column_indices`: non-empty list of zero-based source column indices. Order and
  repeats are checked; duplicate indices return HTTP 422. Selected order is kept.
- `row_selection`: one of:
  - `{"mode": "all"}`
  - `{"mode": "range", "row_start": start, "row_end": end}` with zero-based
    half-open bounds (`start` inclusive, `end` exclusive), `0 <= start <= end <=
    row count`
  - `{"mode": "indices", "row_indices": [i, ...]}` with unique zero-based row
    indices in range; output keeps the given order
- `conditions`: list of `{column_index, operator, value}` entries combined with AND.
  Conditions may use any source column, selected or not.

Fields for another row-selection mode return HTTP 422. Conditions are applied after
the row selection.

## Conditions

- Operators: `equals`, `not_equals`, `less_than`, `less_than_or_equal`,
  `greater_than`, `greater_than_or_equal`, `contains`.
- Cell and value text are trimmed. Missing or blank cells never match, including for
  `not_equals`.
- `equals` and `not_equals` compare as finite numbers when both texts parse as finite
  numbers; otherwise they compare trimmed text exactly (case-sensitive).
- Ordering operators require the condition value and the cell to parse as finite
  numbers. A non-numeric condition value for an ordering operator returns HTTP 422.
- `contains` is a case-sensitive substring test on trimmed text.
- A condition with a blank value returns HTTP 422.

## Columns and calculated columns

Selected column entries are copied in the requested order with their title, role,
group, and formula metadata. A calculated column keeps its formula only when every
column it refers to is selected; otherwise the request returns HTTP 422. Kept formulas
are recomputed on the new rows by the normal calculated-column rules.

The new table keeps the source table kind and project. A zero-row result is allowed.
The source table and its revision are unchanged.

## Backend and frontend

- Backend: `app/services/table_subset.py` (`build_table_subset`,
  `TableSubsetError`), `app/services/tables.py` (`create_table_subset`), request
  models in `app/api/schemas.py`, and the route in `app/api/tables.py`.
- Frontend: `createTableSubset` in `app/api/client.ts` and `SubsetPanel.tsx` on the
  table page. The panel selects columns, row mode, and conditions and links to the new
  table.

## Tests

- `backend/tests/unit/test_table_subset.py` covers column order and repeats, all row
  modes and validation, every condition operator, missing cells, AND conditions,
  condition columns outside the selection, zero rows, and calculated-column reference
  checks.
- `backend/tests/api/test_table_subset.py` covers creation, source immutability,
  project listing, formula retention and rejection, validation errors, table-kind
  column validation, and owner scoping.
