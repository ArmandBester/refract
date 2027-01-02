from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.jobs.analysis_executor import (
    AnalysisExecutor,
    AnalysisInputError,
    AnalysisMemoryLimitError,
    AnalysisTimeoutError,
    AnalysisWorkerError,
    validate_analysis_result,
)
from app.models import DataTable, User
from app.services import tables as table_service
from app.stats.area_under_curve_models import (
    AreaUnderCurveParams,
    AreaUnderCurveResult,
)
from app.stats.bland_altman_models import (
    BlandAltmanParams,
    BlandAltmanResult,
)
from app.stats.compare_slopes_intercepts_models import (
    CompareSlopesInterceptsParams,
    CompareSlopesInterceptsResult,
)
from app.stats.contingency import (
    ContingencyParams,
    ContingencyResult,
)
from app.stats.cox import (
    CoxParams,
    CoxResult,
)
from app.stats.deming_regression_models import (
    DemingRegressionParams,
    DemingRegressionResult,
)
from app.stats.descriptive import (
    DescriptiveParams,
    DescriptiveResult,
)
from app.stats.dunn import (
    DunnPosthocParams,
    DunnPosthocResult,
)
from app.stats.dunnett import (
    DunnettParams,
    DunnettResult,
)
from app.stats.dunnett_t3 import (
    DunnettT3Params,
    DunnettT3Result,
)
from app.stats.fisher_lsd import (
    FisherLSDParams,
    FisherLSDResult,
)
from app.stats.friedman import (
    FriedmanParams,
    FriedmanResult,
)
from app.stats.games_howell import (
    GamesHowellParams,
    GamesHowellResult,
)
from app.stats.holm_sidak import (
    HolmSidakParams,
    HolmSidakResult,
)
from app.stats.kruskal_wallis import (
    KruskalWallisParams,
    KruskalWallisResult,
)
from app.stats.logistic_regression_models import (
    LogisticRegressionParams,
    LogisticRegressionResult,
)
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionParams,
    MultipleLinearRegressionResult,
)
from app.stats.multiple_t import (
    MultipleTParams,
    MultipleTResult,
)
from app.stats.n_way_anova_comparisons_models import (
    NWayAnovaComparisonsParams,
    NWayAnovaComparisonsResult,
)
from app.stats.n_way_anova_means_models import (
    NWayAnovaMeansParams,
    NWayAnovaMeansResult,
)
from app.stats.n_way_anova_models import (
    NWayAnovaParams,
    NWayAnovaResult,
)
from app.stats.nemenyi import (
    NemenyiParams,
    NemenyiResult,
)
from app.stats.nested_models import (
    NestedParams,
    NestedResult,
)
from app.stats.newman_keuls import (
    NewmanKeulsParams,
    NewmanKeulsResult,
)
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonParams,
    GlobalNonlinearModelComparisonResult,
)
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonParams,
    NonlinearModelComparisonResult,
)
from app.stats.nonlinear_parameter_comparison_models import (
    NonlinearParameterComparisonParams,
    NonlinearParameterComparisonResult,
)
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionParams,
    NonlinearRegressionResult,
)
from app.stats.one_sample import (
    OneSampleParams,
    OneSampleResult,
)
from app.stats.one_way_anova import (
    OneWayAnovaParams,
    OneWayAnovaResult,
)
from app.stats.parts_of_whole import (
    PartsOfWholeParams,
    PartsOfWholeResult,
)
from app.stats.pca_models import (
    PcaParams,
    PcaResult,
)
from app.stats.poisson_regression_models import (
    PoissonRegressionParams,
    PoissonRegressionResult,
)
from app.stats.repeated_measures_anova import (
    RepeatedMeasuresAnovaParams,
    RepeatedMeasuresAnovaResult,
)
from app.stats.repeated_measures_mixed_model import (
    RepeatedMeasuresMixedModelParams,
    RepeatedMeasuresMixedModelResult,
)
from app.stats.repeated_measures_posthoc import (
    RepeatedMeasuresPosthocParams,
    RepeatedMeasuresPosthocResult,
)
from app.stats.repeated_measures_simple_effects import (
    RepeatedMeasuresSimpleEffectsParams,
    RepeatedMeasuresSimpleEffectsResult,
)
from app.stats.repeated_measures_two_way_anova import (
    RepeatedMeasuresTwoWayAnovaParams,
    RepeatedMeasuresTwoWayAnovaResult,
)
from app.stats.roc import (
    RocParams,
    RocResult,
)
from app.stats.rout import RoutParams, RoutResult
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionParams,
    SimpleLinearRegressionResult,
)
from app.stats.survival import (
    SurvivalParams,
    SurvivalResult,
)
from app.stats.tamhane_t2 import (
    TamhaneT2Params,
    TamhaneT2Result,
)
from app.stats.trend_test import (
    TrendTestParams,
    TrendTestResult,
)
from app.stats.tukey_hsd import (
    TukeyHsdParams,
    TukeyHsdResult,
)
from app.stats.two_group import (
    TwoGroupParams,
    TwoGroupResult,
)
from app.stats.two_way_anova import (
    TwoWayAnovaParams,
    TwoWayAnovaResult,
)

