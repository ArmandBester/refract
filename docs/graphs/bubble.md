# Bubble plots on Multiple variables tables

Graph key: `bubble`

- Code: `backend/app/graphs/bubble_models.py` (`BubbleGraphParams`, `BubbleGraphStyle`,
  `BubbleGraphInput`, `BubbleGraphResult`), `bubble.py` (pure computation), and
  `backend/app/services/bubble_graphs.py` (service wrapper). The API route is
  `backend/app/api/bubble_graphs.py` (`POST /api/tables/{table_id}/graphs/bubble`
  and `/export`, plus `GET/PUT/DELETE .../graphs/bubble/settings`).
- API: `POST /api/tables/{table_id}/graphs/bubble` with an optional JSON body of
  explicit `BubbleGraphParams`. Missing/unowned tables return 404; invalid params or
  non-Multiple-variables tables return 422 with a plain-language detail. Results are
  computed on demand from the saved table. See ADR 0005.
- Scope: Multiple variables tables (`kind = "multiple_variables"`), whose columns are
  all numeric value columns.

## Parameters

All options are explicit Pydantic fields, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `x_column` | `0` | column index in range | Column used for the x position |
| `y_column` | `1` | column index in range, distinct from `x_column` | Column used for the y position |
| `size_column` | `null` | column index in range, distinct, or `null` | Column used for bubble size |
| `color_column` | `null` | column index in range, distinct, or `null` | Column used for bubble color |
| `x_error_column` | `null` | column index in range, distinct, or `null` | Column used for symmetric X error bars |
| `x_error_lower_column` | `null` | column index in range, distinct, or `null` | Lower half of asymmetric X error bars; use with `x_error_upper_column` |
| `x_error_upper_column` | `null` | column index in range, distinct, or `null` | Upper half of asymmetric X error bars; use with `x_error_lower_column` |
| `y_error_column` | `null` | column index in range, distinct, or `null` | Column used for symmetric Y error bars |
| `y_error_lower_column` | `null` | column index in range, distinct, or `null` | Lower half of asymmetric Y error bars; use with `y_error_upper_column` |
| `y_error_upper_column` | `null` | column index in range, distinct, or `null` | Upper half of asymmetric Y error bars; use with `y_error_lower_column` |
| `color_column_type` | `"auto"` | `auto`, `numeric`, `categorical` | How the color column is read: detect from the data, numeric scale, or text categories |
| `show_size_legend` | `true` | boolean | Show reference bubbles for the size column when a size column is selected |
| `size_legend_position` | `"auto"` | `auto`, `top_left`, `top_right`, `bottom_left`, `bottom_right` | Corner for the size legend; `auto` puts it top-left with a colorbar and top-right otherwise |
| `x_axis_scale` | `"linear"` | `linear`, `log` | Scale for the x axis |
| `y_axis_scale` | `"linear"` | `linear`, `log` | Scale for the y axis |
| `x_reference_lines` | `[]` | up to 10 finite, unique numbers; positive on log scale | Vertical reference lines at these x values |
| `y_reference_lines` | `[]` | up to 10 finite, unique numbers; positive on log scale | Horizontal reference lines at these y values |
| `x_axis_min` | `null` | finite number; positive on log scale; set with `x_axis_max` | Lower bound of the x axis; leave both `null` for automatic |
| `x_axis_max` | `null` | finite number above `x_axis_min`; positive on log scale | Upper bound of the x axis; leave both `null` for automatic |
| `y_axis_min` | `null` | finite number; positive on log scale; set with `y_axis_max` | Lower bound of the y axis; leave both `null` for automatic |
| `y_axis_max` | `null` | finite number above `y_axis_min`; positive on log scale | Upper bound of the y axis; leave both `null` for automatic |
| `bubble_min_size` | `4.0` | `0 <= x <= 200`, below `bubble_max_size` | Minimum bubble diameter in pixels for positive size values |
| `bubble_max_size` | `50.0` | `0 <= x <= 200`, above `bubble_min_size` | Maximum bubble diameter in pixels |
| `bubble_opacity` | `0.7` | `0 <= x <= 1` | Fill opacity of bubbles and size legend reference bubbles |
| `bubble_outline_color` | `"#ffffff"` | six-digit hex color `#rrggbb` | Bubble outline color |
| `bubble_outline_width` | `0.5` | `0 <= x <= 10` | Bubble outline width in pixels |
| `size_range_min` | `null` | finite number >= 0; set with `size_range_max` | Minimum data size value on the scale; leave both `null` for automatic |
| `size_range_max` | `null` | finite number above `size_range_min`; set with `size_range_min` | Maximum data size value on the scale; leave both `null` for automatic |
| `color_palette` | `"viridis"` | `viridis`, `plasma`, `inferno`, `magma`, `cividis`, `blues`, `rdbu`, `rdylgn`, `spectral`, `bluered` | Colorscale for a numeric color column |
| `color_midpoint` | `null` | finite number between `color_min` and `color_max` when both are set | Center value for a diverging color scale; applies only to numeric color columns |
| `category_order` | `[]` | non-blank, unique category names | Category order for text color columns; unlisted categories follow data order |
| `category_colors` | `{}` | category names mapped to six-digit hex colors | Custom colors for text color categories |
| `color_min` | `null` | finite number; set with `color_max` | Minimum value of a fixed color scale; leave both `null` for automatic |
| `color_max` | `null` | finite number above `color_min`; set with `color_min` | Maximum value of a fixed color scale; leave both `null` for automatic |
| `colorbar_title` | `""` | max 200 characters | Colorbar title; empty uses the color column name |
| `label_source` | `"none"` | `none`, `column`, `row`, `case` | Point label source: none, a table column, row number, or `Case N` |
| `label_column` | `null` | column index, distinct, required when `label_source = "column"` | Column used for point labels |
| `label_position` | `"above"` | `above`, `right`, `below`, `left` | Placement of point labels around each bubble |
| `label_overlap_mode` | `"show"` | `show`, `stagger`, `hide` | Label overlap handling: show all, stagger around bubbles, or hide labels |
| `trend_line` | `"none"` | `none`, `linear`, `linear_by_category` | Optional ordinary least squares trend line(s) with equation and R² |
| `trend_line_confidence_level` | `0.95` | `0 < x < 1` | Confidence level for trend line standard errors and confidence intervals |
| `trend_line_standardized_residual_threshold` | `2.0` | `x > 0` | Threshold for flagging standardized residuals in influence diagnostics |
| `trend_line_refit_omitting_flagged` | `false` | boolean | When true, refit each trend line after omitting all flagged points and report the refit as an additional trend line |
| `trend_line_refit_max_rounds` | `5` | `1 <= x <= 10` | Maximum number of refit rounds when omitting flagged points |
| `style` | see below | `BubbleGraphStyle` | Explicit display style |

