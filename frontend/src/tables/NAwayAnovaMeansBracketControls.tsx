import type { ColumnSpec } from "../api/client";
import { columnTitle, type GraphDraft } from "./nWayAnovaMeansGraphDraft";

export default function NAwayAnovaMeansBracketControls({
  showBrackets,
  onlySignificant,
  alphaDraft,
  marginOption,
  factorIndices,
  bracketByColumns,
  columns,
  onDraftChange,
}: {
  showBrackets: boolean;
  onlySignificant: boolean;
  alphaDraft: string;
  marginOption: number[] | null;
  factorIndices: number[];
  bracketByColumns: number[];
  columns: ColumnSpec[];
  onDraftChange: (patch: Partial<GraphDraft>) => void;
}) {
  return (
    <fieldset className="logistic-reference-levels">
      <legend>Comparison brackets</legend>
      <div className="table-form-row descriptive-controls">
        <div>
          <label htmlFor="n-way-anova-means-graph-brackets" className="inline-check">
            <input
              id="n-way-anova-means-graph-brackets"
              type="checkbox"
              checked={showBrackets}
              onChange={(event) => onDraftChange({ showBracketsDraft: event.target.checked })}
            />{" "}
            Show comparison brackets
          </label>
        </div>
        <div>
          <label htmlFor="n-way-anova-means-graph-only-significant" className="inline-check">
            <input
              id="n-way-anova-means-graph-only-significant"
              type="checkbox"
              checked={onlySignificant}
              disabled={!showBrackets}
              onChange={(event) =>
                onDraftChange({ onlySignificantDraft: event.target.checked })
              }
            />{" "}
            Only significant comparisons
          </label>
        </div>
        <div>
          <label htmlFor="n-way-anova-means-graph-alpha">Alpha</label>
          <input
            id="n-way-anova-means-graph-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={alphaDraft}
            disabled={!showBrackets}
            onChange={(event) => onDraftChange({ alphaDraft: event.target.value })}
          />
        </div>
      </div>
      {showBrackets && marginOption !== null && marginOption.length > 1 && (
        <div>
          <span className="muted">
            Compare within each level of (leave all unchecked for all pairs):
          </span>
          {marginOption.map((position) => {
            const columnIndex = factorIndices[position];
            return (
              <label key={columnIndex} className="checkbox-row">
                <input
                  type="checkbox"
                  checked={bracketByColumns.includes(columnIndex)}
                  onChange={() =>
                    onDraftChange({
                      bracketByColumns: bracketByColumns.includes(columnIndex)
                        ? bracketByColumns.filter((index) => index !== columnIndex)
                        : [...bracketByColumns, columnIndex],
                    })
                  }
                />
                {columnTitle(columns, columnIndex)}
              </label>
            );
          })}
        </div>
      )}
      <p className="muted">
        Brackets use Holm-adjusted comparisons of the plotted margin. Checked factors
        group simple effects; labels are stars at the chosen alpha, or ns when all
        comparisons are shown.
      </p>
    </fieldset>
  );
}
