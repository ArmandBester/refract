import type { ReactNode } from "react";

import type {
  AreaUnderCurveResult,
  BlandAltmanResult,
  CompareSlopesInterceptsResult,
  ContingencyResult,
  CoxResult,
  DemingRegressionResult,
  DescriptiveResult,
  DunnPosthocResult,
  DunnettResult,
  DunnettT3Result,
  FisherLSDResult,
  FriedmanResult,
  GamesHowellResult,
  GlobalNonlinearModelComparisonResult,
  HolmSidakResult,
  KruskalWallisResult,
  MultipleLinearRegressionResult,
  MultipleTResult,
  NestedResult,
  NWayAnovaComparisonsResult,
  NWayAnovaMeansResult,
  NWayAnovaResult,
  NemenyiResult,
  NewmanKeulsResult,
  NonlinearModelComparisonResult,
  NonlinearParameterComparisonResult,
  NonlinearRegressionResult,
  OneSampleResult,
  OneWayAnovaResult,
  PartsOfWholeResult,
  PcaResult,
  PoissonRegressionResult,
  RepeatedMeasuresAnovaResult,
  RepeatedMeasuresMixedModelResult,
  RepeatedMeasuresPosthocResult,
  RepeatedMeasuresSimpleEffectsResult,
  RepeatedMeasuresTwoWayAnovaResult,
  RocResult,
  RoutResult,
  SimpleLinearRegressionResult,
  SurvivalResult,
  TamhaneT2Result,
  TrendTestResult,
  TukeyHsdResult,
  TwoGroupResult,
  TwoWayAnovaResult,
} from "../api/client";
import AreaUnderCurveResultView from "./AreaUnderCurveResultView";
import BlandAltmanResultView from "./BlandAltmanResultView";
import CompareSlopesInterceptsResultView from "./CompareSlopesInterceptsResultView";
import ContingencyResultView from "./ContingencyResultView";
import CoxResultView from "./CoxResultView";
import DemingRegressionResultView from "./DemingRegressionResultView";
import DescriptiveResultView from "./DescriptiveResultView";
import DunnPosthocResultView from "./DunnPosthocResultView";
import DunnettResultView from "./DunnettResultView";
import DunnettT3ResultView from "./DunnettT3ResultView";
import FisherLSDResultView from "./FisherLSDResultView";
import FriedmanResultView from "./FriedmanResultView";
import GamesHowellResultView from "./GamesHowellResultView";
import GlobalNonlinearModelComparisonResultView from "./GlobalNonlinearModelComparisonResultView";
import HolmSidakResultView from "./HolmSidakResultView";
import KruskalWallisResultView from "./KruskalWallisResultView";
import MultipleLinearRegressionResultView from "./MultipleLinearRegressionResultView";
import MultipleTTestResultView from "./MultipleTTestResultView";
import NestedResultView from "./NestedResultView";
import NAwayAnovaComparisonsResultView from "./NAwayAnovaComparisonsResultView";
import NAwayAnovaMeansResultView from "./NAwayAnovaMeansResultView";
import NAwayAnovaResultView from "./NAwayAnovaResultView";
import NemenyiResultView from "./NemenyiResultView";
import NewmanKeulsResultView from "./NewmanKeulsResultView";
import NonlinearModelComparisonResultView from "./NonlinearModelComparisonResultView";
import NonlinearParameterComparisonResultView from "./NonlinearParameterComparisonResultView";
import NonlinearRegressionResultView from "./NonlinearRegressionResultView";
import OneSampleResultView from "./OneSampleResultView";
import OneWayAnovaResultView from "./OneWayAnovaResultView";
import PartsOfWholeResultView from "./PartsOfWholeResultView";
import PcaResultView from "./PcaResultView";
import PoissonRegressionResultView from "./PoissonRegressionResultView";
import RepeatedMeasuresAnovaResultView from "./RepeatedMeasuresAnovaResultView";
import RepeatedMeasuresMixedModelResultView from "./RepeatedMeasuresMixedModelResultView";
import RepeatedMeasuresPosthocResultView from "./RepeatedMeasuresPosthocResultView";
import RepeatedMeasuresSimpleEffectsResultView from "./RepeatedMeasuresSimpleEffectsResultView";
import RepeatedMeasuresTwoWayAnovaResultView from "./RepeatedMeasuresTwoWayAnovaResultView";
import RocResultView from "./RocResultView";
import RoutResultView from "./RoutResultView";
import SimpleLinearRegressionResultView from "./SimpleLinearRegressionResultView";
import SurvivalResultView from "./SurvivalResultView";
import TamhaneT2ResultView from "./TamhaneT2ResultView";
import TrendTestResultView from "./TrendTestResultView";
import TukeyHsdResultView from "./TukeyHsdResultView";
import TwoGroupResultView from "./TwoGroupResultView";
import TwoWayAnovaResultView from "./TwoWayAnovaResultView";

