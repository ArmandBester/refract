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
from app.stats.descriptive import (
    DescriptiveInputError,
    DescriptiveParams,
    DescriptiveResult,
)
from app.stats.dunn import (
    DunnPosthocInputError,
    DunnPosthocParams,
    DunnPosthocResult,
)
from app.stats.dunnett import (
    DunnettInputError,
    DunnettParams,
    DunnettResult,
)
from app.stats.dunnett_t3 import (
    DunnettT3InputError,
    DunnettT3Params,
    DunnettT3Result,
)
from app.stats.fisher_lsd import (
    FisherLSDInputError,
    FisherLSDParams,
    FisherLSDResult,
)
from app.stats.friedman import (
    FriedmanInputError,
    FriedmanParams,
    FriedmanResult,
)
from app.stats.games_howell import (
    GamesHowellInputError,
    GamesHowellParams,
    GamesHowellResult,
)
from app.stats.holm_sidak import (
    HolmSidakInputError,
    HolmSidakParams,
    HolmSidakResult,
)
from app.stats.kruskal_wallis import (
    KruskalWallisInputError,
    KruskalWallisParams,
    KruskalWallisResult,
)
from app.stats.multiple_linear_regression import MultipleLinearRegressionInputError
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionParams,
    MultipleLinearRegressionResult,
)
from app.stats.multiple_t import (
    MultipleTInputError,
    MultipleTParams,
    MultipleTResult,
)
from app.stats.nemenyi import (
    NemenyiInputError,
    NemenyiParams,
    NemenyiResult,
)
from app.stats.newman_keuls import (
    NewmanKeulsInputError,
    NewmanKeulsParams,
    NewmanKeulsResult,
)
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonInputError,
    GlobalNonlinearModelComparisonParams,
    GlobalNonlinearModelComparisonResult,
)
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonInputError,
    NonlinearModelComparisonParams,
    NonlinearModelComparisonResult,
)
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionInputError,
    NonlinearRegressionParams,
    NonlinearRegressionResult,
)
from app.stats.one_sample import (
    OneSampleInputError,
    OneSampleParams,
    OneSampleResult,
)
from app.stats.one_way_anova import (
    OneWayAnovaInputError,
    OneWayAnovaParams,
    OneWayAnovaResult,
)
from app.stats.repeated_measures_anova import (
    RepeatedMeasuresAnovaInputError,
    RepeatedMeasuresAnovaParams,
    RepeatedMeasuresAnovaResult,
)
from app.stats.repeated_measures_mixed_model import (
    RepeatedMeasuresMixedModelInputError,
    RepeatedMeasuresMixedModelParams,
    RepeatedMeasuresMixedModelResult,
)
from app.stats.repeated_measures_posthoc import (
    RepeatedMeasuresPosthocInputError,
    RepeatedMeasuresPosthocParams,
    RepeatedMeasuresPosthocResult,
)
from app.stats.repeated_measures_simple_effects import (
    RepeatedMeasuresSimpleEffectsInputError,
    RepeatedMeasuresSimpleEffectsParams,
    RepeatedMeasuresSimpleEffectsResult,
)
from app.stats.repeated_measures_two_way_anova import (
    RepeatedMeasuresTwoWayAnovaInputError,
    RepeatedMeasuresTwoWayAnovaParams,
    RepeatedMeasuresTwoWayAnovaResult,
)
from app.stats.rout import RoutInputError, RoutParams, RoutResult
from app.stats.simple_linear_regression import SimpleLinearRegressionInputError
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionParams,
    SimpleLinearRegressionResult,
)
from app.stats.tamhane_t2 import (
    TamhaneT2InputError,
    TamhaneT2Params,
    TamhaneT2Result,
)
from app.stats.trend_test import (
    TrendTestInputError,
    TrendTestParams,
    TrendTestResult,
)
from app.stats.tukey_hsd import (
    TukeyHsdInputError,
    TukeyHsdParams,
    TukeyHsdResult,
)
from app.stats.two_group import (
    TwoGroupInputError,
    TwoGroupParams,
    TwoGroupResult,
)
from app.stats.two_way_anova import (
    TwoWayAnovaInputError,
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
    try:
        return _run_analysis(db, executor, table, "descriptive", resolved, DescriptiveResult)
    except DescriptiveInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "one-sample", resolved, OneSampleResult)
    except OneSampleInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db, executor, table, "simple-linear-regression", resolved, SimpleLinearRegressionResult
        )
    except SimpleLinearRegressionInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db,
            executor,
            table,
            "multiple-linear-regression",
            resolved,
            MultipleLinearRegressionResult,
        )
    except MultipleLinearRegressionInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db, executor, table, "nonlinear-regression", resolved, NonlinearRegressionResult
        )
    except NonlinearRegressionInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db,
            executor,
            table,
            "nonlinear-model-comparison",
            params,
            NonlinearModelComparisonResult,
        )
    except NonlinearModelComparisonInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db,
            executor,
            table,
            "global-nonlinear-model-comparison",
            params,
            GlobalNonlinearModelComparisonResult,
        )
    except GlobalNonlinearModelComparisonInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "rout", resolved, RoutResult)
    except RoutInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "multiple-t-tests", resolved, MultipleTResult)
    except MultipleTInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "one-way-anova", resolved, OneWayAnovaResult)
    except OneWayAnovaInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "kruskal-wallis", resolved, KruskalWallisResult)
    except KruskalWallisInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "dunn-posthoc", resolved, DunnPosthocResult)
    except DunnPosthocInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "tukey-hsd", resolved, TukeyHsdResult)
    except TukeyHsdInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "trend-test", resolved, TrendTestResult)
    except TrendTestInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "newman-keuls", resolved, NewmanKeulsResult)
    except NewmanKeulsInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "two-way-anova", resolved, TwoWayAnovaResult)
    except TwoWayAnovaInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db,
            executor,
            table,
            "repeated-measures-anova",
            resolved,
            RepeatedMeasuresAnovaResult,
        )
    except RepeatedMeasuresAnovaInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db,
            executor,
            table,
            "repeated-measures-posthoc",
            resolved,
            RepeatedMeasuresPosthocResult,
        )
    except RepeatedMeasuresPosthocInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db,
            executor,
            table,
            "repeated-measures-mixed-model",
            resolved,
            RepeatedMeasuresMixedModelResult,
        )
    except RepeatedMeasuresMixedModelInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db,
            executor,
            table,
            "repeated-measures-two-way-anova",
            resolved,
            RepeatedMeasuresTwoWayAnovaResult,
        )
    except RepeatedMeasuresTwoWayAnovaInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(
            db,
            executor,
            table,
            "repeated-measures-simple-effects",
            resolved,
            RepeatedMeasuresSimpleEffectsResult,
        )
    except RepeatedMeasuresSimpleEffectsInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "dunnett", resolved, DunnettResult)
    except DunnettInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "dunnett-t3", resolved, DunnettT3Result)
    except DunnettT3InputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "friedman", resolved, FriedmanResult)
    except FriedmanInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "nemenyi", resolved, NemenyiResult)
    except NemenyiInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "games-howell", resolved, GamesHowellResult)
    except GamesHowellInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "tamhane-t2", resolved, TamhaneT2Result)
    except TamhaneT2InputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "fisher-lsd", resolved, FisherLSDResult)
    except FisherLSDInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "holm-sidak", resolved, HolmSidakResult)
    except HolmSidakInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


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
    try:
        return _run_analysis(db, executor, table, "two-group", resolved, TwoGroupResult)
    except TwoGroupInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
