from __future__ import annotations

from pydantic import BaseModel

from app.graphs.mixed_model_diagnostics import build_residual_figure
from app.graphs.models import FigurePayload
from app.graphs.nested_diagnostics import build_nested_qq_figure
from app.graphs.nonlinear_fit_plots import (
    build_global_comparison_plot,
    build_global_fit_plot,
    build_model_comparison_plot,
)
from app.graphs.pca_plots import (
    build_pca_biplot,
    build_pca_loadings_plot,
    build_pca_scree_plot,
)
from app.graphs.residual_plots import (
    build_comparison_residual_plot,
    build_fit_residual_plot,
    build_global_comparison_residual_plot,
    build_multiple_linear_residual_plot,
    build_simple_linear_residual_plot,
)
from app.models import DataTable
from app.stats.area_under_curve import compute_area_under_curve
from app.stats.area_under_curve_models import (
    AreaUnderCurveColumn,
    AreaUnderCurveInput,
    AreaUnderCurveParams,
    AreaUnderCurveResult,
)
from app.stats.bland_altman import (
    BlandAltmanColumn,
    BlandAltmanInput,
    BlandAltmanParams,
    BlandAltmanResult,
    compute_bland_altman,
)
from app.stats.column_data import column_title
from app.stats.compare_slopes_intercepts import compute_compare_slopes_intercepts
from app.stats.compare_slopes_intercepts_models import (
    CompareSlopesInterceptsColumn,
    CompareSlopesInterceptsInput,
    CompareSlopesInterceptsParams,
    CompareSlopesInterceptsResult,
)
from app.stats.contingency import (
    ContingencyColumn,
    ContingencyInput,
    ContingencyParams,
    ContingencyResult,
    compute_contingency,
)
from app.stats.cox import (
    CoxColumn,
    CoxInput,
    CoxParams,
    CoxResult,
    compute_cox,
)
from app.stats.deming_regression import compute_deming_regression
from app.stats.deming_regression_models import (
    DemingRegressionColumn,
    DemingRegressionInput,
    DemingRegressionParams,
    DemingRegressionResult,
)
from app.stats.descriptive import (
    ColumnStats,
    DescriptiveInput,
    DescriptiveParams,
    DescriptiveResult,
    compute_descriptive,
)
from app.stats.dunn import (
    DunnPosthocColumn,
    DunnPosthocInput,
    DunnPosthocParams,
    DunnPosthocResult,
    compute_dunn_posthoc,
)
from app.stats.dunnett import (
    DunnettColumn,
    DunnettInput,
    DunnettParams,
    DunnettResult,
    compute_dunnett,
)
from app.stats.dunnett_t3 import (
    DunnettT3Column,
    DunnettT3Input,
    DunnettT3Params,
    DunnettT3Result,
    compute_dunnett_t3,
)
from app.stats.fisher_lsd import (
    FisherLSDColumn,
    FisherLSDInput,
    FisherLSDParams,
    FisherLSDResult,
    compute_fisher_lsd,
)
from app.stats.friedman import (
    FriedmanColumn,
    FriedmanInput,
    FriedmanParams,
    FriedmanResult,
    compute_friedman,
)
from app.stats.games_howell import (
    GamesHowellColumn,
    GamesHowellInput,
    GamesHowellParams,
    GamesHowellResult,
    compute_games_howell,
)
from app.stats.holm_sidak import (
    HolmSidakColumn,
    HolmSidakInput,
    HolmSidakParams,
    HolmSidakResult,
    compute_holm_sidak,
)
from app.stats.kruskal_wallis import (
    KruskalWallisColumn,
    KruskalWallisInput,
    KruskalWallisParams,
    KruskalWallisResult,
    compute_kruskal_wallis,
)
from app.stats.logistic_regression import compute_logistic_regression
from app.stats.logistic_regression_models import (
    LogisticRegressionColumn,
    LogisticRegressionInput,
    LogisticRegressionParams,
    LogisticRegressionResult,
)
from app.stats.multiple_linear_regression import (
    compute_multiple_linear_regression,
)
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionColumn,
    MultipleLinearRegressionInput,
    MultipleLinearRegressionParams,
    MultipleLinearRegressionResult,
)
from app.stats.multiple_t import (
    MultipleTInput,
    MultipleTParams,
    MultipleTResult,
    compute_multiple_t,
)
from app.stats.multiple_t_models import MultipleTColumn
from app.stats.n_way_anova import compute_n_way_anova
from app.stats.n_way_anova_comparisons import (
    NWayAnovaComparisonsResult,
    compute_n_way_anova_comparisons,
)
from app.stats.n_way_anova_comparisons_models import NWayAnovaComparisonsParams
from app.stats.n_way_anova_means import (
    NWayAnovaMeansResult,
    compute_n_way_anova_means,
)
from app.stats.n_way_anova_means_models import NWayAnovaMeansParams
from app.stats.n_way_anova_models import (
    NWayAnovaColumn,
    NWayAnovaInput,
    NWayAnovaParams,
    NWayAnovaResult,
)
from app.stats.nemenyi import (
    NemenyiColumn,
    NemenyiInput,
    NemenyiParams,
    NemenyiResult,
    compute_nemenyi,
)
from app.stats.nested import compute_nested
from app.stats.nested_models import (
    NestedColumn,
    NestedInput,
    NestedParams,
    NestedResult,
)
from app.stats.newman_keuls import (
    NewmanKeulsColumn,
    NewmanKeulsInput,
    NewmanKeulsParams,
    NewmanKeulsResult,
    compute_newman_keuls,
)
from app.stats.nonlinear_model_comparison import compute_nonlinear_model_comparison
from app.stats.nonlinear_model_comparison_global import (
    compute_global_nonlinear_model_comparison,
)
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonParams,
    GlobalNonlinearModelComparisonResult,
)
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonParams,
    NonlinearModelComparisonResult,
)
from app.stats.nonlinear_parameter_comparison import (
    compute_nonlinear_parameter_comparison,
)
from app.stats.nonlinear_parameter_comparison_models import (
    NonlinearParameterComparisonColumn,
    NonlinearParameterComparisonInput,
    NonlinearParameterComparisonParams,
    NonlinearParameterComparisonResult,
)
from app.stats.nonlinear_regression import compute_nonlinear_regression
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionColumn,
    NonlinearRegressionInput,
    NonlinearRegressionParams,
    NonlinearRegressionResult,
)
from app.stats.one_sample import (
    OneSampleInput,
    OneSampleParams,
    OneSampleResult,
    compute_one_sample,
)
from app.stats.one_way_anova import (
    OneWayAnovaColumn,
    OneWayAnovaInput,
    OneWayAnovaParams,
    OneWayAnovaResult,
    compute_one_way_anova,
)
from app.stats.parts_of_whole import (
    PartsOfWholeColumn,
    PartsOfWholeInput,
    PartsOfWholeParams,
    PartsOfWholeResult,
    compute_parts_of_whole,
)
from app.stats.pca import compute_pca
from app.stats.pca_models import (
    PcaColumn,
    PcaInput,
    PcaParams,
    PcaResult,
)
from app.stats.poisson_regression import compute_poisson_regression
from app.stats.poisson_regression_models import (
    PoissonRegressionColumn,
    PoissonRegressionInput,
    PoissonRegressionParams,
    PoissonRegressionResult,
)
from app.stats.repeated_measures_anova import (
    RepeatedMeasuresAnovaColumn,
    RepeatedMeasuresAnovaInput,
    RepeatedMeasuresAnovaParams,
    RepeatedMeasuresAnovaResult,
    compute_repeated_measures_anova,
)
from app.stats.repeated_measures_mixed_model import (
    RepeatedMeasuresMixedModelColumn,
    RepeatedMeasuresMixedModelInput,
    RepeatedMeasuresMixedModelParams,
    RepeatedMeasuresMixedModelResult,
    compute_repeated_measures_mixed_model,
)
from app.stats.repeated_measures_posthoc import (
    RepeatedMeasuresPosthocColumn,
    RepeatedMeasuresPosthocInput,
    RepeatedMeasuresPosthocParams,
    RepeatedMeasuresPosthocResult,
    compute_repeated_measures_posthoc,
)
from app.stats.repeated_measures_simple_effects import (
    RepeatedMeasuresSimpleEffectsColumn,
    RepeatedMeasuresSimpleEffectsInput,
    RepeatedMeasuresSimpleEffectsParams,
    RepeatedMeasuresSimpleEffectsResult,
    compute_repeated_measures_simple_effects,
)
from app.stats.repeated_measures_two_way_anova import (
    RepeatedMeasuresTwoWayAnovaColumn,
    RepeatedMeasuresTwoWayAnovaInput,
    RepeatedMeasuresTwoWayAnovaParams,
    RepeatedMeasuresTwoWayAnovaResult,
    compute_repeated_measures_two_way_anova,
)
from app.stats.roc import (
    RocColumn,
    RocInput,
    RocParams,
    RocResult,
    compute_roc,
)
from app.stats.rout import RoutInput, RoutParams, RoutResult, compute_rout
from app.stats.simple_linear_regression import (
    compute_simple_linear_regression,
)
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionColumn,
    SimpleLinearRegressionInput,
    SimpleLinearRegressionParams,
    SimpleLinearRegressionResult,
)
from app.stats.survival import (
    SurvivalColumn,
    SurvivalInput,
    SurvivalParams,
    SurvivalResult,
    compute_survival,
)
from app.stats.tamhane_t2 import (
    TamhaneT2Column,
    TamhaneT2Input,
    TamhaneT2Params,
    TamhaneT2Result,
    compute_tamhane_t2,
)
from app.stats.trend_test import (
    TrendTestColumn,
    TrendTestInput,
    TrendTestParams,
    TrendTestResult,
    compute_trend_test,
)
from app.stats.tukey_hsd import (
    TukeyHsdColumn,
    TukeyHsdInput,
    TukeyHsdParams,
    TukeyHsdResult,
    compute_tukey_hsd,
)
from app.stats.two_group import (
    TwoGroupInput,
    TwoGroupParams,
    TwoGroupResult,
    compute_two_group,
)
from app.stats.two_group_models import TwoGroupColumn
from app.stats.two_way_anova import (
    TwoWayAnovaColumn,
    TwoWayAnovaInput,
    TwoWayAnovaParams,
    TwoWayAnovaResult,
    compute_two_way_anova,
)


