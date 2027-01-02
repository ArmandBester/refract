import { useQuery } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ApiError, getTable, type ColumnSpec } from "../api/client";
import BlandAltmanGraphPanel from "./BlandAltmanGraphPanel";
import AreaUnderCurvePanel from "./AreaUnderCurvePanel";
import AucGraphPanel from "./AucGraphPanel";
import BlandAltmanPanel from "./BlandAltmanPanel";
import CompareSlopesInterceptsPanel from "./CompareSlopesInterceptsPanel";
import DemingRegressionPanel from "./DemingRegressionPanel";
import DescriptivePanel from "./DescriptivePanel";
import DunnPosthocPanel from "./DunnPosthocPanel";
import FriedmanPanel from "./FriedmanPanel";
import NemenyiPanel from "./NemenyiPanel";
import RepeatedMeasuresAnovaPanel from "./RepeatedMeasuresAnovaPanel";
import RepeatedMeasuresMixedModelPanel from "./RepeatedMeasuresMixedModelPanel";
import NestedPanel from "./NestedPanel";
import NestedGraphPanel from "./NestedGraphPanel";
import RepeatedMeasuresPosthocPanel from "./RepeatedMeasuresPosthocPanel";
import RepeatedMeasuresSimpleEffectsPanel from "./RepeatedMeasuresSimpleEffectsPanel";
import RepeatedMeasuresTwoWayAnovaPanel from "./RepeatedMeasuresTwoWayAnovaPanel";
import TwoWayAnovaPanel from "./TwoWayAnovaPanel";
import DunnettPanel from "./DunnettPanel";
import GamesHowellPanel from "./GamesHowellPanel";
import GraphPanel from "./GraphPanel";
import GroupedGraphPanel from "./GroupedGraphPanel";
import ContingencyGraphPanel from "./ContingencyGraphPanel";
import ContingencyPanel from "./ContingencyPanel";
import CoxPanel from "./CoxPanel";
import PieGraphPanel from "./PieGraphPanel";
import RocGraphPanel from "./RocGraphPanel";
import RocPanel from "./RocPanel";
import PartsOfWholePanel from "./PartsOfWholePanel";
import SurvivalGraphPanel from "./SurvivalGraphPanel";
import SurvivalPanel from "./SurvivalPanel";
import KruskalWallisPanel from "./KruskalWallisPanel";
import MultipleTTestPanel from "./MultipleTTestPanel";
import OneSamplePanel from "./OneSamplePanel";
import OneWayAnovaPanel from "./OneWayAnovaPanel";
import TwoGroupPanel from "./TwoGroupPanel";
import RoutPanel from "./RoutPanel";
import ReshapePanel from "./ReshapePanel";
import SavedAnalysesSection from "./SavedAnalysesSection";
import SubsetPanel from "./SubsetPanel";
import ValueReshapePanel from "./ValueReshapePanel";
import TableEditor from "./TableEditor";
import FisherLSDPanel from "./FisherLSDPanel";
import HolmSidakPanel from "./HolmSidakPanel";
import DunnettT3Panel from "./DunnettT3Panel";
import TamhaneT2Panel from "./TamhaneT2Panel";
import TukeyHsdPanel from "./TukeyHsdPanel";
import TrendTestPanel from "./TrendTestPanel";
import NewmanKeulsPanel from "./NewmanKeulsPanel";
import VolcanoPanel from "./VolcanoPanel";
import MultipleLinearRegressionPanel from "./MultipleLinearRegressionPanel";
import LogisticRegressionPanel from "./LogisticRegressionPanel";
import PoissonRegressionPanel from "./PoissonRegressionPanel";
import NAwayAnovaPanel from "./NAwayAnovaPanel";
import NAwayAnovaMeansPanel from "./NAwayAnovaMeansPanel";
import NAwayAnovaMeansGraphPanel from "./NAwayAnovaMeansGraphPanel";
import NAwayAnovaComparisonsPanel from "./NAwayAnovaComparisonsPanel";
import PcaPanel from "./PcaPanel";
import GlobalNonlinearModelComparisonPanel from "./GlobalNonlinearModelComparisonPanel";
import NonlinearModelComparisonPanel from "./NonlinearModelComparisonPanel";
import NonlinearParameterComparisonPanel from "./NonlinearParameterComparisonPanel";
import NonlinearRegressionPanel from "./NonlinearRegressionPanel";
import SimpleLinearRegressionPanel from "./SimpleLinearRegressionPanel";
import XyGraphPanel from "./XyGraphPanel";
import BubbleGraphPanel from "./BubbleGraphPanel";

