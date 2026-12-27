"""Plain-language summaries for principal component analysis."""

from __future__ import annotations

from app.stats.pca_models import PcaResult


def build_pca_summary(result: PcaResult) -> str:
    if not result.available:
        if result.note:
            return f"Principal component analysis is not available: {result.note}"
        return "Principal component analysis is not available for these data."

    component_count = len(result.eigenvalues)
    reported = min(result.reported_components, component_count)
    cumulative = result.eigenvalues[reported - 1].cumulative_proportion if reported else 0.0
    parts = [
        f"Principal component analysis used {result.n_rows_used} complete row(s) across "
        f"{len(result.column_indices)} variable(s)."
    ]
    if result.n_rows_excluded > 0:
        parts.append(
            f"{result.n_rows_excluded} row(s) were excluded because a selected value was "
            "blank or non-numeric."
        )
    parts.append(
        f"Correlation-matrix PCA produced {component_count} component(s) with positive variance."
    )
    parts.append(
        f"The first {reported} component(s) explain {cumulative * 100:.1f}% of the total variance."
    )
    parts.append(
        f"The Kaiser criterion retains {result.kaiser.retained_components} component(s) "
        f"with eigenvalue greater than {result.kaiser.threshold:g}."
    )
    parallel = result.parallel_analysis
    if parallel.available and parallel.retained_components is not None:
        parts.append(
            f"Parallel analysis retains {parallel.retained_components} component(s) at the "
            f"{parallel.percentile:g}th percentile with {parallel.replicates} replicate(s) "
            f"and seed {parallel.seed}."
        )
    elif parallel.note == "Parallel analysis is off.":
        parts.append("Parallel analysis is off.")
    else:
        note = parallel.note or "not computed"
        parts.append(f"Parallel analysis is not available: {note}.")
    parts.append(f"Loadings and scores are reported for {result.reported_components} component(s).")
    return " ".join(parts)


__all__ = ["build_pca_summary"]
