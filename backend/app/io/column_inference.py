from __future__ import annotations

import math
from typing import Any


def _is_number(value: str) -> bool:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(parsed)


def infer_columns(titles: list[str], rows: list[list[str | None]]) -> list[dict[str, Any]]:
    """Infer per-column type information for a parsed table."""
    result: list[dict[str, Any]] = []
    width = len(titles)
    for index in range(width):
        values = [row[index] if index < len(row) else None for row in rows]
        non_null = [v for v in values if v is not None and str(v).strip() != ""]
        numeric_count = sum(1 for v in non_null if _is_number(str(v)))
        distinct = len({str(v).strip() for v in non_null})
        result.append(
            {
                "title": titles[index],
                "index": index,
                "is_numeric": len(non_null) > 0 and numeric_count == len(non_null),
                "non_null_count": len(non_null),
                "distinct_count": distinct,
            }
        )
    return result


