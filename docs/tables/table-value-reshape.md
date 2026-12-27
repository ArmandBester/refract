# Table value reshape

Value reshape creates a new table in the same project from an existing table and
changes the values layout. The source table is not changed. Two operations are
supported:

- wide-to-long (unpivot) makes a Multiple variables table;
- long-to-wide (pivot) makes a Grouped table.

All request fields are explicit. Column indices are zero-based. Keys and names are
compared as trimmed text; an empty cell is a `null` key, and two empty keys are the
same key. Result limits are 10,000 rows and 500 columns.

## Wide to long

`POST /api/tables/{table_id}/wide-to-long` returns the new table with HTTP 201.

Request fields:

- `name`: name of the new table; trimmed and must not be blank.
- `key_column_indices`: columns copied unchanged as value columns first; may be
  empty.
- `value_columns`: list of `{source_column_index, label}`, in output order. The
  label is trimmed and must not be blank.
- `name_column_title`: title of the new label column; trimmed, must not be blank.
- `value_column_title`: title of the new value column; trimmed, must not be blank.

Each source column must be a key column or a value column, exactly once. Repeats,
an overlap, an unlisted column, an out-of-range index, or two value labels that are
equal after trimming return HTTP 422.

The result has one row for each source row and each value column, in source row
order and then value column order. Key cells are copied as they are. The name column
holds the label, and the value column holds the source cell (it may be `null`).
Source calculated columns are copied as plain text values without their `formula`.

## Long to wide

`POST /api/tables/{table_id}/long-to-wide` returns the new table with HTTP 201.

Request fields:

- `name`: name of the new table; trimmed and must not be blank.
- `key_column_indices`: columns that identify a row of the result; may be empty.
- `name_column_index`: column whose values become the new column titles and groups.
- `value_column_index`: column whose cells fill the new columns.

The name and value columns must differ and must not be key columns. Each source
column must be a key column, the name column, or the value column, exactly once. A
blank name cell returns HTTP 422 with the row number. Two rows with the same key
and name return HTTP 422 with both row numbers; this slice does not aggregate.

Unique key tuples become the rows, in first-appearance order. Unique name values
become columns, in first-appearance order, with `title` and `group` both set to the
name. Each new column is a Grouped `value` column. The key columns come first and
are also `value` columns, because Grouped tables do not allow label columns; the
first-appearance key cells are kept as they are. A missing (key, name) pair is a
`null` cell.

## Backend and frontend

- Backend: `app/services/table_value_reshape.py` (`build_wide_to_long`,
  `build_long_to_wide`, `TableValueReshapeError`), `create_table_wide_to_long` and
  `create_table_long_to_wide` in `app/services/tables.py`, request models in
  `app/api/schemas.py`, and routes in `app/api/tables.py`. New columns are checked
  with the shared table kind rules.
- Frontend: `createTableWideToLong` and `createTableLongToWide` in
  `app/api/client.ts` and `ValueReshapePanel.tsx` on the table page. The panel
  switches between the two layouts, sets the new name, chooses key and value
  columns, sets the label and column titles, and links to the new table.

## Tests

- `backend/tests/unit/test_table_value_reshape.py` covers row and column order,
  labels, `null` cells, empty keys, trimmed matching, formula removal, the 10,000
  row and 500 column limits, and validation (including unlisted columns and
  repeated labels).
- `backend/tests/api/test_table_value_reshape.py` covers creation, source
  immutability, project listing, calculated value copy, validation errors, and
  owner scoping.