`BubbleGraphStyle` uses the shared `GraphStyle` fields:

| Field | Default | Constraints |
| --- | --- | --- |
| `color` | `#2f6f9f` | six-digit hex color `#rrggbb` |
| `background_color` | `#ffffff` | six-digit hex color `#rrggbb` |
| `font_family` | `system-ui, -apple-system, "Segoe UI", sans-serif` | max 200 characters |
| `font_size` | `14.0` | `6 <= x <= 72` |
| `title` | `""` | max 200 characters |
| `x_axis_title` | `"X"` | max 200 characters |
| `y_axis_title` | `"Y"` | max 200 characters |
| `point_shape` | `"circle"` | `circle`, `square`, `diamond`, `triangle-up`, `cross` |
| `point_size` | `9.0` | `1 <= x <= 50` |

The backend distinguishes numeric and categorical color columns. Numeric color
columns use a continuous colorscale (Viridis by default) with a color bar;
categorical columns use a fixed palette with one legend entry per category.
`color_column_type` sets this choice explicitly. `auto` treats the column as
numeric only when every non-missing cell is a finite number. `numeric` skips
non-numeric color cells and reports them in `result.notes`. `categorical` treats
all non-missing values as text categories, including numeric-looking codes. The
type has no effect when no color column is selected.
`category_order` sets the legend and trace order for categories present in the
data; unlisted categories follow their first-seen data order. `category_colors`
overrides individual category colors, and the ordered position sets the default
palette slot for categories without an override. Names not in the data are
ignored. The palette, fixed color range, and colorbar title apply only to numeric
colors; category order and colors apply only to text color columns. Set
both `color_min` and `color_max` for a fixed range, or leave both `null` for an
automatic range. Setting only one bound is invalid. A blank colorbar title uses the
color column name. `color_midpoint` centers a diverging colorscale at that value;
it requires a numeric color column and must lie between the fixed color bounds when
they are set. A midpoint with a categorical or missing color column is reported in
`result.notes`. The selected point shape applies to all bubbles. Hover
text always shows X and Y; when a size column is selected it also shows that
column's value, and when a color column is selected it also shows that column's
value (the category for categorical colors). Negative size values cause the row to be skipped. Zero size values are also skipped and reported in `result.notes`. Negative error values cause the row to be skipped. Missing or non-numeric error values are counted with the other missing or non-numeric values. On a log axis, error bars that reach zero or below are reported in `result.notes` because Plotly clips them. Asymmetric bars use separate lower and upper columns; set both or neither, and do not mix them with the symmetric column on the same axis.
they do not draw a minimum-size bubble. Rows with missing or non-numeric X or Y
are skipped and reported in `result.notes`.

