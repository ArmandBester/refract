from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbDep
from app.models import DataTable, User
from app.services import analyses as analysis_service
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


@router.post(
    "/api/tables/{table_id}/analyses/descriptive",
    response_model=DescriptiveResult,
)
def descriptive_statistics(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: DescriptiveParams | None = Body(default=None),
) -> DescriptiveResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DescriptiveParams()
    try:
        return analysis_service.describe_table(table, resolved)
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
    params: OneSampleParams | None = Body(default=None),
) -> OneSampleResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else OneSampleParams()
    try:
        return analysis_service.one_sample_table(table, resolved)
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
    params: SimpleLinearRegressionParams | None = Body(default=None),
) -> SimpleLinearRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else SimpleLinearRegressionParams()
    try:
        return analysis_service.simple_linear_regression_table(table, resolved)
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
    params: MultipleLinearRegressionParams | None = Body(default=None),
) -> MultipleLinearRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else MultipleLinearRegressionParams()
    try:
        return analysis_service.multiple_linear_regression_table(table, resolved)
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
    params: NonlinearRegressionParams | None = Body(default=None),
) -> NonlinearRegressionResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else NonlinearRegressionParams()
    try:
        return analysis_service.nonlinear_regression_table(table, resolved)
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
    params: NonlinearModelComparisonParams,
) -> NonlinearModelComparisonResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return analysis_service.nonlinear_model_comparison_table(table, params)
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
    params: GlobalNonlinearModelComparisonParams,
) -> GlobalNonlinearModelComparisonResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return analysis_service.global_nonlinear_model_comparison_table(table, params)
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
    params: RoutParams | None = Body(default=None),
) -> RoutResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RoutParams()
    try:
        return analysis_service.rout_table(table, resolved)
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
    params: MultipleTParams | None = Body(default=None),
) -> MultipleTResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else MultipleTParams()
    try:
        return analysis_service.multiple_t_table(table, resolved)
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
    params: OneWayAnovaParams | None = Body(default=None),
) -> OneWayAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else OneWayAnovaParams()
    try:
        return analysis_service.one_way_anova_table(table, resolved)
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
    params: KruskalWallisParams | None = Body(default=None),
) -> KruskalWallisResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else KruskalWallisParams()
    try:
        return analysis_service.kruskal_wallis_table(table, resolved)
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
    params: DunnPosthocParams | None = Body(default=None),
) -> DunnPosthocResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DunnPosthocParams()
    try:
        return analysis_service.dunn_posthoc_table(table, resolved)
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
    params: TukeyHsdParams | None = Body(default=None),
) -> TukeyHsdResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TukeyHsdParams()
    try:
        return analysis_service.tukey_hsd_table(table, resolved)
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
    params: TrendTestParams | None = Body(default=None),
) -> TrendTestResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TrendTestParams()
    try:
        return analysis_service.trend_test_table(table, resolved)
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
    params: NewmanKeulsParams | None = Body(default=None),
) -> NewmanKeulsResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else NewmanKeulsParams()
    try:
        return analysis_service.newman_keuls_table(table, resolved)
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
    params: TwoWayAnovaParams | None = Body(default=None),
) -> TwoWayAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TwoWayAnovaParams()
    try:
        return analysis_service.two_way_anova_table(table, resolved)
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
    params: RepeatedMeasuresAnovaParams | None = Body(default=None),
) -> RepeatedMeasuresAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresAnovaParams()
    try:
        return analysis_service.repeated_measures_anova_table(table, resolved)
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
    params: RepeatedMeasuresPosthocParams | None = Body(default=None),
) -> RepeatedMeasuresPosthocResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresPosthocParams()
    try:
        return analysis_service.repeated_measures_posthoc_table(table, resolved)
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
    params: RepeatedMeasuresMixedModelParams | None = Body(default=None),
) -> RepeatedMeasuresMixedModelResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresMixedModelParams()
    try:
        return analysis_service.repeated_measures_mixed_model_table(table, resolved)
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
    params: RepeatedMeasuresTwoWayAnovaParams | None = Body(default=None),
) -> RepeatedMeasuresTwoWayAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresTwoWayAnovaParams()
    try:
        return analysis_service.repeated_measures_two_way_anova_table(table, resolved)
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
    params: RepeatedMeasuresSimpleEffectsParams | None = Body(default=None),
) -> RepeatedMeasuresSimpleEffectsResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RepeatedMeasuresSimpleEffectsParams()
    try:
        return analysis_service.repeated_measures_simple_effects_table(table, resolved)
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
    params: DunnettParams | None = Body(default=None),
) -> DunnettResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DunnettParams()
    try:
        return analysis_service.dunnett_table(table, resolved)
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
    params: DunnettT3Params | None = Body(default=None),
) -> DunnettT3Result:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DunnettT3Params()
    try:
        return analysis_service.dunnett_t3_table(table, resolved)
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
    params: FriedmanParams | None = Body(default=None),
) -> FriedmanResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else FriedmanParams()
    try:
        return analysis_service.friedman_table(table, resolved)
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
    params: NemenyiParams | None = Body(default=None),
) -> NemenyiResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else NemenyiParams()
    try:
        return analysis_service.nemenyi_table(table, resolved)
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
    params: GamesHowellParams | None = Body(default=None),
) -> GamesHowellResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else GamesHowellParams()
    try:
        return analysis_service.games_howell_table(table, resolved)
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
    params: TamhaneT2Params | None = Body(default=None),
) -> TamhaneT2Result:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TamhaneT2Params()
    try:
        return analysis_service.tamhane_t2_table(table, resolved)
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
    params: FisherLSDParams | None = Body(default=None),
) -> FisherLSDResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else FisherLSDParams()
    try:
        return analysis_service.fisher_lsd_table(table, resolved)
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
    params: HolmSidakParams | None = Body(default=None),
) -> HolmSidakResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else HolmSidakParams()
    try:
        return analysis_service.holm_sidak_table(table, resolved)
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
    params: TwoGroupParams | None = Body(default=None),
) -> TwoGroupResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TwoGroupParams()
    try:
        return analysis_service.two_group_table(table, resolved)
    except TwoGroupInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
