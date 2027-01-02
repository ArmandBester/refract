from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from app.stats.power_ttest import PowerTTestParams, compute_power_ttest


def test_invalid_both_none_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_ttest(PowerTTestParams(effect_size=0.5))


def test_invalid_both_provided_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_ttest(PowerTTestParams(effect_size=0.5, n=10, power=0.8))


def test_invalid_alpha_raises() -> None:
    with pytest.raises(ValidationError):
        PowerTTestParams(effect_size=0.5, alpha=0.0, n=10)
    with pytest.raises(ValidationError):
        PowerTTestParams(effect_size=0.5, alpha=1.0, n=10)


def test_invalid_effect_size_raises() -> None:
    with pytest.raises(ValidationError):
        PowerTTestParams(effect_size=0.0, n=10)


def test_invalid_power_raises() -> None:
    with pytest.raises(ValidationError):
        PowerTTestParams(effect_size=0.5, power=0.0)
    with pytest.raises(ValidationError):
        PowerTTestParams(effect_size=0.5, power=1.0)


def test_extreme_large_n_power_near_one() -> None:
    result = compute_power_ttest(PowerTTestParams(effect_size=0.5, n=10000))
    assert result.power is not None
    assert result.power > 0.999


def test_extreme_small_effect_large_n() -> None:
    result = compute_power_ttest(PowerTTestParams(effect_size=0.01, power=0.8))
    assert result.n is not None
    assert result.n > 100000


def test_extreme_large_effect_small_n() -> None:
    result = compute_power_ttest(PowerTTestParams(effect_size=5.0, power=0.8))
    assert result.n is not None
    assert result.n < 10


def test_checks_and_summary_present() -> None:
    result = compute_power_ttest(PowerTTestParams(effect_size=0.5, n=30))
    assert len(result.checks) > 0
    assert isinstance(result.summary, str)
    assert result.summary != ""


def test_solve_for_power_finite() -> None:
    result = compute_power_ttest(PowerTTestParams(effect_size=0.5, n=30))
    assert result.power is not None
    assert math.isfinite(result.power)
    assert 0.0 <= result.power <= 1.0


def test_large_effect_size_solves_below_two() -> None:
    result = compute_power_ttest(PowerTTestParams(effect_size=10.0, power=0.8))
    assert result.n is not None
    assert result.n < 2.0
