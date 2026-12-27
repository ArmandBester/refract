# Calculated columns

Calculated columns are supported on Multiple variables tables. A column becomes
calculated when its `columns` entry has a `formula` string. The column keeps role
`value`, and its cells hold computed text values.

## Formula syntax

- A formula is an arithmetic expression over the same row. It may start with an
  optional `=`; the stored formula omits the leading `=`.
- Reference another column by title inside square brackets, for example
  `=[Column 1] + [Column 2] * 2`.
- Titles are matched after trimming outer whitespace. A reference must match exactly
  one column title. Unknown and ambiguous references are rejected.
- Supported syntax matches the safe AST evaluator in `app/fitting/safe_expr.py`:
  numeric constants, `pi`, `+`, `-`, `*`, `/`, `**`, unary `+`/`-`, and one-argument
  calls to `exp`, `log`, `log10`, `sqrt`, `abs`, `sin`, `cos`, `tan`, `arcsin`,
  `arccos`, `arctan`, `sinh`, `cosh`, and `tanh`.
- `X` is not allowed in column formulas. No `eval` or `exec` is used.
- The expression limit is 500 characters, with `MAX_AST_NODES` and `MAX_AST_DEPTH`
  limits from the safe evaluator.
- Formulas are same-row only. There are no aggregate functions in this slice.

## Evaluation and dependencies

- Text cells in referenced columns are treated as missing. A missing, non-numeric,
  or non-finite row result is stored as a blank cell (`null`).
- Finite results are formatted to 12 significant digits with trailing zeros dropped;
  zero is stored as `"0"`. Dependent calculated columns use the unrounded numeric
  result of another calculated column.
- Calculated columns may refer to other calculated columns, including columns later
  in the table. They are evaluated in dependency order.
- Input errors (HTTP 422) are returned for:
  - a calculated column on a table kind other than `multiple_variables`;
  - an empty formula after removing `=`;
  - unsafe or invalid syntax;
  - an unknown or ambiguous column reference;
  - a direct or indirect dependency cycle;
  - renaming or deleting a column while a formula still refers to its old title;
  - writing a cell in a calculated column through `PATCH /api/tables/{id}/cells`.
- Structural updates (`PATCH /api/tables/{id}` with columns or rows) and batch cell
  updates recompute calculated columns on the server. Values submitted for calculated
  cells in a full rows patch are overwritten by the recomputed values.
- Computed cells are shown read-only in the table grid. Editing a source cell updates
  the calculated cells from the server response.

## Storage and API

`formula` is an optional field on a column spec:
`{"title": "Total", "role": "value", "group": null, "formula": "[A] + [B]"}`.
Columns without a formula omit the field from API responses. No database migration is
needed because column specs are stored in the existing `tables.columns` JSON.

Backend modules: `app/fitting/safe_expr.py` (`compile_formula`) and
`app/services/calculated_columns.py` (`normalize_formula`,
`apply_calculated_columns`).

## Tests

- `backend/tests/unit/test_calculated_columns.py` covers normalization, reference
  parsing, safe syntax rejection, missing and error rows, formatting, dependency order,
  forward references, and cycle rejection.
- `backend/tests/api/test_calculated_columns.py` covers creation, normalization, cell
  edit recompute, read-only rejection, rows patch recompute, formula changes, rename
  and delete rejection, cycles, unsafe formulas, blank formulas, and wrong table kinds.