router = APIRouter(tags=["analyses"])


def _get_owned_table(current_user: User, db: Session, table_id: int) -> DataTable:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


def _run_analysis[ResultModel: BaseModel](
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    analysis_key: str,
    params: BaseModel | dict[str, Any],
    result_type: type[ResultModel],
) -> ResultModel:
    try:
        execution = executor.run(db, table, analysis_key, params)
    except AnalysisInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except (AnalysisMemoryLimitError, AnalysisWorkerError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return validate_analysis_result(result_type, execution.result)


@router.post(
    "/api/tables/{table_id}/analyses/descriptive",
    response_model=DescriptiveResult,
)
def descriptive_statistics(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: DescriptiveParams | None = Body(default=None),
) -> DescriptiveResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DescriptiveParams()
    return _run_analysis(db, executor, table, "descriptive", resolved, DescriptiveResult)


@router.post(
    "/api/tables/{table_id}/analyses/contingency",
    response_model=ContingencyResult,
)
def contingency_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: ContingencyParams | None = Body(default=None),
) -> ContingencyResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else ContingencyParams()
    return _run_analysis(db, executor, table, "contingency", resolved, ContingencyResult)


@router.post(
    "/api/tables/{table_id}/analyses/survival",
    response_model=SurvivalResult,
)
def survival_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: SurvivalParams | None = Body(default=None),
) -> SurvivalResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else SurvivalParams()
    return _run_analysis(db, executor, table, "survival", resolved, SurvivalResult)


@router.post(
    "/api/tables/{table_id}/analyses/cox",
    response_model=CoxResult,
)
def cox_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: CoxParams | None = Body(default=None),
) -> CoxResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else CoxParams()
    return _run_analysis(db, executor, table, "cox", resolved, CoxResult)


@router.post(
    "/api/tables/{table_id}/analyses/parts-of-whole",
    response_model=PartsOfWholeResult,
)
def parts_of_whole_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: PartsOfWholeParams | None = Body(default=None),
) -> PartsOfWholeResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else PartsOfWholeParams()
    return _run_analysis(db, executor, table, "parts-of-whole", resolved, PartsOfWholeResult)


@router.post(
    "/api/tables/{table_id}/analyses/roc",
    response_model=RocResult,
)
def roc_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: RocParams | None = Body(default=None),
) -> RocResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RocParams()
    return _run_analysis(db, executor, table, "roc", resolved, RocResult)


@router.post(
    "/api/tables/{table_id}/analyses/bland-altman",
    response_model=BlandAltmanResult,
)
def bland_altman_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: BlandAltmanParams | None = Body(default=None),
) -> BlandAltmanResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else BlandAltmanParams()
    return _run_analysis(db, executor, table, "bland-altman", resolved, BlandAltmanResult)


@router.post(
    "/api/tables/{table_id}/analyses/area-under-curve",
    response_model=AreaUnderCurveResult,
)
def area_under_curve_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: AreaUnderCurveParams | None = Body(default=None),
) -> AreaUnderCurveResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else AreaUnderCurveParams()
    return _run_analysis(db, executor, table, "area-under-curve", resolved, AreaUnderCurveResult)


@router.post(
    "/api/tables/{table_id}/analyses/one-sample",
    response_model=OneSampleResult,
)
def one_sample_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: OneSampleParams | None = Body(default=None),
) -> OneSampleResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else OneSampleParams()
    return _run_analysis(db, executor, table, "one-sample", resolved, OneSampleResult)


@router.post(
    "/api/tables/{table_id}/analyses/simple-linear-regression",
    response_model=SimpleLinearRegressionResult,
)
def simple_linear_regression_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: SimpleLinearRegressionParams | None = Body(default=None),
) -> SimpleLinearRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else SimpleLinearRegressionParams()
    return _run_analysis(
        db, executor, table, "simple-linear-regression", resolved, SimpleLinearRegressionResult
    )


