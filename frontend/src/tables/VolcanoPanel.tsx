import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeVolcanoGraph,
  exportVolcanoGraph,
  getVolcanoGraphSettings,
  saveVolcanoGraphSettings,
  type Alternative,
  type ComparisonMode,
  type MultipleTAdjustment,
  type MultipleTParams,
  type MultipleTTest,
  type VolcanoEffectMetric,
  type VolcanoGraphParams,
  type VolcanoGraphStyle,
  type VolcanoPValueType,
} from "../api/client";
import {
  confidencePercentDraft,
  DEFAULT_VOLCANO_STYLE,
  errorMessage,
  formatPercent,
  type GraphStyleDraft,
  isValidHexColor,
  parseGraphStyleDraft,
  styleToDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_ANALYSIS: MultipleTParams = {
  test: "student_t",
  comparison_mode: "all_pairs",
  control_group: 0,
  alternative: "two-sided",
  confidence_level: 0.95,
  alpha: 0.05,
  adjustment: "benjamini_hochberg",
};

const DEFAULT_PARAMS: VolcanoGraphParams = {
  analysis: DEFAULT_ANALYSIS,
  effect_metric: "mean_difference",
  p_value_type: "adjusted",
  alpha: 0.05,
  effect_threshold: 0,
  show_labels: true,
  style: DEFAULT_VOLCANO_STYLE,
};

const SETTINGS_FALLBACK = "Saved volcano settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The volcano settings could not be saved.";

interface DraftParams {
  test: MultipleTTest;
  comparisonMode: ComparisonMode;
  controlGroup: string;
  alternative: Alternative;
  confidencePercent: string;
  analysisAlpha: string;
  adjustment: MultipleTAdjustment;
  effectMetric: VolcanoEffectMetric;
  pValueType: VolcanoPValueType;
  alpha: string;
  effectThreshold: string;
  showLabels: boolean;
  downColor: string;
  nonSignificantColor: string;
}

function draftFromParams(params: VolcanoGraphParams): DraftParams {
  return {
    test: params.analysis.test,
    comparisonMode: params.analysis.comparison_mode,
    controlGroup: String(params.analysis.control_group),
    alternative: params.analysis.alternative,
    confidencePercent: confidencePercentDraft(params.analysis.confidence_level),
    analysisAlpha: String(params.analysis.alpha),
    adjustment: params.analysis.adjustment,
    effectMetric: params.effect_metric,
    pValueType: params.p_value_type,
    alpha: String(params.alpha),
    effectThreshold: String(params.effect_threshold),
    showLabels: params.show_labels,
    downColor: params.style.down_color,
    nonSignificantColor: params.style.non_significant_color,
  };
}

function effectMetricLabel(metric: VolcanoEffectMetric): string {
  return metric === "mean_difference" ? "mean difference" : "Cohen's d";
}

export default function VolcanoPanel({
  tableId,
  revision,
  readOnly,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const settingsQuery = useQuery({
    queryKey: ["volcano-graph-settings", tableId],
    queryFn: () => getVolcanoGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Volcano plot</h2>
        <p className="muted">Loading volcano settings…</p>
      </section>
    );
  }

  return (
    <VolcanoPanelContent
      key={tableId}
      tableId={tableId}
      revision={revision}
      readOnly={readOnly}
      initialParams={settingsQuery.data?.params ?? DEFAULT_PARAMS}
      settingsLoadError={
        settingsQuery.isError
          ? errorMessage(settingsQuery.error, SETTINGS_FALLBACK)
          : null
      }
    />
  );
}

function VolcanoPanelContent({
  tableId,
  revision,
  readOnly,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  initialParams: VolcanoGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<DraftParams>(() => draftFromParams(initialParams));
  const [applied, setApplied] = useState<VolcanoGraphParams>(initialParams);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["volcano-graph", tableId, revision, applied],
    queryFn: () => computeVolcanoGraph(tableId, applied),
  });

  const groups = resultQuery.data?.groups ?? [
    { group_index: 0, title: "Group 1", column_indices: [0] },
  ];

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const controlGroup = Number(draft.controlGroup);
    const confidencePercent = Number(draft.confidencePercent);
    const analysisAlpha = Number(draft.analysisAlpha);
    const alpha = Number(draft.alpha);
    const effectThreshold = Number(draft.effectThreshold);
    if (!Number.isInteger(controlGroup) || controlGroup < 0) {
      setFormError("Choose a valid control group.");
      return;
    }
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    if (!Number.isFinite(analysisAlpha) || analysisAlpha <= 0 || analysisAlpha >= 1) {
      setFormError("Analysis alpha must be between 0 and 1 (exclusive).");
      return;
    }
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Volcano alpha must be between 0 and 1 (exclusive).");
      return;
    }
    if (!Number.isFinite(effectThreshold)) {
      setFormError("Effect threshold must be a finite number.");
      return;
    }
    if (!isValidHexColor(draft.downColor)) {
      setFormError("Down color must be a six-digit hex color like #2f6f9f.");
      return;
    }
    if (!isValidHexColor(draft.nonSignificantColor)) {
      setFormError(
        "Non-significant color must be a six-digit hex color like #9aa5b1.",
      );
      return;
    }
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const style: VolcanoGraphStyle = {
      ...parsedStyle.style,
      down_color: draft.downColor,
      non_significant_color: draft.nonSignificantColor,
    };
    const nextParams: VolcanoGraphParams = {
      analysis: {
        test: draft.test,
        comparison_mode: draft.comparisonMode,
        control_group: controlGroup,
        alternative: draft.alternative,
        confidence_level: confidencePercent / 100,
        alpha: analysisAlpha,
        adjustment: draft.adjustment,
      },
      effect_metric: draft.effectMetric,
      p_value_type: draft.pValueType,
      alpha,
      effect_threshold: effectThreshold,
      show_labels: draft.showLabels,
      style,
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveVolcanoGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["volcano-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(styleToDraft(DEFAULT_VOLCANO_STYLE));
    setDraft((current) => ({
      ...current,
      downColor: DEFAULT_VOLCANO_STYLE.down_color,
      nonSignificantColor: DEFAULT_VOLCANO_STYLE.non_significant_color,
    }));
  };

  const data = resultQuery.data;

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>Volcano plot</h2>
          <p className="muted">
            Built on the server from the current table by running multiple unpaired t
            tests and plotting each comparison&apos;s effect size against
            -log10(p-value). Points are split into significant up, significant down, and
            non-significant comparisons; dashed lines mark the selected thresholds.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
        <h3>Analysis</h3>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="volcano-analysis-test">Test</label>
            <select
              id="volcano-analysis-test"
              value={draft.test}
              onChange={(event) =>
                setDraft({ ...draft, test: event.target.value as MultipleTTest })
              }
            >
              <option value="student_t">Student two-sample t test</option>
              <option value="welch_t">Welch two-sample t test</option>
            </select>
          </div>
          <div>
            <label htmlFor="volcano-comparison-mode">Comparisons</label>
            <select
              id="volcano-comparison-mode"
              value={draft.comparisonMode}
              onChange={(event) =>
                setDraft({
                  ...draft,
                  comparisonMode: event.target.value as ComparisonMode,
                })
              }
            >
              <option value="all_pairs">All pairs</option>
              <option value="vs_control">Each group vs control</option>
            </select>
          </div>
          {draft.comparisonMode === "vs_control" && (
            <div>
              <label htmlFor="volcano-control-group">Control group</label>
              <select
                id="volcano-control-group"
                value={draft.controlGroup}
                onChange={(event) =>
                  setDraft({ ...draft, controlGroup: event.target.value })
                }
              >
                {groups.map((group) => (
                  <option key={group.group_index} value={String(group.group_index)}>
                    {group.title}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div>
            <label htmlFor="volcano-alternative">Alternative</label>
            <select
              id="volcano-alternative"
              value={draft.alternative}
              onChange={(event) =>
                setDraft({ ...draft, alternative: event.target.value as Alternative })
              }
            >
              <option value="two-sided">Two-sided</option>
              <option value="greater">Greater (A &gt; B)</option>
              <option value="less">Less (A &lt; B)</option>
            </select>
          </div>
          <div>
            <label htmlFor="volcano-adjustment">Adjustment</label>
            <select
              id="volcano-adjustment"
              value={draft.adjustment}
              onChange={(event) =>
                setDraft({
                  ...draft,
                  adjustment: event.target.value as MultipleTAdjustment,
                })
              }
            >
              <option value="benjamini_hochberg">Benjamini-Hochberg (FDR)</option>
              <option value="benjamini_krieger_yekutieli">
                Benjamini-Krieger-Yekutieli (adaptive FDR)
              </option>
              <option value="bonferroni">Bonferroni (FWER)</option>
            </select>
          </div>
          <div>
            <label htmlFor="volcano-confidence">Confidence level (%)</label>
            <input
              id="volcano-confidence"
              type="number"
              min="0.01"
              max="99.99"
              step="any"
              value={draft.confidencePercent}
              onChange={(event) =>
                setDraft({ ...draft, confidencePercent: event.target.value })
              }
            />
          </div>
          <div>
            <label htmlFor="volcano-analysis-alpha">Analysis alpha</label>
            <input
              id="volcano-analysis-alpha"
              type="number"
              min="0.0001"
              max="0.9999"
              step="any"
              value={draft.analysisAlpha}
              onChange={(event) =>
                setDraft({ ...draft, analysisAlpha: event.target.value })
              }
            />
          </div>
        </div>

        <h3>Volcano plot</h3>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="volcano-effect-metric">Effect size</label>
            <select
              id="volcano-effect-metric"
              value={draft.effectMetric}
              onChange={(event) =>
                setDraft({
                  ...draft,
                  effectMetric: event.target.value as VolcanoEffectMetric,
                })
              }
            >
              <option value="mean_difference">Mean difference</option>
              <option value="cohens_d">Cohen&apos;s d</option>
            </select>
          </div>
          <div>
            <label htmlFor="volcano-p-type">P value</label>
            <select
              id="volcano-p-type"
              value={draft.pValueType}
              onChange={(event) =>
                setDraft({
                  ...draft,
                  pValueType: event.target.value as VolcanoPValueType,
                })
              }
            >
              <option value="adjusted">Adjusted p</option>
              <option value="raw">Raw p</option>
            </select>
          </div>
          <div>
            <label htmlFor="volcano-alpha">Significance alpha</label>
            <input
              id="volcano-alpha"
              type="number"
              min="0.0001"
              max="0.9999"
              step="any"
              value={draft.alpha}
              onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
            />
          </div>
          <div>
            <label htmlFor="volcano-threshold">Effect threshold (reference lines)</label>
            <input
              id="volcano-threshold"
              type="number"
              step="any"
              value={draft.effectThreshold}
              onChange={(event) =>
                setDraft({ ...draft, effectThreshold: event.target.value })
              }
            />
          </div>
          <div>
            <label htmlFor="volcano-labels" className="inline-check">
              <input
                id="volcano-labels"
                type="checkbox"
                checked={draft.showLabels}
                onChange={(event) =>
                  setDraft({ ...draft, showLabels: event.target.checked })
                }
              />
              Show comparison labels
            </label>
          </div>
        </div>

        <GraphStyleControls
          idPrefix="volcano-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={resetStyle}
          showPointControls
        />

        <fieldset className="graph-style-controls">
          <legend>Volcano colors</legend>
          <div className="graph-style-grid">
            <div className="graph-style-field">
              <label htmlFor="volcano-down-color">Down color</label>
              <input
                id="volcano-down-color"
                type="color"
                value={isValidHexColor(draft.downColor) ? draft.downColor : "#000000"}
                onChange={(event) =>
                  setDraft({ ...draft, downColor: event.target.value })
                }
              />
            </div>
            <div className="graph-style-field">
              <label htmlFor="volcano-neutral-color">Non-significant color</label>
              <input
                id="volcano-neutral-color"
                type="color"
                value={
                  isValidHexColor(draft.nonSignificantColor)
                    ? draft.nonSignificantColor
                    : "#000000"
                }
                onChange={(event) =>
                  setDraft({ ...draft, nonSignificantColor: event.target.value })
                }
              />
            </div>
          </div>
        </fieldset>

        <div className="graph-form-actions">
          <button type="submit" disabled={savingSettings}>
            {savingSettings ? "Saving settings…" : "Update volcano plot"}
          </button>
        </div>
      </form>)}

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating volcano plot…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: {effectMetricLabel(data.params.effect_metric)},{" "}
            {data.params.p_value_type} p-value, significance alpha {data.params.alpha},
            effect threshold {data.params.effect_threshold}, labels{" "}
            {data.params.show_labels ? "on" : "off"}, analysis{" "}
            {data.params.analysis.test === "student_t" ? "Student" : "Welch"} t test,
            comparison mode {data.params.analysis.comparison_mode}, confidence level{" "}
            {formatPercent(data.params.analysis.confidence_level)}, analysis alpha{" "}
            {data.params.analysis.alpha}.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) => exportVolcanoGraph(tableId, data.params, params)}
          />
          {data.notes.length > 0 && (
            <ul className="descriptive-notes">
              {data.notes.map((note, index) => (
                <li key={index}>{note}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
