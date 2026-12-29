"""Turn post-hoc comparison results into graph significance brackets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.graphs.bracket_models import (
    DunnBracketSource,
    DunnettBracketSource,
    DunnettT3BracketSource,
    FisherLsdBracketSource,
    GamesHowellBracketSource,
    HolmSidakBracketSource,
    NemenyiBracketSource,
    NewmanKeulsBracketSource,
    PosthocBracketSource,
    TamhaneT2BracketSource,
    TukeyHsdBracketSource,
)
from app.graphs.models import GraphInputError, SignificanceBracket
from app.stats.dunn_models import DunnPosthocResult
from app.stats.dunnett_models import DunnettResult
from app.stats.dunnett_t3_models import DunnettT3Result
from app.stats.fisher_lsd_models import FisherLSDResult
from app.stats.games_howell_models import GamesHowellResult
from app.stats.holm_sidak_models import HolmSidakResult
from app.stats.nemenyi_models import NemenyiResult
from app.stats.newman_keuls_models import NewmanKeulsResult
from app.stats.tamhane_t2_models import TamhaneT2Result
from app.stats.tukey_hsd_models import TukeyHsdResult

__all__ = [
    "EffectSizeInterval",
    "MAX_BRACKETS",
    "RankDifferenceInterval",
    "ResolvedBrackets",
    "posthoc_result_model",
    "resolve_posthoc_brackets",
    "stars_for_p_value",
]

MAX_BRACKETS = 100


@dataclass(frozen=True)
class EffectSizeInterval:
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    effect_size: float
    ci_lower: float
    ci_upper: float


@dataclass(frozen=True)
class RankDifferenceInterval:
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    mean_rank_difference: float
    ci_lower: float
    ci_upper: float


@dataclass(frozen=True)
class ResolvedBrackets:
    brackets: list[SignificanceBracket]
    effect_sizes: list[EffectSizeInterval]
    rank_intervals: list[RankDifferenceInterval]
    notes: list[str]


def stars_for_p_value(p_value: float, alpha: float) -> str:
    """Map a p-value to conventional stars at the analysis alpha."""
    if p_value >= alpha:
        return "ns"
    if p_value < 0.0001:
        return "****"
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    return "*"


def posthoc_result_model(source: PosthocBracketSource) -> type[BaseModel]:
    """Return the validated result model for a bracket source analysis."""
    match source:
        case TukeyHsdBracketSource():
            return TukeyHsdResult
        case GamesHowellBracketSource():
            return GamesHowellResult
        case TamhaneT2BracketSource():
            return TamhaneT2Result
        case FisherLsdBracketSource():
            return FisherLSDResult
        case HolmSidakBracketSource():
            return HolmSidakResult
        case DunnettT3BracketSource():
            return DunnettT3Result
        case NewmanKeulsBracketSource():
            return NewmanKeulsResult
        case DunnettBracketSource():
            return DunnettResult
        case DunnBracketSource():
            return DunnPosthocResult
        case NemenyiBracketSource():
            return NemenyiResult
    raise GraphInputError("Unsupported post-hoc analysis for graph brackets.")


def _comparison_indices(comparison: Any) -> tuple[int, int]:
    if hasattr(comparison, "group_index"):
        return int(comparison.control_group_index), int(comparison.group_index)
    return int(comparison.group_a_index), int(comparison.group_b_index)


def _comparison_p_value(comparison: Any) -> float | None:
    adjusted = getattr(comparison, "adjusted_p_value", None)
    if adjusted is not None:
        return float(adjusted)
    raw = getattr(comparison, "p_value", None)
    return float(raw) if raw is not None else None


def _comparison_titles(comparison: Any) -> tuple[str, str]:
    if hasattr(comparison, "group_index"):
        return comparison.control_group_title, comparison.group_title
    return comparison.group_a_title, comparison.group_b_title


def resolve_posthoc_brackets(
    source: PosthocBracketSource,
    result: Any,
    *,
    include_effect_sizes: bool = False,
    include_rank_intervals: bool = False,
) -> ResolvedBrackets:
    """Build brackets and stars from a precomputed post-hoc analysis result."""
    alpha = float(source.params.alpha)
    brackets: list[SignificanceBracket] = []
    effect_sizes: list[EffectSizeInterval] = []
    rank_intervals: list[RankDifferenceInterval] = []
    seen: set[tuple[int, int]] = set()
    unavailable = 0
    for comparison in result.comparisons:
        if not comparison.available:
            unavailable += 1
            continue
        group_a_index, group_b_index = _comparison_indices(comparison)
        pair = (min(group_a_index, group_b_index), max(group_a_index, group_b_index))
        if include_effect_sizes:
            effect_size = getattr(comparison, "effect_size", None)
            effect_lower = getattr(comparison, "effect_size_ci_lower", None)
            effect_upper = getattr(comparison, "effect_size_ci_upper", None)
            if effect_size is not None and effect_lower is not None and effect_upper is not None:
                title_a, title_b = _comparison_titles(comparison)
                effect_sizes.append(
                    EffectSizeInterval(
                        group_a_index=group_a_index,
                        group_b_index=group_b_index,
                        group_a_title=title_a,
                        group_b_title=title_b,
                        effect_size=float(effect_size),
                        ci_lower=float(effect_lower),
                        ci_upper=float(effect_upper),
                    )
                )
        if include_rank_intervals:
            rank_difference = getattr(comparison, "mean_rank_difference", None)
            rank_lower = getattr(comparison, "ci_lower", None)
            rank_upper = getattr(comparison, "ci_upper", None)
            if rank_difference is not None and rank_lower is not None and rank_upper is not None:
                title_a, title_b = _comparison_titles(comparison)
                rank_intervals.append(
                    RankDifferenceInterval(
                        group_a_index=group_a_index,
                        group_b_index=group_b_index,
                        group_a_title=title_a,
                        group_b_title=title_b,
                        mean_rank_difference=float(rank_difference),
                        ci_lower=float(rank_lower),
                        ci_upper=float(rank_upper),
                    )
                )
        if include_effect_sizes or include_rank_intervals:
            continue
        p_value = _comparison_p_value(comparison)
        if p_value is None:
            unavailable += 1
            continue
        if source.only_significant and p_value >= alpha:
            continue
        if pair in seen:
            continue
        seen.add(pair)
        brackets.append(
            SignificanceBracket(
                group_a_index=group_a_index,
                group_b_index=group_b_index,
                label=stars_for_p_value(p_value, alpha),
                p_value=p_value,
            )
        )
    if len(brackets) > MAX_BRACKETS:
        raise GraphInputError(
            f"Post-hoc results produce more than {MAX_BRACKETS} significance brackets."
        )
    notes: list[str] = []
    if unavailable:
        if include_effect_sizes:
            purpose = "effect-size intervals"
        elif include_rank_intervals:
            purpose = "mean-rank difference intervals"
        else:
            purpose = "significance brackets"
        notes.append(
            f"{unavailable} unavailable post-hoc comparison(s) were skipped for {purpose}."
        )
    return ResolvedBrackets(
        brackets=brackets,
        effect_sizes=effect_sizes,
        rank_intervals=rank_intervals,
        notes=notes,
    )