const KIND_LABELS = {
  column: "Column",
  xy: "XY",
  grouped: "Grouped",
  contingency: "Contingency",
  survival: "Survival",
  parts_of_whole: "Parts of whole",
  multiple_variables: "Multiple variables",
} as const;

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

export default function TablePage() {
  const { id = "" } = useParams();
  const tableQuery = useQuery({
    queryKey: ["tables", id],
    queryFn: () => getTable(id),
  });
  const [revision, setRevision] = useState(0);
  const handleSaved = useCallback(() => setRevision((value) => value + 1), []);
  const [structure, setStructure] = useState<{
    tableId: number;
    columns: ColumnSpec[];
    rowCount: number;
  } | null>(null);
  const tableId = tableQuery.data?.id;
  const handleStructureChange = useCallback(
    (columns: ColumnSpec[], rowCount: number) => {
      if (tableId === undefined) return;
      setStructure({ tableId, columns, rowCount });
    },
    [tableId],
  );

  if (tableQuery.isLoading) return <p>Loading table…</p>;
  if (tableQuery.isError) {
    return (
      <div className="stack">
        <p className="error">{errorMessage(tableQuery.error)}</p>
        <Link to="/">Back to projects</Link>
      </div>
    );
  }

  const table = tableQuery.data!;
  const currentColumns =
    structure?.tableId === table.id ? structure.columns : table.columns;
  const currentRowCount =
    structure?.tableId === table.id ? structure.rowCount : table.rows.length;
  const columnsSignature = JSON.stringify(currentColumns);
  const xColumnCount = currentColumns.filter((column) => column.role === "x").length;
  const yColumnCount = currentColumns.filter((column) => column.role === "y").length;
  const contingencyColumnTitles = currentColumns
    .filter((column) => column.role === "value")
    .map((column, index) => column.title.trim() || `Column ${index + 1}`);

  return (
    <div className="stack">
      <p>
        <Link to={`/projects/${table.project_id}`}>← Back to project</Link>
      </p>
      <div>
        <h1>{table.name}</h1>
        <p className="muted">
          {KIND_LABELS[table.kind]} table · {currentRowCount} rows × {currentColumns.length}{" "}
          columns
        </p>
      </div>
      <TableEditor
        key={table.id}
        initialTable={table}
        onSaved={handleSaved}
        onStructureChange={handleStructureChange}
      />
      <SavedAnalysesSection tableId={table.id} revision={revision} />
      <SubsetPanel
        key={`subset:${table.id}:${columnsSignature}`}
        tableId={table.id}
        projectId={table.project_id}
        tableName={table.name}
        columns={currentColumns}
        rowCount={currentRowCount}
      />
      <ReshapePanel
        key={`reshape:${table.id}:${columnsSignature}`}
        tableId={table.id}
        projectId={table.project_id}
        tableName={table.name}
        columns={currentColumns}
      />
      <ValueReshapePanel
        key={`values:${table.id}:${columnsSignature}`}
        tableId={table.id}
        projectId={table.project_id}
        tableName={table.name}
        columns={currentColumns}
      />
      {table.kind === "column" ? (
        <>
          <GraphPanel tableId={table.id} revision={revision} />
          <DescriptivePanel tableId={table.id} revision={revision} />
          {table.entry_mode !== "summary" && (
            <>
              <OneSamplePanel tableId={table.id} revision={revision} />
              <TwoGroupPanel tableId={table.id} revision={revision} />
              <RocGraphPanel tableId={table.id} revision={revision} />
              <RocPanel tableId={table.id} revision={revision} />
              <MultipleTTestPanel tableId={table.id} revision={revision} />
              <OneWayAnovaPanel tableId={table.id} revision={revision} />
              <TukeyHsdPanel tableId={table.id} revision={revision} />
              <TrendTestPanel tableId={table.id} revision={revision} />
              <NewmanKeulsPanel tableId={table.id} revision={revision} />
              <GamesHowellPanel tableId={table.id} revision={revision} />
              <TamhaneT2Panel tableId={table.id} revision={revision} />
              <FisherLSDPanel tableId={table.id} revision={revision} />
              <HolmSidakPanel tableId={table.id} revision={revision} />
              <DunnettT3Panel tableId={table.id} revision={revision} />
              <DunnettPanel tableId={table.id} revision={revision} />
              <KruskalWallisPanel tableId={table.id} revision={revision} />
              <DunnPosthocPanel tableId={table.id} revision={revision} />
              <VolcanoPanel tableId={table.id} revision={revision} />
              <RoutPanel tableId={table.id} revision={revision} />
            </>
          )}
        </>
      ) : table.kind === "xy" ? (
        <>
          {xColumnCount === 1 && (
            <SimpleLinearRegressionPanel tableId={table.id} revision={revision} />
          )}
          {xColumnCount === 1 && (
            <AreaUnderCurvePanel tableId={table.id} revision={revision} />
          )}
          {xColumnCount === 1 && (
            <AucGraphPanel tableId={table.id} revision={revision} />
          )}
          {xColumnCount === 1 && yColumnCount === 1 && (
            <DemingRegressionPanel tableId={table.id} revision={revision} />
          )}
          {xColumnCount === 1 && yColumnCount === 1 && (
            <BlandAltmanGraphPanel tableId={table.id} revision={revision} />
          )}
          {xColumnCount === 1 && yColumnCount === 1 && (
            <BlandAltmanPanel tableId={table.id} revision={revision} />
          )}
          {xColumnCount === 1 && yColumnCount === 2 && (
            <CompareSlopesInterceptsPanel tableId={table.id} revision={revision} />
          )}
          {xColumnCount === 1 && yColumnCount === 2 && (
            <NonlinearParameterComparisonPanel
              tableId={table.id}
              projectId={table.project_id}
              revision={revision}
            />
          )}
          {xColumnCount === 1 && (
            <NonlinearRegressionPanel
              tableId={table.id}
              projectId={table.project_id}
              revision={revision}
            />
          )}
          {xColumnCount === 1 && (
            <NonlinearModelComparisonPanel
              tableId={table.id}
              projectId={table.project_id}
              revision={revision}
            />
          )}
          {xColumnCount === 1 && yColumnCount >= 2 && (
            <GlobalNonlinearModelComparisonPanel
              tableId={table.id}
              projectId={table.project_id}
              revision={revision}
              yCount={yColumnCount}
            />
          )}
          {xColumnCount >= 2 && (
            <MultipleLinearRegressionPanel tableId={table.id} revision={revision} />
          )}
          {xColumnCount === 1 && (
            <XyGraphPanel
              tableId={table.id}
              projectId={table.project_id}
              revision={revision}
            />
          )}
        </>
      ) : table.kind === "contingency" ? (
        <>
          <ContingencyGraphPanel
            tableId={table.id}
            revision={revision}
            rowCount={currentRowCount}
            columnTitles={contingencyColumnTitles}
          />
          <ContingencyPanel
            tableId={table.id}
            revision={revision}
            rowCount={currentRowCount}
            columnCount={contingencyColumnTitles.length}
          />
        </>
      ) : table.kind === "survival" ? (
        <>
          <SurvivalGraphPanel tableId={table.id} revision={revision} />
          <SurvivalPanel tableId={table.id} revision={revision} />
          <CoxPanel tableId={table.id} revision={revision} />
        </>
      ) : table.kind === "parts_of_whole" ? (
        <>
          <PieGraphPanel tableId={table.id} revision={revision} />
          <PartsOfWholePanel tableId={table.id} revision={revision} />
        </>
      ) : table.kind === "multiple_variables" ? (
        <>
          <LogisticRegressionPanel
            tableId={table.id}
            revision={revision}
            columns={currentColumns}
          />
          <PoissonRegressionPanel
            tableId={table.id}
            revision={revision}
            columns={currentColumns}
          />
          <NAwayAnovaPanel
            key={`n-way-anova:${table.id}:${columnsSignature}`}
            tableId={table.id}
            revision={revision}
            columns={currentColumns}
          />
          <NAwayAnovaMeansPanel
            key={`n-way-anova-means:${table.id}:${columnsSignature}`}
            tableId={table.id}
            revision={revision}
            columns={currentColumns}
          />
          <NAwayAnovaComparisonsPanel
            key={`n-way-anova-comparisons:${table.id}:${columnsSignature}`}
            tableId={table.id}
            revision={revision}
            columns={currentColumns}
          />
          <NAwayAnovaMeansGraphPanel
            key={`n-way-anova-means-graph:${table.id}:${columnsSignature}`}
            tableId={table.id}
            revision={revision}
            columns={currentColumns}
          />
          <BubbleGraphPanel
            key={`bubble-graph:${table.id}:${columnsSignature}`}
            tableId={table.id}
            revision={revision}
            columns={currentColumns}
          />
          <PcaPanel
            key={`pca:${table.id}:${columnsSignature}`}
            tableId={table.id}
            revision={revision}
            columns={currentColumns}
          />
        </>
      ) : (
        <>
          <GroupedGraphPanel tableId={table.id} revision={revision} />
          <TwoGroupPanel tableId={table.id} revision={revision} />
          <RocGraphPanel tableId={table.id} revision={revision} />
          <RocPanel tableId={table.id} revision={revision} />
          <MultipleTTestPanel tableId={table.id} revision={revision} />
          <OneWayAnovaPanel tableId={table.id} revision={revision} />
          <TukeyHsdPanel tableId={table.id} revision={revision} />
          <TrendTestPanel tableId={table.id} revision={revision} />
          <NewmanKeulsPanel tableId={table.id} revision={revision} />
          <GamesHowellPanel tableId={table.id} revision={revision} />
          <TamhaneT2Panel tableId={table.id} revision={revision} />
          <FisherLSDPanel tableId={table.id} revision={revision} />
          <HolmSidakPanel tableId={table.id} revision={revision} />
          <DunnettT3Panel tableId={table.id} revision={revision} />
          <DunnettPanel tableId={table.id} revision={revision} />
          <KruskalWallisPanel tableId={table.id} revision={revision} />
          <FriedmanPanel tableId={table.id} revision={revision} />
          <NemenyiPanel tableId={table.id} revision={revision} />
          <RepeatedMeasuresAnovaPanel tableId={table.id} revision={revision} />
          <RepeatedMeasuresTwoWayAnovaPanel tableId={table.id} revision={revision} />
          <RepeatedMeasuresSimpleEffectsPanel tableId={table.id} revision={revision} />
          <RepeatedMeasuresMixedModelPanel tableId={table.id} revision={revision} />
          <NestedPanel tableId={table.id} revision={revision} />
          <NestedGraphPanel tableId={table.id} revision={revision} />
          <RepeatedMeasuresPosthocPanel tableId={table.id} revision={revision} />
          <TwoWayAnovaPanel tableId={table.id} revision={revision} />
          <DunnPosthocPanel tableId={table.id} revision={revision} />
          <VolcanoPanel tableId={table.id} revision={revision} />
        </>
      )}
    </div>
  );
}
