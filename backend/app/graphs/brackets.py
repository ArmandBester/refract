"""Turn post-hoc comparison results into graph significance brackets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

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
from app.stats.dunn import compute_dunn_posthoc
from app.stats.dunn_models import DunnPosthocInput
from app.stats.dunnett import compute_dunnett
from app.stats.dunnett_models import DunnettInput
from app.stats.dunnett_t3 import compute_dunnett_t3
from app.stats.dunnett_t3_models import DunnettT3Input
from app.stats.fisher_lsd import compute_fisher_lsd
from app.stats.fisher_lsd_models import FisherLSDInput
from app.stats.games_howell import compute_games_howell
from app.stats.games_howell_models import GamesHowellInput
from app.stats.holm_sidak import compute_holm_sidak
from app.stats.holm_sidak_models import HolmSidakInput
from app.stats.nemenyi import compute_nemenyi
from app.stats.nemenyi_models import NemenyiInput
from app.stats.newman_keuls import compute_newman_keuls
from app.stats.newman_keuls_models import NewmanKeulsInput
from app.stats.tamhane_t2 import compute_tamhane_t2
from app.stats.tamhane_t2_models import TamhaneT2Input
from app.stats.tukey_hsd import compute_tukey_hsd
from app.stats.tukey_hsd_models import TukeyHsdInput

__all__ = ["ResolvedBrackets", "resolve_posthoc_brackets", "stars_for_p_value"]

_MAX_BRACKETS = 100


@dataclass(frozen=True)
class ResolvedBrackets:
    brackets: list[SignificanceBracket]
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


def _compute_analysis(
    source: PosthocBracketSource,
    *,
    table_id: int,
    table_name: str,
    kind: str,
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
) -> Any:
    payload = {
        "table_id": table_id,
        "table_name": table_name,
        "kind": kind,
        "columns": columns,
        "rows": rows,
    }
    match source:
        case TukeyHsdBracketSource():
            return compute_tukey_hsd(TukeyHsdInput.model_validate(payload), source.params)
        case GamesHowellBracketSource():
            return compute_games_howell(GamesHowellInput.model_validate(payload), source.params)
        case TamhaneT2BracketSource():
            return compute_tamhane_t2(TamhaneT2Input.model_validate(payload), source.params)
        case FisherLsdBracketSource():
            return compute_fisher_lsd(FisherLSDInput.model_validate(payload), source.params)
        case HolmSidakBracketSource():
            return compute_holm_sidak(HolmSidakInput.model_validate(payload), source.params)
        case DunnettT3BracketSource():
            return compute_dunnett_t3(DunnettT3Input.model_validate(payload), source.params)
        case NewmanKeulsBracketSource():
            return compute_newman_keuls(NewmanKeulsInput.model_validate(payload), source.params)
        case DunnettBracketSource():
            return compute_dunnett(DunnettInput.model_validate(payload), source.params)
        case DunnBracketSource():
            return compute_dunn_posthoc(DunnPosthocInput.model_validate(payload), source.params)
        case NemenyiBracketSource():
            return compute_nemenyi(NemenyiInput.model_validate(payload), source.params)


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


def resolve_posthoc_brackets(
    source: PosthocBracketSource,
    *,
    table_id: int,
    table_name: str,
    kind: str,
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
) -> ResolvedBrackets:
    """Compute a post-hoc analysis and build brackets and stars from its comparisons."""
    try:
        result = _compute_analysis(
            source,
            table_id=table_id,
            table_name=table_name,
            kind=kind,
            columns=columns,
            rows=rows,
        )
    except ValueError as exc:
        raise GraphInputError(str(exc)) from exc

    alpha = float(source.params.alpha)
    brackets: list[SignificanceBracket] = []
    seen: set[tuple[int, int]] = set()
    unavailable = 0
    for comparison in result.comparisons:
        if not comparison.available:
            unavailable += 1
            continue
        p_value = _comparison_p_value(comparison)
        if p_value is None:
            unavailable += 1
            continue
        if source.only_significant and p_value >= alpha:
            continue
        group_a_index, group_b_index = _comparison_indices(comparison)
        pair = (min(group_a_index, group_b_index), max(group_a_index, group_b_index))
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
    if len(brackets) > _MAX_BRACKETS:
        raise GraphInputError(
            f"Post-hoc results produce more than {_MAX_BRACKETS} significance brackets."
        )
    notes: list[str] = []
    if unavailable:
        notes.append(
            f"{unavailable} unavailable post-hoc comparison(s) were skipped "
            "for significance brackets."
        )
    return ResolvedBrackets(brackets=brackets, notes=notes)
