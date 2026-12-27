# Pie and donut graphs

Pie and donut graphs for Parts-of-whole tables. The graph is built in Python
from the validated parts-of-whole analysis, so counts, percentages, and the
figure all come from the same backend result.

## Parameters

`PieGraphParams`:

| Option | Default | Allowed | Meaning |
| --- | --- | --- | --- |
| `graph_type` | `pie` | `pie`, `donut` | Draw a full pie or a donut |
| `hole` | `0.5` | greater than 0, less than 1 | Donut hole fraction; ignored for `pie` |
| `show_labels` | `true` | boolean | Show slice label and percent text on the pie |
| `show_legend` | `true` | boolean | Show the slice legend |
| `style` | `PieGraphStyle` defaults | | Shared graph style plus `series_colors` |

`PieGraphStyle` extends the shared graph style with `series_colors`, a list of
at most 50 hex colors. Its default is a fixed 10-color palette. Slice colors
use the list in slice order and repeat when there are more slices than colors.

## Figure

- One Plotly pie trace with `labels`, `values`, `sort = false`,
  `direction = "clockwise"`, and `hole = 0` for `pie` or `params.hole` for
  `donut`.
- `textinfo = "label+percent"` when `show_labels` is true, else `"none"`.
- Slice labels are HTML-escaped. The legend is shown when `show_legend` is true
  and the table has slices.
- Hover text shows the label, value, and percent.
- A table with no slices or a zero total returns an empty figure with the note
  `The table has no non-zero slices to plot.`
- More than 50 slices show every slice, repeat colors, and add a note.

## Endpoints

- `POST /api/tables/{table_id}/graphs/pie`
- `POST /api/tables/{table_id}/graphs/pie/export`
- `GET|PUT|DELETE /api/tables/{table_id}/graphs/pie/settings`

Only Parts-of-whole tables are accepted; other table kinds return 422. Missing
or unowned tables return 404. Settings use `tables.graph_settings` because a
Parts-of-whole table has no other graph family.

## Tests

- Unit: `tests/unit/test_pie_graph.py`
- API: `tests/api/test_parts_of_whole.py`
