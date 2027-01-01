"""Shared helper for manual omitted-index regression refits.

Several surfaces (simple linear regression, multiple linear regression, and XY
regression graphs) support refitting after omitting user-selected point indices.
This module centralises the repeated validation, keep-index computation, and
note generation so the surfaces only supply their own fit routine.
"""

from __future__ import annotations

from collections.abc import Callable


def run_manual_refit[F, I](
    *,
    n: int,
    influence_available: bool,
    fit_available: bool,
    omitted_indices: list[int],
    min_remaining: int,
    too_few_message: str,
    refit: Callable[[list[int]], tuple[F, I] | None],
) -> tuple[list[int], F | None, I | None, list[str]]:
    """Validate ``omitted_indices`` and refit on the remaining points.

    Returns the sorted omitted indices, the refit result (or ``None``), the refit
    influence diagnostics (or ``None``), and the notes to append.
    """
    notes: list[str] = []
    if not influence_available:
        notes.append("Refit not possible: influence diagnostics are unavailable.")
        return [], None, None, notes
    if not fit_available:
        notes.append("Refit not possible: regression is unavailable.")
        return [], None, None, notes
    omitted = sorted(set(omitted_indices))
    if any(index < 1 or index > n for index in omitted):
        notes.append("Refit not possible: omitted indices are out of range.")
        return [], None, None, notes
    omitted_set = set(omitted)
    keep = [i for i in range(n) if (i + 1) not in omitted_set]
    if len(keep) < min_remaining:
        notes.append(too_few_message)
        return [], None, None, notes
    outcome = refit(keep)
    if outcome is None:
        notes.append("Refit could not be computed for the remaining points.")
        return [], None, None, notes
    refit_fit, refit_influence = outcome
    omitted_text = ", ".join(str(i) for i in omitted)
    notes.append(f"Refit omitting flagged points {omitted_text}.")
    return omitted, refit_fit, refit_influence, notes