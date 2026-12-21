import type { GraphPointShape } from "../api/client";
import { isValidHexColor, type GraphStyleDraft } from "./graphDefaults";

const POINT_SHAPES: { value: GraphPointShape; label: string }[] = [
  { value: "circle", label: "Circle" },
  { value: "square", label: "Square" },
  { value: "diamond", label: "Diamond" },
  { value: "triangle-up", label: "Triangle up" },
  { value: "cross", label: "Cross" },
];

interface GraphStyleControlsProps {
  idPrefix: string;
  draft: GraphStyleDraft;
  onChange: (next: GraphStyleDraft) => void;
  onReset: () => void;
  showPointControls: boolean;
  showLineWidth?: boolean;
}

export default function GraphStyleControls({
  idPrefix,
  draft,
  onChange,
  onReset,
  showPointControls,
  showLineWidth = false,
}: GraphStyleControlsProps) {
  const update = (changes: Partial<GraphStyleDraft>) =>
    onChange({ ...draft, ...changes });

  const colorPickerValue = isValidHexColor(draft.color)
    ? draft.color
    : "#000000";
  const backgroundPickerValue = isValidHexColor(draft.background_color)
    ? draft.background_color
    : "#ffffff";

  return (
    <fieldset className="graph-style-controls">
      <legend>Style</legend>
      <div className="graph-style-grid">
        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-style-color`}>Color</label>
          <div className="color-input-row">
            <input
              id={`${idPrefix}-style-color`}
              type="color"
              value={colorPickerValue}
              onChange={(event) => update({ color: event.target.value })}
            />
            <input
              type="text"
              aria-label="Color hex value"
              value={draft.color}
              maxLength={7}
              spellCheck={false}
              onChange={(event) => update({ color: event.target.value })}
            />
          </div>
        </div>

        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-style-background`}>
            Background color
          </label>
          <div className="color-input-row">
            <input
              id={`${idPrefix}-style-background`}
              type="color"
              value={backgroundPickerValue}
              onChange={(event) =>
                update({ background_color: event.target.value })
              }
            />
            <input
              type="text"
              aria-label="Background color hex value"
              value={draft.background_color}
              maxLength={7}
              spellCheck={false}
              onChange={(event) =>
                update({ background_color: event.target.value })
              }
            />
          </div>
        </div>

        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-style-font-family`}>Font family</label>
          <input
            id={`${idPrefix}-style-font-family`}
            type="text"
            value={draft.font_family}
            maxLength={200}
            onChange={(event) => update({ font_family: event.target.value })}
          />
        </div>

        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-style-font-size`}>Font size</label>
          <input
            id={`${idPrefix}-style-font-size`}
            type="number"
            min="6"
            max="72"
            step="any"
            value={draft.font_size}
            onChange={(event) => update({ font_size: event.target.value })}
          />
        </div>

        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-style-title`}>Title</label>
          <input
            id={`${idPrefix}-style-title`}
            type="text"
            value={draft.title}
            maxLength={200}
            onChange={(event) => update({ title: event.target.value })}
          />
        </div>

        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-style-x-title`}>X-axis title</label>
          <input
            id={`${idPrefix}-style-x-title`}
            type="text"
            value={draft.x_axis_title}
            maxLength={200}
            onChange={(event) =>
              update({ x_axis_title: event.target.value })
            }
          />
        </div>

        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-style-y-title`}>Y-axis title</label>
          <input
            id={`${idPrefix}-style-y-title`}
            type="text"
            value={draft.y_axis_title}
            maxLength={200}
            onChange={(event) =>
              update({ y_axis_title: event.target.value })
            }
          />
        </div>

        {showPointControls && (
          <>
            <div className="graph-style-field">
              <label htmlFor={`${idPrefix}-style-point-shape`}>
                Point shape
              </label>
              <select
                id={`${idPrefix}-style-point-shape`}
                value={draft.point_shape}
                onChange={(event) =>
                  update({
                    point_shape: event.target.value as GraphPointShape,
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

            <div className="graph-style-field">
              <label htmlFor={`${idPrefix}-style-point-size`}>Point size</label>
              <input
                id={`${idPrefix}-style-point-size`}
                type="number"
                min="1"
                max="50"
                step="any"
                value={draft.point_size}
                onChange={(event) =>
                  update({ point_size: event.target.value })
                }
              />
            </div>
          </>
        )}

        {showLineWidth && (
          <div className="graph-style-field">
            <label htmlFor={`${idPrefix}-style-line-width`}>Line width</label>
            <input
              id={`${idPrefix}-style-line-width`}
              type="number"
              min="0.5"
              max="10"
              step="any"
              value={draft.line_width}
              onChange={(event) =>
                update({ line_width: event.target.value })
              }
            />
          </div>
        )}
      </div>

      <div className="graph-style-actions">
        <button type="button" className="secondary" onClick={onReset}>
          Reset style
        </button>
      </div>
    </fieldset>
  );
}