def _column_titles(table: DataTable) -> list[str]:
    return [column_title(column, index) for index, column in enumerate(table.columns)]


def table_to_descriptive_input(table: DataTable) -> DescriptiveInput:
    return DescriptiveInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        entry_mode=getattr(table, "entry_mode", "raw") or "raw",
        summary_sd_kind=getattr(table, "summary_sd_kind", None),
        column_titles=_column_titles(table),
        rows=table.rows,
    )


def describe_table(table: DataTable, params: DescriptiveParams) -> DescriptiveResult:
    """Run the pure descriptive statistics analysis on a table snapshot."""
    return compute_descriptive(table_to_descriptive_input(table), params)


def table_to_one_sample_input(table: DataTable) -> OneSampleInput:
    return OneSampleInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        column_titles=_column_titles(table),
        rows=table.rows,
    )


def one_sample_table(table: DataTable, params: OneSampleParams) -> OneSampleResult:
    """Run the pure one-sample analysis on a table snapshot."""
    return compute_one_sample(table_to_one_sample_input(table), params)


def table_to_two_group_input(table: DataTable) -> TwoGroupInput:
    columns: list[TwoGroupColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            TwoGroupColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return TwoGroupInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def two_group_table(table: DataTable, params: TwoGroupParams) -> TwoGroupResult:
    """Run the pure two-group comparison on a table snapshot."""
    return compute_two_group(table_to_two_group_input(table), params)


def table_to_contingency_input(table: DataTable) -> ContingencyInput:
    columns: list[ContingencyColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            ContingencyColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return ContingencyInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def contingency_table(table: DataTable, params: ContingencyParams) -> ContingencyResult:
    """Run the contingency table analysis on a table snapshot."""
    return compute_contingency(table_to_contingency_input(table), params)


def table_to_parts_of_whole_input(table: DataTable) -> PartsOfWholeInput:
    columns: list[PartsOfWholeColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            PartsOfWholeColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return PartsOfWholeInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def parts_of_whole_table(table: DataTable, params: PartsOfWholeParams) -> PartsOfWholeResult:
    """Run the parts-of-whole analysis on a table snapshot."""
    return compute_parts_of_whole(table_to_parts_of_whole_input(table), params)


def table_to_roc_input(table: DataTable) -> RocInput:
    columns: list[RocColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            RocColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return RocInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def roc_table(table: DataTable, params: RocParams) -> RocResult:
    """Run the ROC analysis on a table snapshot."""
    return compute_roc(table_to_roc_input(table), params)


def table_to_bland_altman_input(table: DataTable) -> BlandAltmanInput:
    columns: list[BlandAltmanColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            BlandAltmanColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return BlandAltmanInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def bland_altman_table(table: DataTable, params: BlandAltmanParams) -> BlandAltmanResult:
    """Run the Bland-Altman agreement analysis on a table snapshot."""
    return compute_bland_altman(table_to_bland_altman_input(table), params)


def table_to_area_under_curve_input(table: DataTable) -> AreaUnderCurveInput:
    columns: list[AreaUnderCurveColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            AreaUnderCurveColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return AreaUnderCurveInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def area_under_curve_table(table: DataTable, params: AreaUnderCurveParams) -> AreaUnderCurveResult:
    """Run the area-under-the-curve analysis on a table snapshot."""
    return compute_area_under_curve(table_to_area_under_curve_input(table), params)


def table_to_survival_input(table: DataTable) -> SurvivalInput:
    columns: list[SurvivalColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            SurvivalColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return SurvivalInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def survival_table(table: DataTable, params: SurvivalParams) -> SurvivalResult:
    """Run the survival analysis on a table snapshot."""
    return compute_survival(table_to_survival_input(table), params)


def table_to_cox_input(table: DataTable) -> CoxInput:
    columns: list[CoxColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            CoxColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "covariate",
            )
        )
    return CoxInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def cox_table(table: DataTable, params: CoxParams) -> CoxResult:
    """Run Cox regression on a table snapshot."""
    return compute_cox(table_to_cox_input(table), params)


def table_to_multiple_t_input(table: DataTable) -> MultipleTInput:
    columns: list[MultipleTColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            MultipleTColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return MultipleTInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def multiple_t_table(table: DataTable, params: MultipleTParams) -> MultipleTResult:
    """Run multiple unpaired t tests on a table snapshot."""
    return compute_multiple_t(table_to_multiple_t_input(table), params)


def table_to_one_way_anova_input(table: DataTable) -> OneWayAnovaInput:
    columns: list[OneWayAnovaColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            OneWayAnovaColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return OneWayAnovaInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def one_way_anova_table(table: DataTable, params: OneWayAnovaParams) -> OneWayAnovaResult:
    """Run one-way ANOVA on a table snapshot."""
    return compute_one_way_anova(table_to_one_way_anova_input(table), params)


def table_to_kruskal_wallis_input(table: DataTable) -> KruskalWallisInput:
    columns: list[KruskalWallisColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            KruskalWallisColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return KruskalWallisInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def kruskal_wallis_table(table: DataTable, params: KruskalWallisParams) -> KruskalWallisResult:
    """Run the Kruskal-Wallis test on a table snapshot."""
    return compute_kruskal_wallis(table_to_kruskal_wallis_input(table), params)


def table_to_dunn_posthoc_input(table: DataTable) -> DunnPosthocInput:
    columns: list[DunnPosthocColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            DunnPosthocColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return DunnPosthocInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def dunn_posthoc_table(table: DataTable, params: DunnPosthocParams) -> DunnPosthocResult:
    """Run Dunn post-hoc comparisons on a table snapshot."""
    return compute_dunn_posthoc(table_to_dunn_posthoc_input(table), params)


def table_to_newman_keuls_input(table: DataTable) -> NewmanKeulsInput:
    columns: list[NewmanKeulsColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            NewmanKeulsColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return NewmanKeulsInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def newman_keuls_table(table: DataTable, params: NewmanKeulsParams) -> NewmanKeulsResult:
    """Run Newman-Keuls post-hoc comparisons on a table snapshot."""
    return compute_newman_keuls(table_to_newman_keuls_input(table), params)


def table_to_trend_test_input(table: DataTable) -> TrendTestInput:
    columns: list[TrendTestColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            TrendTestColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return TrendTestInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def trend_test_table(table: DataTable, params: TrendTestParams) -> TrendTestResult:
    """Run the post-test for trend on a table snapshot."""
    return compute_trend_test(table_to_trend_test_input(table), params)


def table_to_tukey_hsd_input(table: DataTable) -> TukeyHsdInput:
    columns: list[TukeyHsdColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            TukeyHsdColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return TukeyHsdInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def tukey_hsd_table(table: DataTable, params: TukeyHsdParams) -> TukeyHsdResult:
    """Run Tukey HSD post-hoc comparisons on a table snapshot."""
    return compute_tukey_hsd(table_to_tukey_hsd_input(table), params)


def table_to_dunnett_input(table: DataTable) -> DunnettInput:
    columns: list[DunnettColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            DunnettColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return DunnettInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def dunnett_table(table: DataTable, params: DunnettParams) -> DunnettResult:
    """Run Dunnett post-hoc comparisons on a table snapshot."""
    return compute_dunnett(table_to_dunnett_input(table), params)


def table_to_games_howell_input(table: DataTable) -> GamesHowellInput:
    columns: list[GamesHowellColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            GamesHowellColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return GamesHowellInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def games_howell_table(table: DataTable, params: GamesHowellParams) -> GamesHowellResult:
    """Run Games-Howell post-hoc comparisons on a table snapshot."""
    return compute_games_howell(table_to_games_howell_input(table), params)


def table_to_tamhane_t2_input(table: DataTable) -> TamhaneT2Input:
    columns: list[TamhaneT2Column] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            TamhaneT2Column(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return TamhaneT2Input(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def tamhane_t2_table(table: DataTable, params: TamhaneT2Params) -> TamhaneT2Result:
    """Run Tamhane T2 post-hoc comparisons on a table snapshot."""
    return compute_tamhane_t2(table_to_tamhane_t2_input(table), params)


def table_to_holm_sidak_input(table: DataTable) -> HolmSidakInput:
    columns: list[HolmSidakColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            HolmSidakColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return HolmSidakInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def holm_sidak_table(table: DataTable, params: HolmSidakParams) -> HolmSidakResult:
    """Run Holm-Sidak post-hoc comparisons on a table snapshot."""
    return compute_holm_sidak(table_to_holm_sidak_input(table), params)


def table_to_dunnett_t3_input(table: DataTable) -> DunnettT3Input:
    columns: list[DunnettT3Column] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            DunnettT3Column(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return DunnettT3Input(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def dunnett_t3_table(table: DataTable, params: DunnettT3Params) -> DunnettT3Result:
    """Run Dunnett T3 post-hoc comparisons on a table snapshot."""
    return compute_dunnett_t3(table_to_dunnett_t3_input(table), params)


def table_to_fisher_lsd_input(table: DataTable) -> FisherLSDInput:
    columns: list[FisherLSDColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            FisherLSDColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return FisherLSDInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def fisher_lsd_table(table: DataTable, params: FisherLSDParams) -> FisherLSDResult:
    """Run Fisher LSD post-hoc comparisons on a table snapshot."""
    return compute_fisher_lsd(table_to_fisher_lsd_input(table), params)


def table_to_friedman_input(table: DataTable) -> FriedmanInput:
    columns: list[FriedmanColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            FriedmanColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return FriedmanInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def friedman_table(table: DataTable, params: FriedmanParams) -> FriedmanResult:
    """Run Friedman's test on a table snapshot."""
    return compute_friedman(table_to_friedman_input(table), params)


def table_to_nemenyi_input(table: DataTable) -> NemenyiInput:
    columns: list[NemenyiColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            NemenyiColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return NemenyiInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def nemenyi_table(table: DataTable, params: NemenyiParams) -> NemenyiResult:
    """Run Nemenyi comparisons on a table snapshot."""
    return compute_nemenyi(table_to_nemenyi_input(table), params)


def table_to_two_way_anova_input(table: DataTable) -> TwoWayAnovaInput:
    columns: list[TwoWayAnovaColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            TwoWayAnovaColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return TwoWayAnovaInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def two_way_anova_table(table: DataTable, params: TwoWayAnovaParams) -> TwoWayAnovaResult:
    """Run two-way ANOVA on a table snapshot."""
    return compute_two_way_anova(table_to_two_way_anova_input(table), params)


def table_to_n_way_anova_input(table: DataTable) -> NWayAnovaInput:
    columns: list[NWayAnovaColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            NWayAnovaColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return NWayAnovaInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def n_way_anova_table(table: DataTable, params: NWayAnovaParams) -> NWayAnovaResult:
    """Run N-way ANOVA on a Multiple variables table snapshot."""
    return compute_n_way_anova(table_to_n_way_anova_input(table), params)


def n_way_anova_means_table(table: DataTable, params: NWayAnovaMeansParams) -> NWayAnovaMeansResult:
    """Run model-adjusted means after N-way ANOVA on a table snapshot."""
    return compute_n_way_anova_means(table_to_n_way_anova_input(table), params)


def n_way_anova_comparisons_table(
    table: DataTable, params: NWayAnovaComparisonsParams
) -> NWayAnovaComparisonsResult:
    """Run pairwise and simple-effect comparisons after N-way ANOVA."""
    return compute_n_way_anova_comparisons(table_to_n_way_anova_input(table), params)


def table_to_repeated_measures_anova_input(
    table: DataTable,
) -> RepeatedMeasuresAnovaInput:
    columns: list[RepeatedMeasuresAnovaColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            RepeatedMeasuresAnovaColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return RepeatedMeasuresAnovaInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def repeated_measures_anova_table(
    table: DataTable, params: RepeatedMeasuresAnovaParams
) -> RepeatedMeasuresAnovaResult:
    """Run one-way repeated-measures ANOVA on a table snapshot."""
    return compute_repeated_measures_anova(table_to_repeated_measures_anova_input(table), params)


def table_to_repeated_measures_posthoc_input(
    table: DataTable,
) -> RepeatedMeasuresPosthocInput:
    columns: list[RepeatedMeasuresPosthocColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            RepeatedMeasuresPosthocColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return RepeatedMeasuresPosthocInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def repeated_measures_posthoc_table(
    table: DataTable, params: RepeatedMeasuresPosthocParams
) -> RepeatedMeasuresPosthocResult:
    """Run repeated-measures pairwise post-hoc tests on a table snapshot."""
    return compute_repeated_measures_posthoc(
        table_to_repeated_measures_posthoc_input(table), params
    )


def table_to_repeated_measures_mixed_model_input(
    table: DataTable,
) -> RepeatedMeasuresMixedModelInput:
    columns: list[RepeatedMeasuresMixedModelColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            RepeatedMeasuresMixedModelColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return RepeatedMeasuresMixedModelInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def repeated_measures_mixed_model_table(
    table: DataTable, params: RepeatedMeasuresMixedModelParams
) -> RepeatedMeasuresMixedModelResult:
    """Run the random-intercept mixed model on a table snapshot."""
    result = compute_repeated_measures_mixed_model(
        table_to_repeated_measures_mixed_model_input(table), params
    )
    if result.residuals:
        figure = build_residual_figure(result.residuals)
        result = result.model_copy(update={"residual_plot": figure.model_dump()})
    return result


def table_to_nested_input(table: DataTable) -> NestedInput:
    columns: list[NestedColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            NestedColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return NestedInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def nested_table(table: DataTable, params: NestedParams) -> NestedResult:
    """Run the nested mixed model on a table snapshot."""
    result = compute_nested(table_to_nested_input(table), params)
    if result.residuals:
        residual_figure = build_residual_figure(result.residuals)
        qq_figure = build_nested_qq_figure(result.residuals)
        result = result.model_copy(
            update={
                "residual_plot": (
                    residual_figure.model_dump() if residual_figure is not None else None
                ),
                "qq_plot": (
                    qq_figure.model_dump() if qq_figure is not None else None
                ),
            }
        )
    return result


def table_to_repeated_measures_simple_effects_input(
    table: DataTable,
) -> RepeatedMeasuresSimpleEffectsInput:
    columns: list[RepeatedMeasuresSimpleEffectsColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            RepeatedMeasuresSimpleEffectsColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return RepeatedMeasuresSimpleEffectsInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def repeated_measures_simple_effects_table(
    table: DataTable, params: RepeatedMeasuresSimpleEffectsParams
) -> RepeatedMeasuresSimpleEffectsResult:
    """Run repeated-measures simple-effects post-hoc tests on a table snapshot."""
    return compute_repeated_measures_simple_effects(
        table_to_repeated_measures_simple_effects_input(table), params
    )


def table_to_repeated_measures_two_way_anova_input(
    table: DataTable,
) -> RepeatedMeasuresTwoWayAnovaInput:
    columns: list[RepeatedMeasuresTwoWayAnovaColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        columns.append(
            RepeatedMeasuresTwoWayAnovaColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return RepeatedMeasuresTwoWayAnovaInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def repeated_measures_two_way_anova_table(
    table: DataTable, params: RepeatedMeasuresTwoWayAnovaParams
) -> RepeatedMeasuresTwoWayAnovaResult:
    """Run mixed repeated-measures two-way ANOVA on a table snapshot."""
    return compute_repeated_measures_two_way_anova(
        table_to_repeated_measures_two_way_anova_input(table), params
    )


def table_to_rout_input(table: DataTable) -> RoutInput:
    return RoutInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        column_titles=_column_titles(table),
        rows=table.rows,
    )


def table_to_simple_linear_regression_input(
    table: DataTable,
) -> SimpleLinearRegressionInput:
    columns: list[SimpleLinearRegressionColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            SimpleLinearRegressionColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return SimpleLinearRegressionInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def simple_linear_regression_table(
    table: DataTable, params: SimpleLinearRegressionParams
) -> SimpleLinearRegressionResult:
    """Run simple linear regression and correlation on a table snapshot."""
    result = compute_simple_linear_regression(
        table_to_simple_linear_regression_input(table), params
    )
    return _with_plots(result, {"residual_plot": build_simple_linear_residual_plot(result)})


def table_to_compare_slopes_intercepts_input(
    table: DataTable,
) -> CompareSlopesInterceptsInput:
    columns: list[CompareSlopesInterceptsColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            CompareSlopesInterceptsColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return CompareSlopesInterceptsInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def compare_slopes_intercepts_table(
    table: DataTable, params: CompareSlopesInterceptsParams
) -> CompareSlopesInterceptsResult:
    """Compare slopes and intercepts of two lines on a table snapshot."""
    return compute_compare_slopes_intercepts(
        table_to_compare_slopes_intercepts_input(table), params
    )


def table_to_deming_regression_input(
    table: DataTable,
) -> DemingRegressionInput:
    columns: list[DemingRegressionColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            DemingRegressionColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return DemingRegressionInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def deming_regression_table(
    table: DataTable, params: DemingRegressionParams
) -> DemingRegressionResult:
    """Run unweighted Deming regression on a table snapshot."""
    return compute_deming_regression(table_to_deming_regression_input(table), params)


def table_to_multiple_linear_regression_input(
    table: DataTable,
) -> MultipleLinearRegressionInput:
    columns: list[MultipleLinearRegressionColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            MultipleLinearRegressionColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return MultipleLinearRegressionInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def multiple_linear_regression_table(
    table: DataTable, params: MultipleLinearRegressionParams
) -> MultipleLinearRegressionResult:
    """Run multiple linear regression on a table snapshot."""
    result = compute_multiple_linear_regression(
        table_to_multiple_linear_regression_input(table), params
    )
    return _with_plots(result, {"residual_plot": build_multiple_linear_residual_plot(result)})


def table_to_logistic_regression_input(table: DataTable) -> LogisticRegressionInput:
    columns: list[LogisticRegressionColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            LogisticRegressionColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return LogisticRegressionInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def logistic_regression_table(
    table: DataTable, params: LogisticRegressionParams
) -> LogisticRegressionResult:
    """Run logistic regression on a Multiple variables table snapshot."""
    return compute_logistic_regression(table_to_logistic_regression_input(table), params)


def table_to_poisson_regression_input(table: DataTable) -> PoissonRegressionInput:
    columns: list[PoissonRegressionColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            PoissonRegressionColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return PoissonRegressionInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def poisson_regression_table(
    table: DataTable, params: PoissonRegressionParams
) -> PoissonRegressionResult:
    """Run Poisson regression on a Multiple variables table snapshot."""
    return compute_poisson_regression(table_to_poisson_regression_input(table), params)


def table_to_pca_input(table: DataTable) -> PcaInput:
    columns: list[PcaColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            PcaColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return PcaInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def pca_table(table: DataTable, params: PcaParams) -> PcaResult:
    """Run correlation PCA on a Multiple variables table snapshot and build plots."""
    result = compute_pca(table_to_pca_input(table), params)
    return _with_plots(
        result,
        {
            "scree_plot": build_pca_scree_plot(result),
            "loadings_plot": build_pca_loadings_plot(result),
            "biplot": build_pca_biplot(result),
        },
    )


def table_to_nonlinear_regression_input(
    table: DataTable,
) -> NonlinearRegressionInput:
    columns: list[NonlinearRegressionColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            NonlinearRegressionColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return NonlinearRegressionInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def _with_plots[ResultT: BaseModel](
    result: ResultT, plots: dict[str, FigurePayload | None]
) -> ResultT:
    updates: dict[str, object] = {
        key: plot.model_dump() for key, plot in plots.items() if plot is not None
    }
    if not updates:
        return result
    return result.model_copy(update=updates)


def nonlinear_regression_table(
    table: DataTable, params: NonlinearRegressionParams
) -> NonlinearRegressionResult:
    """Run nonlinear regression on a table snapshot and plot global fits."""
    result = compute_nonlinear_regression(table_to_nonlinear_regression_input(table), params)
    return _with_plots(
        result,
        {
            "global_plot": build_global_fit_plot(result),
            "residual_plot": build_fit_residual_plot(result),
        },
    )


def nonlinear_model_comparison_table(
    table: DataTable, params: NonlinearModelComparisonParams
) -> NonlinearModelComparisonResult:
    """Run nonlinear model comparison on a table snapshot and plot both models."""
    result = compute_nonlinear_model_comparison(table_to_nonlinear_regression_input(table), params)
    return _with_plots(
        result,
        {
            "plot": build_model_comparison_plot(result),
            "residual_plot": build_comparison_residual_plot(result),
        },
    )


def global_nonlinear_model_comparison_table(
    table: DataTable, params: GlobalNonlinearModelComparisonParams
) -> GlobalNonlinearModelComparisonResult:
    """Run global nonlinear model comparison and plot both models per Y column."""
    result = compute_global_nonlinear_model_comparison(
        table_to_nonlinear_regression_input(table), params
    )
    return _with_plots(
        result,
        {
            "plot": build_global_comparison_plot(result),
            "residual_plot": build_global_comparison_residual_plot(result),
        },
    )


def table_to_nonlinear_parameter_comparison_input(
    table: DataTable,
) -> NonlinearParameterComparisonInput:
    columns: list[NonlinearParameterComparisonColumn] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        columns.append(
            NonlinearParameterComparisonColumn(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
            )
        )
    return NonlinearParameterComparisonInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def nonlinear_parameter_comparison_table(
    table: DataTable, params: NonlinearParameterComparisonParams
) -> NonlinearParameterComparisonResult:
    """Compare one nonlinear parameter between two Y columns on a table snapshot."""
    return compute_nonlinear_parameter_comparison(
        table_to_nonlinear_parameter_comparison_input(table), params
    )


def rout_table(table: DataTable, params: RoutParams) -> RoutResult:
    """Run the pure ROUT analysis on a table snapshot."""
    return compute_rout(table_to_rout_input(table), params)


__all__ = [
    "ColumnStats",
    "contingency_table",
    "cox_table",
    "describe_table",
    "survival_table",
    "table_to_cox_input",
    "parts_of_whole_table",
    "roc_table",
    "table_to_roc_input",
    "bland_altman_table",
    "table_to_bland_altman_input",
    "table_to_parts_of_whole_input",
    "table_to_survival_input",
    "dunn_posthoc_table",
    "dunnett_table",
    "friedman_table",
    "nemenyi_table",
    "n_way_anova_table",
    "n_way_anova_means_table",
    "n_way_anova_comparisons_table",
    "table_to_n_way_anova_input",
    "repeated_measures_anova_table",
    "repeated_measures_simple_effects_table",
    "repeated_measures_two_way_anova_table",
    "table_to_nemenyi_input",
    "table_to_repeated_measures_anova_input",
    "table_to_repeated_measures_simple_effects_input",
    "table_to_repeated_measures_two_way_anova_input",
    "games_howell_table",
    "kruskal_wallis_table",
    "multiple_linear_regression_table",
    "logistic_regression_table",
    "pca_table",
    "multiple_t_table",
    "global_nonlinear_model_comparison_table",
    "nonlinear_model_comparison_table",
    "nonlinear_parameter_comparison_table",
    "nonlinear_regression_table",
    "one_sample_table",
    "one_way_anova_table",
    "rout_table",
    "dunnett_t3_table",
    "fisher_lsd_table",
    "holm_sidak_table",
    "tamhane_t2_table",
    "table_to_contingency_input",
    "table_to_descriptive_input",
    "table_to_dunn_posthoc_input",
    "table_to_dunnett_input",
    "table_to_friedman_input",
    "table_to_games_howell_input",
    "table_to_kruskal_wallis_input",
    "table_to_multiple_linear_regression_input",
    "table_to_logistic_regression_input",
    "table_to_pca_input",
    "table_to_multiple_t_input",
    "table_to_nonlinear_parameter_comparison_input",
    "table_to_nonlinear_regression_input",
    "table_to_one_sample_input",
    "table_to_one_way_anova_input",
    "table_to_rout_input",
    "table_to_dunnett_t3_input",
    "table_to_fisher_lsd_input",
    "table_to_holm_sidak_input",
    "table_to_tamhane_t2_input",
    "table_to_newman_keuls_input",
    "table_to_trend_test_input",
    "table_to_tukey_hsd_input",
    "table_to_two_group_input",
    "newman_keuls_table",
    "trend_test_table",
    "tukey_hsd_table",
    "two_group_table",
    "two_way_anova_table",
    "table_to_two_way_anova_input",
]
