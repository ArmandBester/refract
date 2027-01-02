from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.stats.power_chisq import PowerChiSquareParams, compute_power_chisq


def test_invalid_both_none_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_chisq(PowerChiSquareParams(effect_size=0.3, df=1))


def test_invalid_both_provided_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_chisq(PowerChiSquareParams(effect_size=0.3, df=1, n=30, power=0.8))


def test_invalid_effect_size_raises() -> None:
    with pytest.raises(ValidationError):
        PowerChiSquareParams(effect_size=0.0, df=1, n=30)


def test_extreme_large_n_power_near_one() -> None:
    result = compute_power_chisq(PowerChiSquareParams(effect_size=0.3, df=1, n=100000))
    assert result.power is not None
    assert result.power > 0.999


def test_extreme_small_effect_large_n() -> None:
    result = compute_power_chisq(PowerChiSquareParams(effect_size=0.01, df=1, power=0.8))
    assert result.n is not None
    assert result.n > 70000


def test_checks_and_summary_present() -> None:
    result = compute_power_chisq(PowerChiSquareParams(effect_size=0.3, df=1, n=30))
    assert len(result.checks) > 0
    assert result.summary != ""