When either axis uses a log scale, rows with a non-positive value on a log axis are
skipped and reported in `result.notes`. Reference lines are drawn as dashed lines
with their values labeled, and values on a log axis must be positive. Set both
bounds for an axis (`x_axis_min` and `x_axis_max`, or `y_axis_min` and
`y_axis_max`) to fix its displayed range; leave both `null` for an automatic
range. Setting only one bound is invalid, the minimum must be less than the
maximum, and log-axis bounds must be positive.

Bubble diameters use a square-root size scale. Positive size values map between
`bubble_min_size` and `bubble_max_size` pixels. The scale uses `size_range_min`
and `size_range_max` when both are set; when both are `null`, it uses zero to the
largest plotted size value. Values outside a fixed range are clamped to the nearest
bubble size limit. The same scale applies to the size legend reference bubbles.
The size controls have no effect when no size column is selected. `bubble_opacity`,
`bubble_outline_color`, and `bubble_outline_width` apply to data bubbles and size
legend reference bubbles.

When `label_source` is `column`, each plotted bubble gets that row's label column
text; blank or missing labels are left off the plot and reported in `result.notes`.
`row` shows the 1-based source row number, and `case` shows `Case N`. The
`label_position` choice moves all labels above, right of, below, or left of their
bubble. `label_overlap_mode` controls dense labels: `show` keeps all labels at the
chosen placement, `stagger` cycles placements clockwise around each bubble in
plot order starting from `label_position`, and `hide` hides all labels without
clearing the label source or column. `label_column` must be `null` unless
`label_source` is `column`.

When `trend_line` is `linear`, the plot shows an ordinary least squares line
through the plotted bubbles and a text block at the top left with the equation and
R². The line is a solid dark gray line drawn behind the bubbles. A shaded band
shows the confidence interval for the mean response at the chosen confidence level, and a wider shaded band shows the prediction interval for new observations. The fit can be weighted by the bubble size column.
The fit uses the plotted X and Y values. On log axes the line is sampled across the plotted X range
and stops where fitted values are zero or below on a log Y axis. When Y does not
vary, the plot shows the equation without R² and a note explains why. With fewer
than two plotted points, or when all plotted X values are equal, the line is left
off and a note explains what is needed. If the fit or line cannot be computed from
the plotted values, the line is left off and a note explains the problem.

When `trend_line` is `linear_by_category`, the plot fits and draws one ordinary
least squares line for each categorical color category, using that category's
color. Each fit uses only the plotted bubbles in that category. Per-category
notes are prefixed with the category name. This choice requires a categorical
color column; otherwise the plot adds a note and draws no trend line.

`result.trend_line_results` contains one entry for each fitted trend line. Each
entry has `label` (`"all"` for a global line, or the category name), `slope`,
`intercept`, `r_squared` (null when Y does not vary), `p_value` (null when the
standard error is undefined), `slope_stderr` and `intercept_stderr` (standard
errors of the slope and intercept), `slope_ci_lower`, `slope_ci_upper`,
`intercept_ci_lower`, and `intercept_ci_upper` (95% confidence interval bounds),
`point_count`, `residual_sum_of_squares`, `residual_standard_error`, `residual_degrees_of_freedom`, `influence` (outlier and influence diagnostics: `available`, `points` with `standardized_residual`, `leverage`, `cooks_distance`, `standardized_residual_flagged`, `cooks_distance_flagged`, and `leverage_flagged`, plus thresholds and a `note`), and `confidence_level` (0.95).

