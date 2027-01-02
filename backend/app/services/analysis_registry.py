"""Registry of statistical analyses available for saved-result snapshots."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.models import DataTable
from app.services import analyses as analysis_service
from app.stats.area_under_curve_models import AreaUnderCurveParams
from app.stats.bland_altman_models import BlandAltmanParams
from app.stats.compare_slopes_intercepts_models import CompareSlopesInterceptsParams
from app.stats.contingency import ContingencyParams
from app.stats.cox import CoxParams
from app.stats.deming_regression_models import DemingRegressionParams
from app.stats.descriptive import DescriptiveParams
from app.stats.dunn import DunnPosthocParams
from app.stats.dunnett import DunnettParams
from app.stats.dunnett_t3 import DunnettT3Params
from app.stats.fisher_lsd import FisherLSDParams
from app.stats.friedman import FriedmanParams
from app.stats.games_howell import GamesHowellParams
from app.stats.holm_sidak import HolmSidakParams
from app.stats.kruskal_wallis import KruskalWallisParams
from app.stats.logistic_regression_models import LogisticRegressionParams
from app.stats.multiple_linear_regression_models import MultipleLinearRegressionParams
from app.stats.multiple_t import MultipleTParams
from app.stats.nested_models import NestedParams
from app.stats.n_way_anova_comparisons_models import NWayAnovaComparisonsParams
from app.stats.n_way_anova_means_models import NWayAnovaMeansParams
from app.stats.n_way_anova_models import NWayAnovaParams
from app.stats.nemenyi import NemenyiParams
from app.stats.newman_keuls import NewmanKeulsParams
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonParams,
)
from app.stats.nonlinear_model_comparison_models import NonlinearModelComparisonParams
from app.stats.nonlinear_parameter_comparison_models import (
    NonlinearParameterComparisonParams,
)
from app.stats.nonlinear_regression_models import NonlinearRegressionParams
from app.stats.one_sample import OneSampleParams
from app.stats.one_way_anova import OneWayAnovaParams
from app.stats.parts_of_whole import PartsOfWholeParams
from app.stats.pca_models import PcaParams
from app.stats.poisson_regression_models import PoissonRegressionParams
from app.stats.repeated_measures_anova import RepeatedMeasuresAnovaParams
from app.stats.repeated_measures_mixed_model import RepeatedMeasuresMixedModelParams
from app.stats.repeated_measures_posthoc import RepeatedMeasuresPosthocParams
from app.stats.repeated_measures_simple_effects import RepeatedMeasuresSimpleEffectsParams
from app.stats.repeated_measures_two_way_anova import RepeatedMeasuresTwoWayAnovaParams
from app.stats.roc import RocParams
from app.stats.rout import RoutParams
from app.stats.simple_linear_regression_models import SimpleLinearRegressionParams
from app.stats.survival import SurvivalParams
from app.stats.tamhane_t2 import TamhaneT2Params
from app.stats.trend_test import TrendTestParams
from app.stats.tukey_hsd import TukeyHsdParams
from app.stats.two_group import TwoGroupParams
from app.stats.two_way_anova import TwoWayAnovaParams


@dataclass(frozen=True)
class AnalysisSpec:
    key: str
    label: str
    params_model: type[BaseModel]
    run: Callable[[DataTable, Any], BaseModel]


ANALYSIS_SPECS: dict[str, AnalysisSpec] = {
    "descriptive": AnalysisSpec(
        "descriptive", "Descriptive statistics", DescriptiveParams, analysis_service.describe_table
    ),
    "one-sample": AnalysisSpec(
        "one-sample",
        "One-sample t and Wilcoxon tests",
        OneSampleParams,
        analysis_service.one_sample_table,
    ),
    "contingency": AnalysisSpec(
        "contingency",
        "Contingency table analysis",
        ContingencyParams,
        analysis_service.contingency_table,
    ),
    "survival": AnalysisSpec(
        "survival",
        "Survival analysis",
        SurvivalParams,
        analysis_service.survival_table,
    ),
    "cox": AnalysisSpec(
        "cox",
        "Cox proportional hazards",
        CoxParams,
        analysis_service.cox_table,
    ),
    "parts-of-whole": AnalysisSpec(
        "parts-of-whole",
        "Parts-of-whole analysis",
        PartsOfWholeParams,
        analysis_service.parts_of_whole_table,
    ),
    "roc": AnalysisSpec("roc", "ROC curve analysis", RocParams, analysis_service.roc_table),
    "bland-altman": AnalysisSpec(
        "bland-altman",
        "Bland-Altman analysis",
        BlandAltmanParams,
        analysis_service.bland_altman_table,
    ),
    "area-under-curve": AnalysisSpec(
        "area-under-curve",
        "Area under the curve",
        AreaUnderCurveParams,
        analysis_service.area_under_curve_table,
    ),
    "rout": AnalysisSpec("rout", "ROUT outlier detection", RoutParams, analysis_service.rout_table),
    "two-group": AnalysisSpec(
        "two-group", "Two-group comparison", TwoGroupParams, analysis_service.two_group_table
    ),
    "multiple-t-tests": AnalysisSpec(
        "multiple-t-tests",
        "Multiple t tests",
        MultipleTParams,
        analysis_service.multiple_t_table,
    ),
    "one-way-anova": AnalysisSpec(
        "one-way-anova",
        "One-way ANOVA",
        OneWayAnovaParams,
        analysis_service.one_way_anova_table,
    ),
    "tukey-hsd": AnalysisSpec(
        "tukey-hsd", "Tukey HSD", TukeyHsdParams, analysis_service.tukey_hsd_table
    ),
    "games-howell": AnalysisSpec(
        "games-howell", "Games-Howell", GamesHowellParams, analysis_service.games_howell_table
    ),
    "tamhane-t2": AnalysisSpec(
        "tamhane-t2", "Tamhane T2", TamhaneT2Params, analysis_service.tamhane_t2_table
    ),
    "dunnett": AnalysisSpec("dunnett", "Dunnett", DunnettParams, analysis_service.dunnett_table),
    "kruskal-wallis": AnalysisSpec(
        "kruskal-wallis",
        "Kruskal-Wallis",
        KruskalWallisParams,
        analysis_service.kruskal_wallis_table,
    ),
    "friedman": AnalysisSpec(
        "friedman", "Friedman test", FriedmanParams, analysis_service.friedman_table
    ),
    "nemenyi": AnalysisSpec("nemenyi", "Nemenyi", NemenyiParams, analysis_service.nemenyi_table),
    "dunn-posthoc": AnalysisSpec(
        "dunn-posthoc", "Dunn post-hoc", DunnPosthocParams, analysis_service.dunn_posthoc_table
    ),
    "two-way-anova": AnalysisSpec(
        "two-way-anova",
        "Two-way ANOVA",
        TwoWayAnovaParams,
        analysis_service.two_way_anova_table,
    ),
    "n-way-anova": AnalysisSpec(
        "n-way-anova",
        "N-way ANOVA",
        NWayAnovaParams,
        analysis_service.n_way_anova_table,
    ),
    "n-way-anova-means": AnalysisSpec(
        "n-way-anova-means",
        "N-way ANOVA adjusted means",
        NWayAnovaMeansParams,
        analysis_service.n_way_anova_means_table,
    ),
    "n-way-anova-comparisons": AnalysisSpec(
        "n-way-anova-comparisons",
        "N-way ANOVA comparisons",
        NWayAnovaComparisonsParams,
        analysis_service.n_way_anova_comparisons_table,
    ),
    "repeated-measures-anova": AnalysisSpec(
        "repeated-measures-anova",
        "Repeated-measures ANOVA",
        RepeatedMeasuresAnovaParams,
        analysis_service.repeated_measures_anova_table,
    ),
    "repeated-measures-two-way-anova": AnalysisSpec(
        "repeated-measures-two-way-anova",
        "Repeated-measures two-way ANOVA",
        RepeatedMeasuresTwoWayAnovaParams,
        analysis_service.repeated_measures_two_way_anova_table,
    ),
    "repeated-measures-simple-effects": AnalysisSpec(
        "repeated-measures-simple-effects",
        "Repeated-measures simple effects",
        RepeatedMeasuresSimpleEffectsParams,
        analysis_service.repeated_measures_simple_effects_table,
    ),
    "repeated-measures-posthoc": AnalysisSpec(
        "repeated-measures-posthoc",
        "Repeated-measures post-hoc",
        RepeatedMeasuresPosthocParams,
        analysis_service.repeated_measures_posthoc_table,
    ),
    "repeated-measures-mixed-model": AnalysisSpec(
        "repeated-measures-mixed-model",
        "Repeated-measures mixed model",
        RepeatedMeasuresMixedModelParams,
        analysis_service.repeated_measures_mixed_model_table,
    ),
    "nested": AnalysisSpec(
        "nested",
        "Nested mixed model (nested t test / nested one-way ANOVA)",
        NestedParams,
        analysis_service.nested_table,
    ),
    "simple-linear-regression": AnalysisSpec(
        "simple-linear-regression",
        "Simple linear regression and correlation",
        SimpleLinearRegressionParams,
        analysis_service.simple_linear_regression_table,
    ),
    "deming-regression": AnalysisSpec(
        "deming-regression",
        "Deming regression",
        DemingRegressionParams,
        analysis_service.deming_regression_table,
    ),
    "compare-slopes-intercepts": AnalysisSpec(
        "compare-slopes-intercepts",
        "Compare slopes and intercepts",
        CompareSlopesInterceptsParams,
        analysis_service.compare_slopes_intercepts_table,
    ),
    "multiple-linear-regression": AnalysisSpec(
        "multiple-linear-regression",
        "Multiple linear regression",
        MultipleLinearRegressionParams,
        analysis_service.multiple_linear_regression_table,
    ),
    "logistic-regression": AnalysisSpec(
        "logistic-regression",
        "Logistic regression",
        LogisticRegressionParams,
        analysis_service.logistic_regression_table,
    ),
    "poisson-regression": AnalysisSpec(
        "poisson-regression",
        "Poisson regression",
        PoissonRegressionParams,
        analysis_service.poisson_regression_table,
    ),
    "pca": AnalysisSpec(
        "pca",
        "Principal component analysis",
        PcaParams,
        analysis_service.pca_table,
    ),
    "nonlinear-regression": AnalysisSpec(
        "nonlinear-regression",
        "Nonlinear regression",
        NonlinearRegressionParams,
        analysis_service.nonlinear_regression_table,
    ),
    "nonlinear-model-comparison": AnalysisSpec(
        "nonlinear-model-comparison",
        "Nonlinear model comparison",
        NonlinearModelComparisonParams,
        analysis_service.nonlinear_model_comparison_table,
    ),
    "global-nonlinear-model-comparison": AnalysisSpec(
        "global-nonlinear-model-comparison",
        "Global nonlinear model comparison",
        GlobalNonlinearModelComparisonParams,
        analysis_service.global_nonlinear_model_comparison_table,
    ),
    "nonlinear-parameter-comparison": AnalysisSpec(
        "nonlinear-parameter-comparison",
        "Nonlinear parameter comparison",
        NonlinearParameterComparisonParams,
        analysis_service.nonlinear_parameter_comparison_table,
    ),
    "trend-test": AnalysisSpec(
        "trend-test", "Trend test", TrendTestParams, analysis_service.trend_test_table
    ),
    "newman-keuls": AnalysisSpec(
        "newman-keuls", "Newman-Keuls", NewmanKeulsParams, analysis_service.newman_keuls_table
    ),
    "fisher-lsd": AnalysisSpec(
        "fisher-lsd", "Fisher LSD", FisherLSDParams, analysis_service.fisher_lsd_table
    ),
    "holm-sidak": AnalysisSpec(
        "holm-sidak", "Holm-Sidak", HolmSidakParams, analysis_service.holm_sidak_table
    ),
    "dunnett-t3": AnalysisSpec(
        "dunnett-t3", "Dunnett T3", DunnettT3Params, analysis_service.dunnett_t3_table
    ),
}

__all__ = ["ANALYSIS_SPECS", "AnalysisSpec"]
