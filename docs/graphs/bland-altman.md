# Bland-Altman graph

Bland-Altman graph for XY tables with exactly one X column and one Y column. The
graph is built in Python from the validated Bland-Altman analysis, so the
points, bias, limits of agreement, and annotation come from the same backend
result.

## Parameters

`BlandAltmanGraphParams`:

| Option | Default | Allowed | Meaning |
| --- | --- | --- | --- |
| `analysis` | `BlandAltmanParams` defaults | | Bland-Altman analysis options (`confidence_level` 0.95, `alpha` 0.05) |
| `show_bias_line` | `true` | boolean | Draw the horizontal bias line |
| `show_loa_lines` | `true` | boolean | Draw the horizontal lower and upper limit-of-agreement lines |
| `show_zero_line` | `true` | boolean | Draw the dotted horizontal zero-difference line |
| `show_annotations` | `true` | boolean | Add the bias and limits-of-agreement text at the top left |
| `show_proportional_bias_annotation` | `false` | boolean | Add the proportional bias slope and p-value line to the top-left annotation |
| `style` | `BlandAltmanGraphStyle` defaults | | Shared graph style plus `line_width` (0.5–10, default 2) |

`BlandAltmanGraphStyle` sets default axis titles `Mean of measurements` and
`Difference (Y - X)`.

## Figure

- One marker trace from the analysis points: x is the pair mean, y is the
  difference `Y - X`, in row order. Marker color, shape, and size come from
  `style.color`, `style.point_shape`, and `style.point_size`. The points are
  not shown in the legend.
- Horizontal line shapes span the plot width:
  - zero line: dotted gray `#9aa5b1`, width 1;
  - bias line: solid `style.color` with `style.line_width`;
  - limits of agreement: dashed `style.color` with `style.line_width`.
- The top-left annotation shows `Bias = ...` and `LoA = lower to upper` (or
  `Bland-Altman: not available` when the analysis is unavailable). When
  `show_proportional_bias_annotation` is true, it adds
  `Proportional bias: slope = ..., p = ...` (or
  `Proportional bias: slope = ..., p not available`, or
  `Proportional bias: not available` when the check is unavailable). The
  annotation appears when either annotation option is on. User text is
  HTML-escaped.
- An unavailable analysis returns no points and no line shapes and adds the note
  `The Bland-Altman analysis is not available, so the graph has no points.`
- Result includes `bias`, `lower_loa`, `upper_loa`, `notes`, and the echoed
  `params`.

## Endpoints

- `POST /api/tables/{table_id}/graphs/bland-altman`
- `POST /api/tables/{table_id}/graphs/bland-altman/export`
- `GET|PUT|DELETE /api/tables/{table_id}/graphs/bland-altman/settings`

Only XY tables are accepted; other table kinds return 422. Graph compute and
export also require exactly one X and one Y column and return 422 for other
column shapes; settings endpoints check only the table kind (the same as ROC).
Missing or unowned tables return 404. Bland-Altman graph settings use the dedicated
`tables.bland_altman_graph_settings` column (migration
`0017_bland_altman_graph_settings`) so they never overwrite the primary XY graph
settings or ROC settings on the same table.

## Tests

- Unit: `tests/unit/test_bland_altman_graph.py`
- API: `tests/api/test_bland_altman.py`
