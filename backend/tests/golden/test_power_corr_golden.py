from __future__ import annotations

import json
from pathlib import Path

from app.stats.power_corr import PowerCorrelationParams, compute_power_corr

GOLDEN_DIR = Path(__file__).parent / "power_corr"


def test_power_corr_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text())
    for case in expected:
        params = PowerCorrelationParams(**case["params"])
        result = compute_power_corr(params)
        assert result.solved_for == case["solved_for"]
        if case["n"] is not None:
            assert abs(result.n - case["n"]) < 1e-4, (result.n, case["n"])
        if case["power"] is not None:
            assert abs(result.power - case["power"]) < 1e-6, (result.power, case["power"])
        if case.get("alternative") is not None:
            assert result.alternative == case["alternative"]
