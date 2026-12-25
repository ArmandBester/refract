import type { GraphSeriesResult } from "../api/client";
import {
  isValidHexColor,
  POINT_SHAPES,
  type GraphStyleDraft,
  type XySeriesStyleDraft,
} from "./graphDefaults";

export default function XySeriesStyleControls({
  seriesItems,
  styleDraft,
  drafts,
  onChange,
}: {
  seriesItems: GraphSeriesResult[];
  styleDraft: GraphStyleDraft;
  drafts: XySeriesStyleDraft[];
  onChange: (next: XySeriesStyleDraft[]) => void;
}) {
  if (seriesItems.length <= 1) return null;
  const draftAt = (index: number): XySeriesStyleDraft =>
    drafts.length === 0
      ? { color: styleDraft.color, point_shape: styleDraft.point_shape }
      : drafts[index % drafts.length];
  const update = (index: number, changes: Partial<XySeriesStyleDraft>) => {
    const next = seriesItems.map((_, itemIndex) => ({ ...draftAt(itemIndex) }));
    next[index] = { ...next[index], ...changes };
    onChange(next);
  };

  return (
    <fieldset className="graph-style-controls">
      <legend>Per-series style</legend>
      <p className="muted">
        Colors and point shapes apply in Y-column order. An empty list uses the
        shared style.
      </p>
      <div className="series-style-list">
        {seriesItems.map((series, index) => {
          const draft = draftAt(index);
          const pickerValue = isValidHexColor(draft.color)
            ? draft.color
            : "#000000";
          return (
            <div className="series-style-row" key={series.column_index}>
              <span className="series-style-title">{series.title}</span>
              <div className="color-input-row">
                <input
                  type="color"
                  aria-label={`${series.title} color`}
                  value={pickerValue}
                  onChange={(event) =>
                    update(index, { color: event.target.value })
                  }
                />
                <input
                  type="text"
                  aria-label={`${series.title} color hex value`}
                  value={draft.color}
                  maxLength={7}
                  spellCheck={false}
                  onChange={(event) =>
                    update(index, { color: event.target.value })
                  }
                />
              </div>
              <select
                aria-label={`${series.title} point shape`}
                value={draft.point_shape}
                onChange={(event) =>
                  update(index, {
                    point_shape: event.target.value as XySeriesStyleDraft["point_shape"],
                  })
                }
              >
                {POINT_SHAPES.map((shape) => (
                  <option key={shape.value} value={shape.value}>
                    {shape.label}
                  </option>
                ))}
              </select>
            </div>
          );
        })}
      </div>
      <div className="graph-style-actions">
        <button
          type="button"
          className="secondary"
          onClick={() => onChange([])}
        >
          Reset to shared style
        </button>
      </div>
    </fieldset>
  );
}