@router.post(
    "/api/tables/{table_id}/analyses/deming-regression",
    response_model=DemingRegressionResult,
)
def deming_regression_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: DemingRegressionParams | None = Body(default=None),
) -> DemingRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DemingRegressionParams()
    return _run_analysis(db, executor, table, "deming-regression", resolved, DemingRegressionResult)


@router.post(
    "/api/tables/{table_id}/analyses/compare-slopes-intercepts",
    response_model=CompareSlopesInterceptsResult,
)
def compare_slopes_intercepts_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: CompareSlopesInterceptsParams | None = Body(default=None),
) -> CompareSlopesInterceptsResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else CompareSlopesInterceptsParams()
    return _run_analysis(
        db,
        executor,
        table,
        "compare-slopes-intercepts",
        resolved,
        CompareSlopesInterceptsResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/multiple-linear-regression",
    response_model=MultipleLinearRegressionResult,
)
def multiple_linear_regression_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: MultipleLinearRegressionParams | None = Body(default=None),
) -> MultipleLinearRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else MultipleLinearRegressionParams()
    return _run_analysis(
        db,
        executor,
        table,
        "multiple-linear-regression",
        resolved,
        MultipleLinearRegressionResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/logistic-regression",
    response_model=LogisticRegressionResult,
)
def logistic_regression_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: LogisticRegressionParams,
) -> LogisticRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(
        db,
        executor,
        table,
        "logistic-regression",
        params,
        LogisticRegressionResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/poisson-regression",
    response_model=PoissonRegressionResult,
)
def poisson_regression_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: PoissonRegressionParams,
) -> PoissonRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(
        db,
        executor,
        table,
        "poisson-regression",
        params,
        PoissonRegressionResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/pca",
    response_model=PcaResult,
)
def pca_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: PcaParams,
) -> PcaResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(db, executor, table, "pca", params, PcaResult)


@router.post(
    "/api/tables/{table_id}/analyses/n-way-anova",
    response_model=NWayAnovaResult,
)
def n_way_anova_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NWayAnovaParams,
) -> NWayAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(db, executor, table, "n-way-anova", params, NWayAnovaResult)


@router.post(
    "/api/tables/{table_id}/analyses/n-way-anova-means",
    response_model=NWayAnovaMeansResult,
)
def n_way_anova_means_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NWayAnovaMeansParams,
) -> NWayAnovaMeansResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(db, executor, table, "n-way-anova-means", params, NWayAnovaMeansResult)


@router.post(
    "/api/tables/{table_id}/analyses/n-way-anova-comparisons",
    response_model=NWayAnovaComparisonsResult,
)
def n_way_anova_comparisons_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NWayAnovaComparisonsParams,
) -> NWayAnovaComparisonsResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(
        db, executor, table, "n-way-anova-comparisons", params, NWayAnovaComparisonsResult
    )


@router.post(
    "/api/tables/{table_id}/analyses/nonlinear-regression",
    response_model=NonlinearRegressionResult,
)
def nonlinear_regression_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NonlinearRegressionParams | None = Body(default=None),
) -> NonlinearRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else NonlinearRegressionParams()
    return _run_analysis(
        db, executor, table, "nonlinear-regression", resolved, NonlinearRegressionResult
    )


@router.post(
    "/api/tables/{table_id}/analyses/nonlinear-model-comparison",
    response_model=NonlinearModelComparisonResult,
)
def nonlinear_model_comparison_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NonlinearModelComparisonParams,
) -> NonlinearModelComparisonResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(
        db,
        executor,
        table,
        "nonlinear-model-comparison",
        params,
        NonlinearModelComparisonResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/global-nonlinear-model-comparison",
    response_model=GlobalNonlinearModelComparisonResult,
)
def global_nonlinear_model_comparison_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: GlobalNonlinearModelComparisonParams,
) -> GlobalNonlinearModelComparisonResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(
        db,
        executor,
        table,
        "global-nonlinear-model-comparison",
        params,
        GlobalNonlinearModelComparisonResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/nonlinear-parameter-comparison",
    response_model=NonlinearParameterComparisonResult,
)
def nonlinear_parameter_comparison_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NonlinearParameterComparisonParams,
) -> NonlinearParameterComparisonResult:
    table = _get_owned_table(current_user, db, table_id)
    return _run_analysis(
        db,
        executor,
        table,
        "nonlinear-parameter-comparison",
        params,
        NonlinearParameterComparisonResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/rout",
    response_model=RoutResult,
)
def rout_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: RoutParams | None = Body(default=None),
) -> RoutResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RoutParams()
    return _run_analysis(db, executor, table, "rout", resolved, RoutResult)


