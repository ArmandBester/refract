from __future__ import annotations

from app.models import DataTable
from app.stats.column_data import column_title
from app.stats.descriptive import (
    ColumnStats,
    DescriptiveInput,
    DescriptiveParams,
    DescriptiveResult,
    compute_descriptive,
)
from app.stats.kruskal_wallis import (
    KruskalWallisColumn,
    KruskalWallisInput,
    KruskalWallisParams,
    KruskalWallisResult,
    compute_kruskal_wallis,
)
from app.stats.multiple_t import (
    MultipleTInput,
    MultipleTParams,
    MultipleTResult,
    compute_multiple_t,
)
from app.stats.multiple_t_models import MultipleTColumn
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
from app.stats.rout import RoutInput, RoutParams, RoutResult, compute_rout
from app.stats.two_group import (
    TwoGroupInput,
    TwoGroupParams,
    TwoGroupResult,
    compute_two_group,
)
from app.stats.two_group_models import TwoGroupColumn


def _column_titles(table: DataTable) -> list[str]:
    return [column_title(column, index) for index, column in enumerate(table.columns)]


def table_to_descriptive_input(table: DataTable) -> DescriptiveInput:
    return DescriptiveInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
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


def table_to_rout_input(table: DataTable) -> RoutInput:
    return RoutInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        column_titles=_column_titles(table),
        rows=table.rows,
    )


def rout_table(table: DataTable, params: RoutParams) -> RoutResult:
    """Run the pure ROUT analysis on a table snapshot."""
    return compute_rout(table_to_rout_input(table), params)


__all__ = [
    "ColumnStats",
    "describe_table",
    "kruskal_wallis_table",
    "multiple_t_table",
    "one_sample_table",
    "one_way_anova_table",
    "rout_table",
    "table_to_descriptive_input",
    "table_to_kruskal_wallis_input",
    "table_to_multiple_t_input",
    "table_to_one_sample_input",
    "table_to_one_way_anova_input",
    "table_to_rout_input",
    "table_to_two_group_input",
    "two_group_table",
]
