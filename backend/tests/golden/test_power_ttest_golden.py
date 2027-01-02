from __future__ import annotations

import json
from pathlib import Path

from app.stats.power_ttest import PowerTTestParams, compute_power_ttest

GOLDEN_DIR = Path(__file__).parent / "power_ttest"


def test_power_ttest_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text())
    for case in expected:
        params = PowerTTestParams(**case["params"])
        result = compute_power_ttest(params)
        assert result.solved_for == case["solved_for"]
        if case["n"] is not None:
            assert abs(result.n - case["n"]) < 1e-6, (result.n, case["n"])
        if case["power"] is not None:
            assert abs(result.power - case["power"]) < 1e-6, (result.power, case["power"])
        if case["df"] is not None:
            assert abs(result.df - case["df"]) < 1e-6, (result.df, case["df"])