const VIEWS: Record<string, (result: unknown) => ReactNode> = {
  descriptive: (result) => <DescriptiveResultView result={result as DescriptiveResult} />,
  "one-sample": (result) => <OneSampleResultView result={result as OneSampleResult} />,
  contingency: (result) => <ContingencyResultView result={result as ContingencyResult} />,
  survival: (result) => <SurvivalResultView result={result as SurvivalResult} />,
  "parts-of-whole": (result) => (
    <PartsOfWholeResultView result={result as PartsOfWholeResult} />
  ),
  cox: (result) => <CoxResultView result={result as CoxResult} />,
  roc: (result) => <RocResultView result={result as RocResult} />,
  "area-under-curve": (result) => (
    <AreaUnderCurveResultView result={result as AreaUnderCurveResult} />
  ),
  "bland-altman": (result) => (
    <BlandAltmanResultView result={result as BlandAltmanResult} />
  ),
  rout: (result) => <RoutResultView result={result as RoutResult} />,
  "two-group": (result) => <TwoGroupResultView result={result as TwoGroupResult} />,
  "multiple-t-tests": (result) => (
    <MultipleTTestResultView result={result as MultipleTResult} />
  ),
  nested: (result) => <NestedResultView result={result as NestedResult} />,
  "one-way-anova": (result) => <OneWayAnovaResultView result={result as OneWayAnovaResult} />,
  "tukey-hsd": (result) => <TukeyHsdResultView result={result as TukeyHsdResult} />,
  "games-howell": (result) => (
    <GamesHowellResultView result={result as GamesHowellResult} />
  ),
  "tamhane-t2": (result) => <TamhaneT2ResultView result={result as TamhaneT2Result} />,
  dunnett: (result) => <DunnettResultView result={result as DunnettResult} />,
  "kruskal-wallis": (result) => (
    <KruskalWallisResultView result={result as KruskalWallisResult} />
  ),
  friedman: (result) => <FriedmanResultView result={result as FriedmanResult} />,
  nemenyi: (result) => <NemenyiResultView result={result as NemenyiResult} />,
  "dunn-posthoc": (result) => (
    <DunnPosthocResultView result={result as DunnPosthocResult} />
  ),
  "two-way-anova": (result) => <TwoWayAnovaResultView result={result as TwoWayAnovaResult} />,
  "n-way-anova": (result) => <NAwayAnovaResultView result={result as NWayAnovaResult} />,
  "n-way-anova-means": (result) => (
    <NAwayAnovaMeansResultView result={result as NWayAnovaMeansResult} />
  ),
  "n-way-anova-comparisons": (result) => (
    <NAwayAnovaComparisonsResultView result={result as NWayAnovaComparisonsResult} />
  ),
  "repeated-measures-anova": (result) => (
    <RepeatedMeasuresAnovaResultView result={result as RepeatedMeasuresAnovaResult} />
  ),
  "repeated-measures-two-way-anova": (result) => (
    <RepeatedMeasuresTwoWayAnovaResultView
      result={result as RepeatedMeasuresTwoWayAnovaResult}
    />
  ),
  "repeated-measures-simple-effects": (result) => (
    <RepeatedMeasuresSimpleEffectsResultView
      result={result as RepeatedMeasuresSimpleEffectsResult}
    />
  ),
  "repeated-measures-posthoc": (result) => (
    <RepeatedMeasuresPosthocResultView result={result as RepeatedMeasuresPosthocResult} />
  ),
  "repeated-measures-mixed-model": (result) => (
    <RepeatedMeasuresMixedModelResultView
      result={result as RepeatedMeasuresMixedModelResult}
    />
  ),
  "simple-linear-regression": (result) => (
    <SimpleLinearRegressionResultView result={result as SimpleLinearRegressionResult} />
  ),
  "deming-regression": (result) => (
    <DemingRegressionResultView result={result as DemingRegressionResult} />
  ),
  "compare-slopes-intercepts": (result) => (
    <CompareSlopesInterceptsResultView result={result as CompareSlopesInterceptsResult} />
  ),
  "multiple-linear-regression": (result) => (
    <MultipleLinearRegressionResultView result={result as MultipleLinearRegressionResult} />
  ),
  pca: (result) => <PcaResultView result={result as PcaResult} />,
  "poisson-regression": (result) => (
    <PoissonRegressionResultView result={result as PoissonRegressionResult} />
  ),
  "nonlinear-regression": (result) => (
    <NonlinearRegressionResultView result={result as NonlinearRegressionResult} />
  ),
  "nonlinear-model-comparison": (result) => (
    <NonlinearModelComparisonResultView
      result={result as NonlinearModelComparisonResult}
    />
  ),
  "nonlinear-parameter-comparison": (result) => (
    <NonlinearParameterComparisonResultView
      result={result as NonlinearParameterComparisonResult}
    />
  ),
  "global-nonlinear-model-comparison": (result) => (
    <GlobalNonlinearModelComparisonResultView
      result={result as GlobalNonlinearModelComparisonResult}
    />
  ),
  "trend-test": (result) => <TrendTestResultView result={result as TrendTestResult} />,
  "newman-keuls": (result) => (
    <NewmanKeulsResultView result={result as NewmanKeulsResult} />
  ),
  "fisher-lsd": (result) => <FisherLSDResultView result={result as FisherLSDResult} />,
  "holm-sidak": (result) => <HolmSidakResultView result={result as HolmSidakResult} />,
  "dunnett-t3": (result) => <DunnettT3ResultView result={result as DunnettT3Result} />,
};

export function renderSavedResult(key: string, result: unknown): ReactNode | null {
  const render = VIEWS[key];
  return render ? render(result) : null;
}
