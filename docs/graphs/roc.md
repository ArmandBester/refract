# ROC curve graph

ROC curve graph for Column and Grouped tables. The graph is built in Python
from the validated ROC analysis, so the curve, AUC, and confidence interval
all come from the same backend result.

## Parameters

`RocGraphParams`:

| Option | Default | Allowed | Meaning |
| --- | --- | --- | --- |
| `analysis` | `RocParams` defaults | | ROC analysis options (`positive_group` 1, `negative_group` 0, `alpha` 0.05, `confidence_level` 0.95) |
| `show_diagonal` | `true` | boolean | Draw the dashed chance line from (0, 0) to (1, 1) |
| `show_auc_annotation` | `false` | boolean | Add the AUC text at the top right |
| `style` | `RocGraphStyle` defaults | | Shared graph style plus `line_width` (0.5–10, default 2) |

`RocGraphStyle` sets default axis titles `1 - specificity` and `Sensitivity`.

## Figure

- One line trace for the ROC curve: x is `1 - specificity`, y is `sensitivity`,
  in point order from the analysis. Color and width come from `style.color` and
  `style.line_width`. The curve is not shown in the legend.
- Hover text shows `1 - specificity` and `Sensitivity`.
- Optional dashed gray chance line from (0, 0) to (1, 1) on top of the curve;
  no hover text and no legend entry.
- Axes are fixed to `[0, 1.02]` with ticks every 0.2; titles come from the
  style model and are HTML-escaped.
- The AUC annotation shows `AUC = 0.8000 (CI 0.5159742349 to 1.0000)` when a
  DeLong interval is available, `AUC = 0.8000` when only the AUC is available,
  and `AUC: not available` for an unavailable analysis.
- An unavailable analysis returns no curve trace, keeps the optional diagonal,
  and adds the note `The ROC analysis is not available, so the graph has no curve.`
- Result includes `groups`, `auc`, `ci_lower`, `ci_upper`, `notes`, and the
  echoed `params`.

## Endpoints

- `POST /api/tables/{table_id}/graphs/roc`
- `POST /api/tables/{table_id}/graphs/roc/export`
- `GET|PUT|DELETE /api/tables/{table_id}/graphs/roc/settings`

Only Column and Grouped tables are accepted; other table kinds return 422.
Missing or unowned tables return 404. ROC graph settings use the dedicated
`tables.roc_graph_settings` column (migration `0016_roc_graph_settings`) so
they never overwrite the primary Column/Grouped graph settings or volcano
settings on the same table.

## Tests

- Unit: `tests/unit/test_roc_graph.py`
- API: `tests/api/test_roc.py`
