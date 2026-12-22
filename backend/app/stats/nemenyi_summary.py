"""Plain-language summary for Nemenyi comparisons."""

from __future__ import annotations

from app.stats.nemenyi_models import NemenyiResult


def summarize_nemenyi(result: NemenyiResult) -> str:
    """Build a concise plain-language summary of Nemenyi comparisons."""
    groups = ", ".join(group.title for group in result.groups)
    significant = [
        comparison
        for comparison in result.comparisons
        if comparison.available and comparison.rejected
    ]
    if result.blocks.blocks_used < 2:
        return (
            f"Nemenyi comparisons for {groups} could not be computed because "
            f"at least two complete blocks are required. Alpha was {result.params.alpha}."
        )
    if significant:
        pairs = ", ".join(
            f"{comparison.group_a_title} vs {comparison.group_b_title}"
            for comparison in significant
        )
        decision = f"Significant pairs at alpha {result.params.alpha}: {pairs}."
    else:
        decision = f"No pair differed significantly at alpha {result.params.alpha}."
    return (
        f"Nemenyi all-pairs comparisons across {len(result.groups)} treatments "
        f"({groups}) on {result.blocks.blocks_used} complete blocks. "
        f"{decision} P-values come from the studentized range distribution."
    )