@router.post(
    "/api/tables/{table_id}/analyses/multiple-t-tests",
    response_model=MultipleTResult,
)
def multiple_t_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: MultipleTParams | None = Body(default=None),
) -> MultipleTResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else MultipleTParams()
    return _run_analysis(db, executor, table, "multiple-t-tests", resolved, MultipleTResult)


@router.post(
    "/api/tables/{table_id}/analyses/one-way-anova",
    response_model=OneWayAnovaResult,
)
def one_way_anova_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: OneWayAnovaParams | None = Body(default=None),
) -> OneWayAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else OneWayAnovaParams()
    return _run_analysis(db, executor, table, "one-way-anova", resolved, OneWayAnovaResult)


@router.post(
    "/api/tables/{table_id}/analyses/kruskal-wallis",
    response_model=KruskalWallisResult,
)
def kruskal_wallis_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: KruskalWallisParams | None = Body(default=None),
) -> KruskalWallisResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else KruskalWallisParams()
    return _run_analysis(db, executor, table, "kruskal-wallis", resolved, KruskalWallisResult)


@router.post(
    "/api/tables/{table_id}/analyses/dunn-posthoc",
    response_model=DunnPosthocResult,
)
def dunn_posthoc_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: DunnPosthocParams | None = Body(default=None),
) -> DunnPosthocResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DunnPosthocParams()
    return _run_analysis(db, executor, table, "dunn-posthoc", resolved, DunnPosthocResult)


@router.post(
    "/api/tables/{table_id}/analyses/tukey-hsd",
    response_model=TukeyHsdResult,
)
@router.post(
    "/api/tables/{table_id}/analyses/tukey-hsd",
    response_model=TukeyHsdResult,
)
def tukey_hsd_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: TukeyHsdParams | None = Body(default=None),
) -> TukeyHsdResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TukeyHsdParams()
    return _run_analysis(db, executor, table, "tukey-hsd", resolved, TukeyHsdResult)


@router.post(
    "/api/tables/{table_id}/analyses/trend-test",
    response_model=TrendTestResult,
)
def trend_test_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: TrendTestParams | None = Body(default=None),
) -> TrendTestResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TrendTestParams()
    return _run_analysis(db, executor, table, "trend-test", resolved, TrendTestResult)


@router.post(
    "/api/tables/{table_id}/analyses/newman-keuls",
    response_model=NewmanKeulsResult,
)
def newman_keuls_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NewmanKeulsParams | None = Body(default=None),
) -> NewmanKeulsResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else NewmanKeulsParams()
    return _run_analysis(db, executor, table, "newman-keuls", resolved, NewmanKeulsResult)


@router.post(
    "/api/tables/{table_id}/analyses/two-way-anova",
    response_model=TwoWayAnovaResult,
)
def two_way_anova_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: TwoWayAnovaParams | None = Body(default=None),
) -> TwoWayAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TwoWayAnovaParams()
    return _run_analysis(db, executor, table, "two-way-anova", resolved, TwoWayAnovaResult)