When trend lines are fitted and at least one point has finite influence diagnostics,
`result.influence_plot` contains a three-row figure with standardized residuals,
Cook's distance, and leverage against X (with threshold lines). Flagged points use the red
influence color `#b23a48`; other points use the trend color. It is `None`
otherwise. Influence diagnostics are not appended to `result.notes`; the per-trend
note stays in `result.trend_line_results[].influence.note`.

Influence plots can be exported through
`POST /api/tables/{table_id}/graphs/bubble/influence/export` and through the
shared influence export controls in the frontend, which use per-figure saved
export defaults.

When `show_size_legend` is true and a size column is selected, the figure shows
a size legend in the corner set by `size_legend_position`. `auto` puts it in the
top-right corner, or in the top-left corner when the color column uses a
continuous scale. The legend uses reference bubbles for the minimum, median, and
maximum plotted size values (fewer when values repeat), with the value below each
bubble. The reference bubbles use the same square-root size scale and point shape
as the data bubbles, and their diameter matches the data bubbles that have the
same size value. The legend uses `style.color` and does not show hover text. The
legend has no effect when no size column is selected. A continuous colorbar uses
the right margin, so a right-side choice (`top_right` or `bottom_right`) moves
the legend to the left margin in the same top or bottom half and adds a note to
`result.notes`. When both the size legend and a categorical color legend are
shown, a top-side size legend moves down below the plot top so its title and
reference bubbles do not overlap the color legend strip above the plot.

## Frontend

The frontend `BubbleGraphPanel.tsx` sends explicit params through TanStack Query on
each save revision and form submit and renders the figure with `PlotlyChart.tsx`.
It offers x and y column pickers, optional size, color, symmetric X and Y error column pickers, asymmetric X and Y error lower and upper column pickers, a
**Show size legend** checkbox, x and y axis scale selectors and reference line
fields, bubble minimum and maximum size, bubble opacity, outline color and width,
optional size range minimum and maximum, color palette, comma-separated category
order and `name=#rrggbb` category color fields, optional color minimum and maximum,
a color column type selector, a colorbar title field, x and y axis minimum and
maximum fields, point label source, label column, placement, overlap, a trend line
selector with none, linear, and linear by category choices, size legend position
controls, and the shared style controls. Core/style
settings persist per table on **Update graph** (ADR 0007).

## Validation

- **Unit tests:** `backend/tests/unit/test_bubble_graphs.py` covers column selection,
  axis scales and reference lines, log-axis row skipping, size controls, bubble
  opacity and outline controls, zero-size skipping, size and color handling,
  explicit color column type, axis ranges, color palette, category order and
  colors, fixed range, colorbar title, point labels
  from a column, row numbers, case labels, label overlap handling, linear trend
  line fit and notes, log-axis trend line handling, size legend
  corner positions, colorbar movement, and categorical legend clearance,
  categorical legend entries, size
  legend reference bubbles, point shape, hover details, skipped rows, style
  application, and validation errors.
- **API tests:** `backend/tests/api/test_bubble_graphs.py` covers defaults and explicit
  param echo, recomputation after cell edits, 422 validation, non-Multiple-variables
  table rejection, 404 for missing tables, and multi-user owner scoping.
- **Visual check:** the panel was checked in local preview on a Multiple variables
  table. The bubble plot rendered, and categorical colors showed a legend. With
  point labels on, `show`, `stagger`, and `hide` changed the rendered labels as
  described. Axis minimum and maximum fields set the rendered axis ranges, and
  clearing them returned the axes to automatic ranges.

### Known limitations and conventions

- Bubble plots are only available on Multiple variables tables.
- Size scaling uses a square-root scale with explicit bubble size limits and an
  optional fixed data range. Zero-size rows are skipped.
- The size legend shows up to three reference values (minimum, median, maximum).
  It uses a hidden inset axis with reference bubbles sized on the same square-root
  scale as the data bubbles. The main plot is narrowed to leave room for it. The
  legend sits in the chosen corner. `auto` uses the right margin, or the left
  margin when a numeric colorbar is shown. A right-side choice also uses the left
  margin when a numeric colorbar is shown.
- Core/style settings persist per table on **Update graph** (ADR 0007).
- PNG/SVG/PDF export and per-table saved export defaults are available via the export
  controls and `/graphs/bubble/export`; see `docs/graphs/export.md`.
