from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.stats.power_corr import PowerCorrelationParams, compute_power_corr


def test_invalid_both_none_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_corr(PowerCorrelationParams(effect_size=0.3, alpha=0.05))


def test_invalid_both_provided_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_corr(PowerCorrelationParams(effect_size=0.3, alpha=0.05, n=10, power=0.8))


def test_invalid_effect_size_raises() -> None:
    with pytest.raises(ValidationError):
        PowerCorrelationParams(effect_size=1.0, alpha=0.05, n=10)


def test_invalid_n_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_corr(PowerCorrelationParams(effect_size=0.3, alpha=0.05, n=3))


def test_checks_and_summary_present() -> None:
    result = compute_power_corr(PowerCorrelationParams(effect_size=0.3, alpha=0.05, n=30))
    assert len(result.checks) > 0
    assert result.summary != ""