@router.post(
    "/api/tables/{table_id}/analyses/repeated-measures-anova",
    response_model=RepeatedMeasuresAnovaResult,
)
def repeated_measures_anova_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: RepeatedMeasuresAnovaParams | None = Body(default=None),
) -> RepeatedMeasuresAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresAnovaParams()
    return _run_analysis(
        db,
        executor,
        table,
        "repeated-measures-anova",
        resolved,
        RepeatedMeasuresAnovaResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/repeated-measures-posthoc",
    response_model=RepeatedMeasuresPosthocResult,
)
def repeated_measures_posthoc_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: RepeatedMeasuresPosthocParams | None = Body(default=None),
) -> RepeatedMeasuresPosthocResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresPosthocParams()
    return _run_analysis(
        db,
        executor,
        table,
        "repeated-measures-posthoc",
        resolved,
        RepeatedMeasuresPosthocResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/repeated-measures-mixed-model",
    response_model=RepeatedMeasuresMixedModelResult,
)
def repeated_measures_mixed_model_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: RepeatedMeasuresMixedModelParams | None = Body(default=None),
) -> RepeatedMeasuresMixedModelResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresMixedModelParams()
    return _run_analysis(
        db,
        executor,
        table,
        "repeated-measures-mixed-model",
        resolved,
        RepeatedMeasuresMixedModelResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/repeated-measures-two-way-anova",
    response_model=RepeatedMeasuresTwoWayAnovaResult,
)
def repeated_measures_two_way_anova_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: RepeatedMeasuresTwoWayAnovaParams | None = Body(default=None),
) -> RepeatedMeasuresTwoWayAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresTwoWayAnovaParams()
    return _run_analysis(
        db,
        executor,
        table,
        "repeated-measures-two-way-anova",
        resolved,
        RepeatedMeasuresTwoWayAnovaResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/repeated-measures-simple-effects",
    response_model=RepeatedMeasuresSimpleEffectsResult,
)
def repeated_measures_simple_effects_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: RepeatedMeasuresSimpleEffectsParams | None = Body(default=None),
) -> RepeatedMeasuresSimpleEffectsResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresSimpleEffectsParams()
    return _run_analysis(
        db,
        executor,
        table,
        "repeated-measures-simple-effects",
        resolved,
        RepeatedMeasuresSimpleEffectsResult,
    )


@router.post(
    "/api/tables/{table_id}/analyses/dunnett",
    response_model=DunnettResult,
)
def dunnett_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: DunnettParams | None = Body(default=None),
) -> DunnettResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DunnettParams()
    return _run_analysis(db, executor, table, "dunnett", resolved, DunnettResult)


@router.post(
    "/api/tables/{table_id}/analyses/dunnett-t3",
    response_model=DunnettT3Result,
)
def dunnett_t3_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: DunnettT3Params | None = Body(default=None),
) -> DunnettT3Result:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DunnettT3Params()
    return _run_analysis(db, executor, table, "dunnett-t3", resolved, DunnettT3Result)


@router.post(
    "/api/tables/{table_id}/analyses/friedman",
    response_model=FriedmanResult,
)
def friedman_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: FriedmanParams | None = Body(default=None),
) -> FriedmanResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else FriedmanParams()
    return _run_analysis(db, executor, table, "friedman", resolved, FriedmanResult)


@router.post(
    "/api/tables/{table_id}/analyses/nemenyi",
    response_model=NemenyiResult,
)
def nemenyi_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NemenyiParams | None = Body(default=None),
) -> NemenyiResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else NemenyiParams()
    return _run_analysis(db, executor, table, "nemenyi", resolved, NemenyiResult)


@router.post(
    "/api/tables/{table_id}/analyses/games-howell",
    response_model=GamesHowellResult,
)
def games_howell_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: GamesHowellParams | None = Body(default=None),
) -> GamesHowellResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else GamesHowellParams()
    return _run_analysis(db, executor, table, "games-howell", resolved, GamesHowellResult)


@router.post(
    "/api/tables/{table_id}/analyses/tamhane-t2",
    response_model=TamhaneT2Result,
)
def tamhane_t2_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: TamhaneT2Params | None = Body(default=None),
) -> TamhaneT2Result:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TamhaneT2Params()
    return _run_analysis(db, executor, table, "tamhane-t2", resolved, TamhaneT2Result)


@router.post(
    "/api/tables/{table_id}/analyses/fisher-lsd",
    response_model=FisherLSDResult,
)
def fisher_lsd_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: FisherLSDParams | None = Body(default=None),
) -> FisherLSDResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else FisherLSDParams()
    return _run_analysis(db, executor, table, "fisher-lsd", resolved, FisherLSDResult)


@router.post(
    "/api/tables/{table_id}/analyses/holm-sidak",
    response_model=HolmSidakResult,
)
def holm_sidak_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: HolmSidakParams | None = Body(default=None),
) -> HolmSidakResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else HolmSidakParams()
    return _run_analysis(db, executor, table, "holm-sidak", resolved, HolmSidakResult)


@router.post(
    "/api/tables/{table_id}/analyses/two-group",
    response_model=TwoGroupResult,
)
def two_group_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: TwoGroupParams | None = Body(default=None),
) -> TwoGroupResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TwoGroupParams()
    return _run_analysis(db, executor, table, "two-group", resolved, TwoGroupResult)


@router.post(
    "/api/tables/{table_id}/analyses/nested",
    response_model=NestedResult,
)
def nested_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NestedParams | None = Body(default=None),
) -> NestedResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else NestedParams()
    return _run_analysis(db, executor, table, "nested", resolved, NestedResult)
