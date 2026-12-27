# Table reshape

Table reshape creates a new table in the same project from an existing table, with a
chosen table kind. The target kind may be the same as the source kind (for example, to
reorder or rename columns). The source table is not changed. Rows and cell text are
copied as they are: this operation changes the table kind and column metadata, not the
values. To pivot or unpivot values, see `docs/tables/table-value-reshape.md`.

## API

`POST /api/tables/{table_id}/reshape` returns the new table with HTTP 201.

Request fields are all explicit:

- `name`: name of the new table; trimmed and must not be blank.
- `target_kind`: one of `column`, `xy`, `grouped`, `contingency`, `survival`,
  `parts_of_whole`, or `multiple_variables`.
- `columns`: list of mappings, one for each source column, in the new table order:
  - `source_column_index`: zero-based source column index;
  - `title`: new title; trimmed and must not be blank;
  - `role`: target column role;
  - `group`: optional group header; trimmed, and blank text becomes `null`.

Each source column must be mapped exactly once. Repeats, missing columns, and
out-of-range indices return HTTP 422.

## Validation

- The new columns must obey the target kind rules, using the same checks as table
  create and import (for example, XY needs at least one X and one Y column, and
  contingency needs a label column first and at least two count columns).
- Cells are checked against the target kind rules: contingency counts must be
  non-negative whole numbers, survival time must be non-negative and event must be
  `0` or `1`, and parts-of-whole values must be non-negative numbers. Invalid cells
  return HTTP 422.
- Calculated columns keep their `formula` only when the target kind is
  `multiple_variables`. Other target kinds return HTTP 422. Kept formulas are
  recomputed on the new rows by the normal calculated-column rules. A formula must
  refer to the same source columns after reshape: renaming a referenced column, or
  giving another column its old title, returns HTTP 422. Renaming the calculated
  column itself is allowed.

The new table keeps the source project. A zero-row result is allowed. The source
table and its revision are unchanged.

## Backend and frontend

- Backend: `app/services/table_reshape.py` (`build_table_reshape`,
  `TableReshapeError`), `app/services/tables.py` (`create_table_reshape`), request
  models in `app/api/schemas.py`, and the route in `app/api/tables.py`.
- Frontend: `createTableReshape` in `app/api/client.ts` and `ReshapePanel.tsx` on the
  table page. The panel sets the new name, target kind, and each column's title,
  role, and group, and links to the new table.

## Tests

- `backend/tests/unit/test_table_reshape.py` covers column reorder, title and group
  trimming, role assignment, formula metadata and reference checks, and mapping
  validation.
- `backend/tests/api/test_table_reshape.py` covers creation, source immutability,
  project listing, formula retention, recompute, reference rejection and target-kind
  rejection, target-kind column and cell rules, validation errors, and owner scoping.
